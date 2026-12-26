"""Kaya: clap, say "wake up Kaya", and your own Kaya screen opens, with Claude working behind it.

Kaya starts silently and stays out of sight until it is woken. Opening the
desktop icon shows a small window with Pause and Quit.
"""
import ctypes
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import traceback

import numpy as np
import sounddevice as sd
import webview

import weather
from engine import RATE, WakeEngine, grammar
from feelings import NOT, Feelings, phrases as feeling_phrases

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, "ui", "index.html")
LOG = os.path.join(HERE, "kaya-log.txt")
MODEL = "vosk-model-small-en-us-0.15"
# Raise above 1.0 if soft claps are missed, lower it if other noises count as claps.
SENSITIVITY = 1.0
W, H = 340, 128
PORT = 47613
NOW = os.path.join(HERE, "now.json")
LOOK = os.path.join(HERE, "look.jpg")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def log(text):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")


class Kaya:
    def __init__(self):
        self.audio = queue.Queue(maxsize=200)
        self.stream = None
        self.engine = None
        self.phase = "loading"  # loading, listening, paused, error
        self.note = ""
        self.result = ""        # "", opening, button, window, browser
        self.waking = threading.Lock()
        self.session = False    # a Claude call that Kaya is the face of
        self.ending = False
        self.ask = False        # Claude is waiting for an approval
        self.busy = False       # Claude is working on something
        self.busy_since = 0.0
        self.step = ""          # what it is doing, read from its window
        self.weather = None
        self.made_way = False   # the Kaya screen moved aside for that approval
        self.voice = 0.0        # how loud the laptop's speakers are
        self.senses = None
        self.mini = None
        self.mini_wanted = False
        self.mini_shown = False
        self.overlay = None
        self.work = {}
        self.work_seen = None
        self.gauges = Gauges()
        self.feelings = None    # hears what was said as a feeling
        self.mouth = None       # open, wide, round, teeth: the shape of the voice right now
        self.lips = None
        self.looking = False
        self.look_seen = None

    # --- called from the page ---
    def status(self):
        state = self.phase
        if state == "listening" and self.engine:
            state = self.engine.state
        if self.waking.locked():
            state = "waking"
        elif self.session:
            state = "live"
        return {"state": state, "note": self.note, "result": self.result,
                "level": round(self.engine.level, 4) if self.engine else 0,
                "claps": self.engine.clap_count if self.engine else 0,
                "session": self.session, "ending": self.ending, "ask": self.ask, "busy": self.busy,
                "voice": round(self.voice, 3), "work": self.card(), "power": battery(),
                "weather": self.weather,
                "looking": self.looking,
                "feel": self.feelings.now if self.feelings else "",
                "cpu": self.gauges.cpu, "memory": self.gauges.memory}

    def card(self):
        """What the screen says about the work. The job Claude wrote down counts while it is
        about this piece of work; otherwise the step that Claude's own window shows."""
        written = self.work_seen or 0
        if self.work.get("task") or self.work.get("done"):
            if (written > self.busy_since - 20) if self.busy else (time.time() - written < 600):
                return self.work
        step = self.step if self.busy else ""
        return {"task": step, "done": [], "next": [], "mood": self.work.get("mood", "")}

    def wake_now(self):
        self.on_wake()

    def toggle_pause(self):
        if self.phase == "listening":
            self.close_mic()
            self.phase = "paused"
        elif self.engine is None and self.phase == "error":
            self.phase, self.note = "loading", ""
            threading.Thread(target=self.listen, daemon=True).start()
        elif self.phase in ("paused", "error"):
            self.open_mic()

    def hide(self):
        self.mini_wanted = False
        self.place_mini(False)

    def quit(self):
        # Leave for certain: a half-closed Kaya would keep the port and block the next one.
        self.session = False
        threading.Timer(1.5, os._exit, (0,)).start()
        self.close_mic()
        self.stop_senses()
        for w in list(webview.windows):
            try:
                w.destroy()
            except Exception:
                pass

    # --- windows ---
    def place_mini(self, show):
        if show != self.mini_shown:
            self.mini_shown = show
            self.mini.show() if show else self.mini.hide()

    def show_mini(self):
        """The desktop icon was opened."""
        if self.session:
            self.show_full()
        else:
            self.mini_wanted = True
            self.place_mini(True)

    def open_overlay(self, view):
        if self.overlay is None:
            title = "Kaya screen"
            self.overlay = w = webview.create_window(
                title, PAGE + "?view=" + view, js_api=Api(self), fullscreen=True,
                frameless=True, easy_drag=False, on_top=True, background_color="#000000")
            w.events.closed += self.overlay_closed
            threading.Thread(target=let_claude_run_behind, args=(title,), daemon=True).start()

    def overlay_closed(self):
        self.overlay = None

    def close_overlay(self):
        w, self.overlay = self.overlay, None
        if w:
            try:
                w.destroy()
            except Exception:
                pass

    def show_full(self):
        self.place_mini(False)
        self.open_overlay("live")

    def step_aside(self, show_claude=False):
        """Keep a small Kaya in the corner, and bring Claude to the front if asked."""
        def go():
            self.close_overlay()
            if show_claude:
                subprocess.run([sys.executable, os.path.join(HERE, "open_claude.py"), "--front"],
                               creationflags=NO_WINDOW, timeout=30)
            if self.session:
                self.place_mini(True)
        threading.Thread(target=go, daemon=True).start()

    # --- microphone ---
    def open_mic(self):
        if self.engine is None:
            return False
        try:
            self.stream = sd.InputStream(samplerate=RATE, channels=1, dtype="int16",
                                         blocksize=800, callback=self.on_audio)
            self.stream.start()
            self.phase, self.note = "listening", ""
            return True
        except Exception as e:
            log("microphone: " + repr(e))
            self.stream = None
            self.phase, self.note = "error", "I can\u2019t reach the microphone"
            return False

    def close_mic(self):
        stream, self.stream = self.stream, None
        if stream:
            try:
                stream.stop()
                stream.close()
            except Exception as e:
                log("closing microphone: " + repr(e))
        if self.engine:
            self.engine.level = 0.0
            self.engine.state = "standby"

    def reopen_mic(self):
        """After sleep, or a headset change, Windows can leave the old stream silent."""
        self.close_mic()
        try:
            sd._terminate()
            sd._initialize()
        except Exception as e:
            log("audio restart: " + repr(e))
        return self.open_mic()

    def on_audio(self, data, frames, when, status):
        try:
            self.audio.put_nowait(data[:, 0].copy())
        except queue.Full:
            pass

    def listen(self):
        try:
            from vosk import KaldiRecognizer, Model, SetLogLevel
            SetLogLevel(-1)
            model = Model(model_name=MODEL)
            phrases = grammar(lambda w: model.vosk_model_find_word(w) >= 0)
            log("listening for: " + ", ".join(p for p in phrases if p.startswith("wake up ")))
            rec = KaldiRecognizer(model, RATE, json.dumps(phrases))
        except (Exception, SystemExit):
            log(traceback.format_exc())
            self.phase, self.note = "error", "Speech model missing. Run install.bat again"
            self.place_mini(True)
            return
        self.engine = WakeEngine(rec, self.on_wake, sensitivity=SENSITIVITY)
        try:
            table = feeling_phrases(lambda w: model.vosk_model_find_word(w) >= 0)
            self.feelings = Feelings(KaldiRecognizer(model, RATE, json.dumps(list(table) + NOT + ["[unk]"])), table)
            self.feelings.log = log
            log("feelings: %d phrases" % len(table))
        except Exception:
            log(traceback.format_exc())
        self.open_mic()
        failures = 0
        while True:
            try:
                block = self.audio.get(timeout=5)
            except queue.Empty:
                if self.phase == "paused":
                    continue
                if self.reopen_mic():
                    failures = 0
                else:
                    failures += 1
                    if failures == 12:  # a minute: worth interrupting for, once
                        self.place_mini(True)
                continue
            if self.phase != "listening":
                continue
            try:
                self.engine.feed(block, time.monotonic())
                if self.feelings and self.session:
                    self.feelings.feed(block, time.monotonic())
            except Exception:
                log(traceback.format_exc())

    # --- waking ---
    def on_wake(self):
        if self.session:
            threading.Thread(target=self.show_full, daemon=True).start()
        elif self.waking.acquire(blocking=False):
            threading.Thread(target=self.wake, daemon=True).start()

    def wake(self):
        try:
            self.mini_wanted = False
            self.place_mini(False)
            self.result = "opening"
            self.open_overlay("wake")
            time.sleep(2.6)
            code = subprocess.run([sys.executable, os.path.join(HERE, "open_claude.py")],
                                  creationflags=NO_WINDOW, timeout=130).returncode
            self.result = {0: "", 2: "button", 3: "window", 4: "browser"}.get(code, "button")
            if code == 0:
                self.start_session()
        except Exception:
            log(traceback.format_exc())
            self.result = "window"
        finally:
            if self.result:
                self.close_overlay()
                self.place_mini(True)
            self.waking.release()
        if self.result:
            time.sleep(10)
            self.result = ""
            if not self.session and not self.mini_wanted:
                self.place_mini(False)

    # --- the call ---
    def start_session(self):
        self.ask, self.ending, self.voice, self.made_way, self.busy = False, False, 0.0, False, False
        if self.feelings:
            self.feelings.now = ""
        self.session = True
        threading.Thread(target=self.follow, daemon=True).start()
        threading.Thread(target=self.follow_lips, daemon=True).start()

    def follow_lips(self):
        self.lips = subprocess.Popen(
            [sys.executable, os.path.join(HERE, "lips.py")], stdout=subprocess.PIPE,
            stdin=subprocess.DEVNULL, text=True, bufsize=1, creationflags=NO_WINDOW)
        for line in self.lips.stdout:
            try:
                self.mouth = json.loads(line)
            except ValueError:
                pass
        self.mouth = None

    def start_senses(self):
        self.senses = subprocess.Popen(
            [sys.executable, os.path.join(HERE, "senses.py")], stdout=subprocess.PIPE,
            stdin=subprocess.DEVNULL, text=True, bufsize=1, creationflags=NO_WINDOW)
        return self.senses

    def follow(self):
        for attempt in range(5):
            self.listen_to(self.start_senses())
            if not self.session:
                return
            log("the call watcher stopped; restarting it")
            self.voice, self.ask, self.busy = 0.0, False, False
            time.sleep(3)

    def listen_to(self, senses):
        for line in senses.stdout:
            try:
                news = json.loads(line)
            except ValueError:
                continue
            self.voice = news.get("voice", self.voice)
            if news.get("busy") and not self.busy:
                self.busy_since = time.time()
            self.busy = news.get("busy", self.busy)
            self.step = news.get("step", self.step) if self.busy else ""
            if "ask" in news:
                self.make_way(news["ask"])
            if news.get("over"):
                self.end_session()
                return

    def make_way(self, ask):
        """An approval sits in Claude, behind the Kaya screen. Uncover it, then come back."""
        if ask and not self.ask and self.overlay:
            self.made_way = True
            self.step_aside()
        elif not ask and self.ask and self.made_way:
            self.made_way = False
            self.show_full()
        self.ask = ask

    def end_session(self):
        self.ending = True
        time.sleep(1.3)
        self.session = False
        self.stop_senses()
        self.close_overlay()
        self.place_mini(False)
        self.ending = False

    def stop_senses(self):
        for p in (self.senses, self.lips):
            if p and p.poll() is None:
                p.terminate()
        self.senses = self.lips = None

    def look(self):
        """One camera frame, only when Claude asks during a call. The screen says so, the
        camera light comes on, and the picture is deleted after two minutes."""
        self.looking = True
        try:
            import cv2
            cam = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            frame = None
            for _ in range(15):  # the first frames are dark while the camera adjusts
                ok, f = cam.read()
                frame = f if ok else frame
                time.sleep(0.05)
            cam.release()
            if frame is None:
                log("camera: no picture")
            else:
                ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 88])
                with open(LOOK, "wb") as out:
                    out.write(jpg.tobytes())
                threading.Timer(120, forget_look).start()
        except Exception:
            log(traceback.format_exc())
        finally:
            self.looking = False

    def watch_work(self):
        """Claude writes what it is doing to now.json; the Kaya screen shows it."""
        first = True
        while True:
            try:
                m = os.path.getmtime(NOW)
                if m != self.work_seen:
                    with open(NOW, encoding="utf-8-sig") as f:
                        d = json.load(f)
                    self.work_seen = m
                    self.work = {"task": str(d.get("task") or "")[:160],
                                 "done": short(d.get("done"))[-4:], "next": short(d.get("next"))[:4],
                                 "mood": str(d.get("mood") or "")}
                    look = d.get("look")
                    if look and look != self.look_seen and self.session and not first:
                        threading.Thread(target=self.look, daemon=True).start()
                    self.look_seen = look
                    if self.session and not first:
                        if d.get("view") == "corner" and self.overlay:
                            self.step_aside()
                        elif d.get("view") == "claude":
                            self.step_aside(show_claude=True)
                        elif d.get("view") == "full" and not self.overlay:
                            self.show_full()
                elif self.work and time.time() - m > 1800:
                    self.work = {}
            except (OSError, ValueError, AttributeError):
                pass
            first = False
            if self.session:
                self.gauges.read()
            time.sleep(1)


def short(items):
    return [str(x)[:90] for x in items] if isinstance(items, list) else []


def forget_look():
    try:
        os.remove(LOOK)
    except OSError:
        pass


class Gauges:
    """How busy the laptop is, in percent. None when Windows does not say."""

    def __init__(self):
        self.cpu = self.memory = None
        self.last = None

    def read(self):
        try:
            k = ctypes.windll.kernel32
            idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
            if k.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
                now = (idle.value, kernel.value + user.value)  # kernel time includes idle
                if self.last and now[1] > self.last[1]:
                    self.cpu = round(100 * (1 - (now[0] - self.last[0]) / (now[1] - self.last[1])))
                self.last = now
            m = (ctypes.c_ulonglong * 8)()  # MEMORYSTATUSEX: two 32-bit fields, then seven 64-bit
            ctypes.cast(m, ctypes.POINTER(ctypes.c_ulong))[0] = 64
            if k.GlobalMemoryStatusEx(ctypes.byref(m)):
                self.memory = int(ctypes.cast(m, ctypes.POINTER(ctypes.c_ulong))[1])
        except Exception:
            pass


def battery():
    try:
        b = (ctypes.c_ubyte * 12)()
        ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(b))
        return {"percent": b[2], "charging": b[0] == 1} if b[2] <= 100 else None
    except Exception:
        return None


def let_claude_run_behind(title):
    """Claude's window slows down when something fully covers it. Windows does not count
    a very slightly see-through window as covering, so the Kaya screen is 99% solid."""
    try:
        u = ctypes.windll.user32
        u.FindWindowW.restype = ctypes.c_void_p
        for _ in range(40):
            hwnd = u.FindWindowW(None, title)
            if hwnd:
                hwnd = ctypes.c_void_p(hwnd)
                u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x80000)
                u.SetLayeredWindowAttributes(hwnd, 0, 253, 2)
                return
            time.sleep(0.1)
    except Exception as e:
        log("see-through: " + repr(e))


class Api:
    """The only functions the page can call."""

    def __init__(self, app):
        self._app = app

    def status(self):
        return self._app.status()

    def mouth(self):
        return self._app.mouth

    def wake_now(self):
        self._app.wake_now()

    def toggle_pause(self):
        self._app.toggle_pause()

    def hide(self):
        self._app.hide()

    def quit(self):
        self._app.quit()

    def step_aside(self):
        self._app.step_aside()

    def show_full(self):
        threading.Thread(target=self._app.show_full, daemon=True).start()


def corner():
    """Bottom right of the desktop, above the taskbar, in scaled pixels."""
    try:
        user32 = ctypes.windll.user32
        user32.SetProcessDPIAware()
        area = (ctypes.c_long * 4)()
        user32.SystemParametersInfoW(48, 0, ctypes.byref(area), 0)
        scale = user32.GetDpiForSystem() / 96
        return int(area[2] / scale) - W - 18, int(area[3] / scale) - H - 18
    except Exception:
        return None, None


def main():
    show = "--show" in sys.argv
    lock = socket.socket()  # one Kaya at a time
    try:
        lock.bind(("127.0.0.1", PORT))
        lock.listen(2)
    except OSError:
        # Already running: ask that one to show its small window. It takes no other request.
        with socket.create_connection(("127.0.0.1", PORT), timeout=2):
            return
    forget_look()  # in case Kaya was closed before it could
    app = Kaya()

    def door():
        while True:
            try:
                lock.accept()[0].close()
                app.show_mini()
            except Exception:
                log(traceback.format_exc())
                time.sleep(1)

    def begin():
        for job in (app.listen, app.watch_work, door,
                    lambda: weather.watch(lambda now: setattr(app, "weather", now), log)):
            threading.Thread(target=job, daemon=True).start()
        if show:
            app.show_mini()

    x, y = corner()
    app.mini = webview.create_window(
        "Kaya", PAGE + "?view=mini", js_api=Api(app), width=W, height=H, x=x, y=y,
        min_size=(W, H), frameless=True, easy_drag=True, on_top=True, resizable=False,
        hidden=True, background_color="#000000")
    app.mini.events.closed += app.quit
    webview.start(begin)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log(traceback.format_exc())
        raise

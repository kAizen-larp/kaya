"""Runs only during a call. Prints one JSON line per change:
voice: how loud the speakers are; ask: Claude is waiting for an approval;
busy: Claude is working on something; step: what, in its own words; over: the call has ended. It only looks. It never presses anything.
"""
import json
import os
import re
import sys
import threading
import time
import traceback

ASK = re.compile(r"^(allow|approve|deny|always allow)\b", re.I)


class CallWatch:
    """The voice button is missing during a call, so its return means the call is over."""

    def __init__(self):
        self.was_on, self.back, self.off = False, 0, 0

    def step(self, names, voice_button, off=False):
        if len(names) < 8:        # window hidden or loading: no news
            return False
        # Out of a call the voice button can be hidden too, behind a half-typed message.
        self.off = self.off + 1 if off else 0
        if self.off >= 8:
            return True
        if voice_button:
            self.back += 1
        else:
            self.was_on, self.back = True, 0
        return self.was_on and self.back >= 2


TOOL = re.compile(r"^(used|read|ran|running|loaded|searched|fetched|edited|created|wrote|viewed|sent|"
                  r"found|using|reading|thinking|allowed|written for)\b", re.I)


JOB = re.compile(r"^(?:(?:now|next|still|i[\u2019']m|i am|also)[, ]+)*([a-z]+ing)\b(.*)", re.I)
NOT_A_JOB = {"nothing", "something", "everything", "anything", "during", "being", "going", "having",
             "according", "talking", "listening", "waiting", "morning", "evening", "sorry", "bring"}


def exact(texts):
    """The latest checkpoint: a short line that names a job, such as "Adding the battery bar".
    Any other sentence is talk, and stays off the screen."""
    for text in reversed(texts):
        text = " ".join(text.split())
        if TOOL.match(text) and not text.endswith("."):
            continue
        for part in reversed(re.split(r"(?<=[.!?:])\s+", text)):
            m = JOB.match(part)
            if not m or m[1].lower() in NOT_A_JOB:
                continue
            job = re.split(r"[,;:(.!?\u2014]| (?:so|since|because|before|while|and then|which|where|that) ", m[1] + m[2])[0].strip()
            if len(job) > 56:
                job = job[:56].rsplit(" ", 1)[0]
            job = re.sub(r"\s+(?:now|the|a|an|and|to|of|in|on|for|with|my|your)$", "", job)
            if len(job.split()) >= 3:
                return job[0].upper() + job[1:]
    return ""


def work_only(rows):
    """(kind, words) of a reply still being written, without what was said aloud on the call."""
    kept, aloud = [], False
    for kind, words in rows:
        if kind == "Image" and words == "Voice reply" or words.startswith(("You said:", "Claude responded:")):
            aloud = True
        elif kind == "Button" and words != "Copy":
            aloud = False           # a piece of work again
        elif kind == "Text" and not aloud and not words.rstrip().endswith("?"):
            kept.append(words)
    return kept


def step_now(win):
    """Claude keeps the reply it is still working on in a group of its own."""
    found = []
    for g in win.descendants(control_type="Group"):
        if (g.element_info.name or "").strip() == "Currently streaming message":
            found += work_only([(e.element_info.control_type, (e.element_info.name or "").strip())
                                for e in g.descendants()])
    return exact(found)


def say(**news):
    print(json.dumps(news), flush=True)


def speakers():
    """The peak meter of the default speakers. This reads a level, not the sound."""
    from ctypes import POINTER, HRESULT, c_float, c_uint, c_void_p
    from comtypes import CLSCTX_ALL, COMMETHOD, GUID, CoCreateInstance, CoInitializeEx, IUnknown
    CoInitializeEx(0)

    class Meter(IUnknown):
        _iid_ = GUID("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")
        _methods_ = [COMMETHOD([], HRESULT, "GetPeakValue", (["out"], POINTER(c_float), "peak"))]

    class Device(IUnknown):
        _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
        _methods_ = [COMMETHOD([], HRESULT, "Activate", (["in"], POINTER(GUID), "iid"),
                               (["in"], c_uint, "ctx"), (["in"], c_void_p, "params"),
                               (["out"], POINTER(POINTER(IUnknown)), "out"))]

    class Devices(IUnknown):
        _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        _methods_ = [COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], c_uint, "flow"),
                               (["in"], c_uint, "mask"), (["out"], POINTER(c_void_p), "all")),
                     COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], c_uint, "flow"),
                               (["in"], c_uint, "role"), (["out"], POINTER(POINTER(Device)), "dev"))]

    told = False
    while True:
        try:
            devices = CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"),
                                       Devices, CLSCTX_ALL)
            meter = devices.GetDefaultAudioEndpoint(0, 0).Activate(
                Meter._iid_, CLSCTX_ALL, None).QueryInterface(Meter)
            last, renew = 0.0, time.time() + 20  # follow a change of speakers
            while time.time() < renew:
                peak = float(meter.GetPeakValue())
                if abs(peak - last) > 0.01 or (peak == 0 and last):
                    say(voice=round(peak, 3))
                    last = peak
                time.sleep(0.06)
        except Exception as e:
            if not told:
                told = True
                log("speaker level:", repr(e))
            time.sleep(3)


def claude():
    desktop, watch, asked, first = Desktop(backend="uia"), CallWatch(), None, True
    working, quiet, step, look, told = False, 9, "", 0, False
    mine = os.path.getmtime(__file__)
    while True:
        if os.path.getmtime(__file__) != mine:
            return              # a newer version of this file: Kaya starts it again
        try:
            win = claude_window(desktop)
            names = [n for n, _ in buttons(win)] if win is not None else []
            ask = any(ASK.search(n) for n in names)
            if ask != asked:
                asked = ask
                say(ask=ask)
            # Claude shows a Stop button for as long as it is working on something.
            quiet = 0 if any(n in ("Stop", "Stop response") for n in names) else quiet + 1
            if names and (quiet < 4) != working:
                working = not working
                say(busy=working)
                step, look = "", 0
            look += 1
            if working and look % 4 == 1:
                try:
                    now = step_now(win)
                    if now and now != step:
                        step = now
                        say(step=step)
                except Exception as e:  # the window changes while it is read
                    if not told:
                        told = True
                        log("reading the step:", repr(e))
            if watch.step(names, pick_voice_button(names) is not None and not in_call(names), off_call(names)):
                log("call ended")
                say(over=True)
                return
            if first and watch.was_on:
                first = False
                log("in a call; controls:", sorted(set(names)))
        except Exception as e:
            log("watching:", repr(e))
        time.sleep(0.6)


if __name__ == "__main__":
    # Kaya has no console, and pywinauto fails on import when it cannot write to one.
    sys.stderr = open(os.devnull, "w")
    from open_claude import buttons, claude_window, in_call, log, off_call, pick_voice_button
    try:
        # Load the Windows library once, here, before the second thread uses it.
        sys.coinit_flags = 0
        from pywinauto import Desktop
        threading.Thread(target=speakers, daemon=True).start()
        claude()
    except Exception:
        log("senses stopped:", traceback.format_exc())

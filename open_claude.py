"""Opens Claude and presses its voice button. Runs as its own short process.

Claude has no link or shortcut that starts voice mode, so this looks for the
button by its accessible name, the way a screen reader does.

Exit codes: 0 voice started (or already on), 2 Claude is open but the button
was not found, 3 the Claude window never appeared, 4 opened in the browser.
"""
import os
import re
import sys
import time

CHAT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat.txt")
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kaya-log.txt")

IN_CALL = re.compile(r"\b(end|stop|leave|exit|close)\b.*\b(voice|call)\b|\bhang up\b|^turn (on|off) microphone$", re.I)
NOT_VOICE = re.compile(r"dictat|microphone|record|settings|transcri|quick write|read aloud", re.I)
VOICE = [re.compile(p, re.I) for p in (
    r"^(use|start|enter|open|turn on) voice( mode)?$",
    r"^voice mode$", r"^talk to claude$",
    r"\bvoice mode\b", r"^(start )?voice( call| chat)?$")]


def target():
    """The chat to open: the one linked in chat.txt, or a new chat if there is none."""
    try:
        with open(CHAT, encoding="utf-8-sig") as f:
            m = re.search(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", f.read(), re.I)
    except OSError:
        m = None
    path = "chat/" + m.group(0).lower() if m else "new"
    return "claude://claude.ai/" + path, "https://claude.ai/" + path


def is_control(name):
    """False for buttons named after a message or a chat, whose words are not controls."""
    return 0 < len(name) <= 40 and not re.match(r"(show message actions|more options)\b", name, re.I)


def in_call(names):
    return any(IN_CALL.search(n or "") for n in names)


def pick_voice_button(names):
    """Index of the best match, or None. Never picks dictation or an end-call button."""
    for pattern in VOICE:
        for i, name in enumerate(names):
            name = (name or "").strip()
            if pattern.search(name) and not NOT_VOICE.search(name) and not IN_CALL.search(name):
                return i
    return None


def log(*parts):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(map(str, parts)) + "\n")


def has_desktop_app():
    import winreg
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "claude"))
        return True
    except OSError:
        return False


def exe_name(pid):
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    k.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    try:
        buf, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        return os.path.basename(buf.value).lower() if ok else ""
    finally:
        k.CloseHandle(h)


def claude_window(desktop):
    """The Claude app itself, never a browser tab that happens to be titled Claude."""
    for w in desktop.windows():
        try:
            if exe_name(w.process_id()) == "claude.exe" and w.is_visible():
                return w
        except Exception:
            continue
    return None


def buttons(win):
    found = []
    for b in win.descendants(control_type="Button"):
        try:
            name = (b.element_info.name or "").strip()
            if is_control(name):
                found.append((name, b))
        except Exception:
            continue
    return found


def front():
    """Only bring Claude's window forward."""
    from pywinauto import Desktop
    win = claude_window(Desktop(backend="uia"))
    if win is None:
        return 3
    if win.is_minimized():
        win.restore()
    win.set_focus()
    return 0


def main():
    app_link, web_link = target()
    if not has_desktop_app():
        os.startfile(web_link)
        return 4
    from pywinauto import Desktop
    desktop = Desktop(backend="uia")

    win = claude_window(desktop)
    if win is not None:
        try:
            if in_call([n for n, _ in buttons(win)]):
                win.set_focus()
                log("a call was already running")
                return 0  # already talking: don't disturb the call
        except Exception as e:
            log("check for a running call failed:", e)

    os.startfile(app_link)
    deadline, names, since = time.time() + 20, [], None
    time.sleep(1.0)
    while time.time() < deadline:
        win = claude_window(desktop)
        if win is not None:
            try:
                found = buttons(win)
                names = [n for n, _ in found]
                i = pick_voice_button(names)
                if i is not None:
                    win.set_focus()
                    found[i][1].invoke()
                    log("pressed:", names[i])
                    return 0
                # A chat always offers the voice button unless a call is on already.
                if len(names) < 8:
                    since = None
                elif since is None:
                    since = time.time()
                elif time.time() - since > 10:
                    log("no voice button, so a call seems to be on; controls:", sorted(set(names)))
                    return 0
            except Exception as e:
                log("retrying:", e)
        time.sleep(0.5)
    if win is None:
        log("Claude window not found")
        return 3
    # Only short control labels, so chat titles stay out of the log.
    log("voice button not found; voice-like labels:",
        [n for n in names if re.search(r"voice|talk|call|speak|audio", n, re.I) and len(n) < 40])
    return 2


if __name__ == "__main__":
    try:
        sys.exit(front() if "--front" in sys.argv else main())
    except Exception as e:
        log("error:", repr(e))
        sys.exit(2)

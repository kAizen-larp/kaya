"""Runs only during a call. Prints one JSON line per change:
voice: how loud the speakers are; ask: Claude is waiting for an approval;
over: the call has ended. It only looks. It never presses anything.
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
        self.was_on, self.back = False, 0

    def step(self, names, voice_button):
        if len(names) < 8:        # window hidden or loading: no news
            return False
        if voice_button:
            self.back += 1
        else:
            self.was_on, self.back = True, 0
        return self.was_on and self.back >= 2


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
    while True:
        try:
            win = claude_window(desktop)
            names = [n for n, _ in buttons(win)] if win is not None else []
            ask = any(ASK.search(n) for n in names)
            if ask != asked:
                asked = ask
                say(ask=ask)
            if watch.step(names, pick_voice_button(names) is not None and not in_call(names)):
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
    from open_claude import buttons, claude_window, in_call, log, pick_voice_button
    try:
        # Load the Windows library once, here, before the second thread uses it.
        sys.coinit_flags = 0
        from pywinauto import Desktop
        threading.Thread(target=speakers, daemon=True).start()
        claude()
    except Exception:
        log("senses stopped:", traceback.format_exc())

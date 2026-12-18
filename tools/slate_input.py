"""Replay the private 'full' solo fixture through Slate on the isolated test desktop."""
import argparse
import ctypes
import json
from pathlib import Path
import re
import time

from slib_tools import ROOT
from palworld_live import bridge, desktop, driver


EXOTIC = "PalSphere_Exotic"


def inventory(call, log):
    call("open")
    time.sleep(1)
    first = call("inspect")
    assert first["count"] == 16 and not first["lift"] and not first["drag"], first
    start = first["items"]
    bag = dict(start)
    bag["-2"] = bag.pop("6")
    swapped = dict(start)
    swapped["0"], swapped["7"] = start["7"], start["0"]
    assert swapped != start

    def step(action, expected=start, rpc=None, lift=False, drag=False):
        offset = log.stat().st_size
        assert call(action)
        time.sleep(0.75)
        actual = call("inspect")
        with log.open("rb") as stream:
            stream.seek(offset)
            calls = re.findall(rb"\[SU-Observe\] rpc=(\w+)", stream.read())
        assert calls == ([rpc] if rpc else []), (action, calls)
        assert actual["items"] == expected and actual["count"] == 16, (action, actual)
        assert actual["drag"] == drag and actual["lift"] == lift, (action, actual)
        if lift:
            assert actual["home"] == 6
        print("PASS", action, calls, flush=True)

    try:
        step("hold", drag=True)
    finally:
        step("release")
    step("lift", lift=True)
    step("lift")
    step("stow", bag, b"RequestMove_ToServer")
    step("cancel_right", bag)
    step("equip", start, b"RequestMove_ToServer")
    step("cancel_drag")
    step("swap", swapped, b"RequestSwap_ToServer")
    step("swap", start, b"RequestSwap_ToServer")
    assert call("close")
    time.sleep(0.8)


def check_bindings(bindings):
    for action, key in [("SphereChange", "A"), ("ThrowObject", "MiddleMouseButton")]:
        assert any(row["Key"]["KeyName"] == key and
                   all(row[k] is False for k in ("bAlt", "bCmd", "bCtrl", "bShift"))
                   for row in bindings[action]), action


def throw(call):
    check_bindings(call("bindings"))
    state = call("stock")
    initial = state["pouch"]
    assert initial == state["smart"] and initial[EXOTIC] == 1
    assert not state["aim"] and not state["shots"] and not state["key"] and not state["middle"]
    seen = set()
    while state["selected"] != EXOTIC:
        assert state["selected"] not in seen and len(seen) < 10, state
        seen.add(state["selected"])
        try:
            assert call("a_down")
            time.sleep(0.15)
            assert call("stock")["key"]
        finally:
            call("a_up")
        time.sleep(0.5)
        state = call("stock")
        assert not state["key"] and state["pouch"] == state["smart"] == initial
    print("PASS SphereChange", state["selected"], flush=True)
    try:
        assert call("middle_down")
        for delay in (0.65, 1.4):
            time.sleep(delay)
            aim = call("stock")
            assert aim["aim"] and aim["middle"] and not aim["shots"], aim
            assert aim["selected"] == EXOTIC and aim["held"].startswith("BP_PalSphere_Exotic_C_"), aim
            assert aim["pouch"] == aim["smart"] == initial, aim
        print("PASS ThrowObject aim", aim["held"], flush=True)
    finally:
        call("middle_up")
    remaining = dict(initial)
    del remaining[EXOTIC]
    shots = set()
    debited = False
    for _ in range(10):
        state = call("stock")
        shots.update(state["shots"])
        assert state["pouch"] == state["smart"] and state["smart"] in (remaining, initial), state
        if state["shots"] and state["smart"] == remaining and state["selected"] == "PalSphere_Giga":
            debited = True
        time.sleep(0.04)
    assert debited and len(shots) == 1 and not state["middle"] and not state["aim"], (state, shots)
    print("PASS ThrowObject release, one observed projectile and one debit", flush=True)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O. Assertions enforce the test fixture.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    parser.add_argument("scenario", choices=("inventory", "throw", "both"))
    args = parser.parse_args()
    dll = args.dll.resolve(strict=True)
    config = driver.Config(driver.default_config(ROOT))
    mods = config.ue4ss / "Mods"
    log = config.ue4ss / "UE4SS.log"
    world = config.worlds["full"]["guid"]
    script = Path(__file__).with_suffix(".lua")
    paths = ";".join((mods / name / "Scripts/?.lua").as_posix()
                     for name in ("SLib", "SpherePouch", "SmartUtilities"))
    prefix = f"local paths={json.dumps(paths + ';', ensure_ascii=False)} "
    prefix += "if not package.path:find(paths, 1, true) then package.path=paths..package.path end "
    d = driver.Driver(config, [])
    with bridge.reserve(config.ue4ss):
        d.attach(driver.process(config))
        status = driver.navigate(config, d.step, "status", [])
        assert status.get("alias") == "full", status
        assert (mods / "SUObserve/enabled.txt").is_file()
        assert b"[SU-Observe] session=start mode=exotic" in log.read_bytes()
        ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
        import win32gui
        desk = desktop.open_desktop()

        session = ""

        def call(action):
            hwnd = desktop.require_isolated(d.game.pid)
            assert hwnd in desk.EnumDesktopWindows() and win32gui.GetClientRect(hwnd) == (0, 0, 2560, 1440)
            params = json.dumps([dll.as_posix(), world, action, session], ensure_ascii=False)[1:-1]
            path = json.dumps(script.as_posix(), ensure_ascii=False)
            return d.menu_call(f"{prefix}return assert(loadfile({path}))({params})")

        session = call("setup")
        assert isinstance(session, str) and session
        time.sleep(0.8)
        if args.scenario != "throw":
            inventory(call, log)
        if args.scenario != "inventory":
            throw(call)


if __name__ == "__main__":
    main()

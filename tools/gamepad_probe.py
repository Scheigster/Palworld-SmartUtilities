"""Run the gamepad prototype on the reserved secondary copy via the shared driver."""
import argparse
import json
from pathlib import Path
import time

from slib_tools import ROOT, SLIB
from palworld_live import bridge, driver


def check(name, result):
    if result.get("error") or result["throw"]:
        raise RuntimeError("Unexpected replay state")
    hold = result["dash_hold"]
    expected = {
        "tool": ["reserve", "tool"],
        "wheel": ["reserve", "cancel", "release"],
        "mount": ["reserve", "mount"],
        "air": ["reserve", "air", "release"],
        "grapple": ["reserve", "grapple", "release"],
        "tap_ls": ["mount"] if hold else [],
        "hold_ls": [] if hold else ["mount"],
        "double_ls": ["air"],
        "quick_ls": ["air"],
    }
    actions = [e["intent"] for e in result["events"] if "intent" in e]
    if actions != expected.get(name, []):
        raise RuntimeError(f"{name} produced unexpected gestures")
    if name.endswith("_ls") and not ({"ls", "ls_tap"} & set(result["seen"])):
        raise RuntimeError("Missing stick input")
    if name == "simultaneous":
        return  # Native aim and weapon switching can both run before the first sample.
    if result["swap"] != (name == "native") or result["aim"] != (name == "aim"):
        raise RuntimeError(f"{name} produced unexpected weapon or aim changes")
    if result["wheel"] != (name == "wheel"):
        raise RuntimeError(f"{name} produced an unexpected palette state")


def replay(d, dll, scenario, moving):
    tools = ROOT / "tools"
    paths = ";".join((p / "?.lua").as_posix() for p in (ROOT / "Scripts", SLIB / "Scripts"))
    world = d.config.worlds["secondary"]["guid"]
    params = ", ".join(map(bridge.lua_text, (dll.as_posix(), world, scenario, moving)))
    script = bridge.lua_text((tools / "gamepad_probe.lua").as_posix())
    gesture = bridge.lua_text((tools / "gamepad.lua").as_posix())
    d.call(f"""
        local replay = assert(loadfile({script}))
        local gesture = assert(loadfile({gesture}))()
        local path = package.path
        package.path = {bridge.lua_text(paths + ";")} .. path
        local ok, value = pcall(replay, gesture, {params})
        package.path = path
        assert(ok, value)
        return value
    """)
    time.sleep(0.9)
    return driver.wait_for(lambda: d.call("return UEB.su_pad.finished and UEB.su_pad or false"),
                           "gamepad replay", 6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dll", type=Path)
    parser.add_argument("--stick", action="store_true", help="Replay L3 instead of Y")
    parser.add_argument("--move", action="store_true", help="Walk forward during L3 tests on clear ground")
    args = parser.parse_args()
    if args.move and not args.stick:
        parser.error("--move requires --stick")
    dll = args.dll.resolve(strict=True)
    config = driver.Config(driver.default_config(ROOT))
    config.check_copy("secondary")
    d = driver.Driver(config, [])
    with bridge.reserve(config.ue4ss):
        d.attach(driver.process(config))
        state = driver.navigate(config, d.step, "status", [])
        if state.get("alias") != "secondary" or state.get("menu"):
            raise ValueError("Load the secondary copy on foot and close all menus")
        cases = ("native", "tool", "wheel", "mount", "air", "grapple", "aim", "simultaneous")
        if args.stick:
            cases = ("tap_ls", "hold_ls", "double_ls", "quick_ls")
        for name in cases:
            result = replay(d, dll, name, args.move)
            print(name, json.dumps(result), flush=True)
            check(name, result)


if __name__ == "__main__":
    main()

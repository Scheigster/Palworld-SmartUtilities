"""PresentMon and process telemetry for the isolated desktop."""

import hashlib
import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from palworld_live import bridge
from slib_tools import PALWORLD_MODS, ROOT

from .checks import require
from .evidence import digest, write


def cache_key(build, revision, route, seconds, collector):
    return hashlib.sha256(json.dumps([build, revision, route, seconds, collector]).encode()).hexdigest()


def inventory(s, script):
    from .session import lua, wait_until

    def request(action):
        return s.driver.call(f"""
            local c = assert(require("SLib.context").get_context())
            local key = table.concat({{c.world,c.player,c.pawn_id,c.controller_id,c.token,c.box_id}}, ":")
            assert(c.pc:HasAuthority() and key == {lua(s.key)})
            local action = {lua(action)}
            local function page()
                local found
                for _, w in ipairs(FindAllOf("WBP_InGameMainMenu_C") or {{}}) do
                    if w:IsVisible() and w:GetOwningPlayer():GetAddress() == c.controller_id then
                        assert(not found)
                        found = w
                    end
                end
                return found
            end
            if action == "poll" then
                local menu = page()
                if not menu or #assert(UEB.perf_inventory) < 12 then return false end
                return tostring(menu:GetAddress())
            end
            if action == "close" then
                local menu = assert(page())
                assert(tostring(menu:GetAddress()) == {lua(address)})
            end
            return assert(loadfile({lua(script.as_posix())}))(action, c.world)
        """)

    address = ""
    elapsed = request("open")
    address = wait_until(lambda: request("poll"))
    row = request("close")
    wait_until(lambda: not s.attach().get("menu"))
    return row | {"open_ms": elapsed}


def run(s, data, args):
    require(
        args.route and args.reference and 60 <= args.seconds <= 1800, "Specify reference, route and duration"
    )
    require(args.action in ("baseline", "inspect"), "Unknown performance action")
    source = PALWORLD_MODS / "tools/perf"
    sys.path.insert(0, str(source))
    import analyze
    import capture

    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", args.reference + "^{commit}"],
        cwd=ROOT,
        text=True,
    ).strip()
    build = bridge.check_build(s.config.exe)
    key = cache_key(
        build,
        revision,
        args.route,
        args.seconds,
        [digest(Path(m.__file__)) for m in (capture, analyze, sys.modules[__name__])]
        + [digest(source / "inventory_menu.lua")],
    )
    cache = s.report.path.parent / "baselines"
    require(cache.resolve() == cache, "Linked baseline directory")
    cache.mkdir(exist_ok=True)
    path = cache / f"{key}.json"
    data.update(reference=revision, route=args.route, key=key)
    if path.exists():
        record = json.loads(path.read_text())
        require(record["key"] == key and record["reference"] == revision, "Mismatched baseline")
        if args.action == "baseline":
            data["reused"] = record
            return
        data["baseline"] = record
    elif args.action != "baseline":
        raise FileNotFoundError("Capture the reference route first")

    if args.action == "baseline":
        expected = subprocess.check_output(["git", "show", revision + ":Scripts/main.lua"], cwd=ROOT)
        installed = (s.mods / "SmartUtilities/Scripts/main.lua").read_bytes()
        require(
            installed.replace(b"\r\n", b"\n") == expected.replace(b"\r\n", b"\n"),
            "Wrong reference entry point",
        )
    game = s.driver.game
    folder = s.report.attempt
    raw = folder / "frames.csv"
    log = s.config.ue4ss / "UE4SS.log"
    offset = log.stat().st_size
    _, handles = capture.watch_threads(game)
    pm = capture.presentmon(game.pid, raw, args.seconds + 3)
    start = time.perf_counter()
    samples = []
    timer = threading.Event()

    def collect():
        with (folder / "system.jsonl").open("x") as stream:
            while time.perf_counter() - start < args.seconds and not timer.is_set():
                require(game.is_running() and bridge.foreground_pid() != game.pid, "Lost background process")
                bridge.desktop.require_isolated(game.pid)
                sample = capture.sample(game, None, handles, pm)
                print(json.dumps(sample), file=stream)
                samples.append(sample)
                timer.wait(0.25)

    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(collect)
        try:
            # One native pause menu, return to title, reload and idle on the same checkpoint.
            from .session import wait_until

            wait_until(lambda: result.done() or time.perf_counter() - start >= 10, timeout=15)
            if result.done():
                result.result()
                raise ValueError("Sampler stopped early")
            data["inventory"] = inventory(s, source / "inventory_menu.lua")
            s.navigate("reload", expected_session=s.key)
            data["reload_end"] = time.perf_counter() - start
            require(data["reload_end"] < args.seconds - 5, "Repeat both captures with a longer window")
            result.result()
        finally:
            timer.set()
    end = time.perf_counter()
    require(
        capture.win32event.WaitForSingleObject(pm, 15000) == capture.win32event.WAIT_OBJECT_0,
        "PresentMon did not finish",
    )
    # The shared parser uses focus to delimit eligible QPC intervals. Supply a
    # measurement window in memory only. The actual desktop stays in the background.
    events = [
        {"event": "focus", "qpc": start},
        {"event": "start", "qpc": start},
        {"event": "stop", "qpc": end},
    ]
    frames = analyze.read_frames(raw, game.pid, events)
    with log.open("rb") as stream:
        stream.seek(offset)
        errors = [
            line for line in stream.read().decode(errors="replace").splitlines() if "error" in line.lower()
        ]
    summary = {
        "key": key,
        "reference": revision,
        "route": args.route,
        "seconds": args.seconds,
        "isolated": True,
        "build": build,
        "errors": errors,
        "peak_rss": max(row["rss"] for row in samples),
        "present": analyze.summarize([ms for _, ms in frames["present"]]),
    }
    data["capture"] = summary
    if args.action == "baseline":
        require(not errors, "Inspect reference log errors")
        write(path, summary)
    else:
        data["delta_ms"] = {
            name: summary["present"][name] - data["baseline"]["present"][name]
            for name in ("median", "p95", "p99", "maximum")
        }
        data["delta_rss"] = summary["peak_rss"] - data["baseline"]["peak_rss"]

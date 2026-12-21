"""The offline runner never imports the live driver or reads live configuration."""

from importlib.metadata import version

from palworld_live import bridge, driver

from . import backup, checks, startup
from .checks import require
from .session import Session


def target(config, guid):
    require(
        config.worlds == {"testings": {"name": "Testings", "guid": guid}} and guid != "0" * 32,
        "Expected only the verified Testings copy",
    )
    config.check_copy("testings")


def closed(s):
    require(driver.process(s.config) is None, "Close Palworld first")


def run(report, cases, args):
    config = driver.Config(driver.default_config(args.project))
    s = Session(config, report)
    folder = report.path / "backup-l1"
    if cases == ["C4"]:
        s.driver.module = "SLib.context"
    statuses = []
    verified = None

    def step(case, data):
        nonlocal verified
        data["events"] = s.driver.events = []
        data["action"] = args.action
        target(config, args.guid)
        if case in ("L2", "L11", "L12", "C2", "L13a", "L13b", "L14", "C4") and args.action in (
            "start",
            "reload",
            "quit",
            "inspect",
            "baseline",
        ):
            require(args.ready, "Confirm package, dependency, profile and save preflight with --ready")
        if case in ("L1", "L15") or args.action in ("checkpoint", "reset"):
            closed(s)
            if case == "L1":
                bridge.check_build(config.exe)
                backup.snapshot(config, folder)
            elif case == "L15":
                if args.action == "restore-world":
                    data["recovery"] = backup.restore(config, folder, args.guid, report.attempt.name)
                backup.verify(folder, args.guid, config)
                require(not (s.mods / "UEBridge/enabled.txt").exists(), "Disable UEBridge")
            else:
                backup.verify(folder, args.guid)
                checkpoint = report.path / "populated"
                if args.action == "checkpoint" and case == "L11":
                    backup.snapshot(config, checkpoint)
                elif args.action == "reset" and case in ("L12", "C2", "L13a", "L13b", "L14", "C4"):
                    data["recovery"] = backup.restore(
                        config, checkpoint, args.guid, report.attempt.name, checkpoint=True
                    )
                else:
                    raise ValueError("Unexpected checkpoint action")
            return "REVIEW"

        if verified is None:
            verified = backup.verify(folder, args.guid)
        world = verified
        require(
            version("ue4ss-bridge") == "1.2.0"
            and (s.mods / "UEBridge/enabled.txt").is_file()
            and config.steam.is_file(),
            "Verify Steam and UEBridge",
        )
        if case == "C1":
            require(args.staging, "Supply --staging")
            startup.dialogs(s, data, args)
            return
        if case == "C3":
            raise FileNotFoundError("Requires separate authorization and the shared world-isolation driver")
        if case not in ("C4", "C3"):
            for name in ("SLib", "SmartUtilities"):
                installed = s.mods / name
                require(
                    not backup.linked(installed)
                    and not backup.linked(installed / "Scripts")
                    and (installed / "enabled.txt").is_file(),
                    "Expected standalone enabled packages",
                )
        if args.action == "start":
            require(case in ("L12", "C2", "L13a", "L13b", "L14"), "Unexpected start action")
        if case == "L2":
            require(args.staging, "Supply the verified O3 staging directory")
            for name in ("SmartUtilities", "SLib"):
                expected = backup.tree(args.staging / "Mods" / name / "Scripts")
                require(
                    backup.tree(s.mods / name / "Scripts") == expected,
                    "Staging differs from deployed scripts",
                )
        if case == "L2" or args.action == "start":
            closed(s)
            startup.healthy(s, data, default=case == "L2")
        state = data["state"] = s.attach()
        if case == "C4":
            require(not state.get("menu"), "Close menus before capture")
            from . import perf

            perf.run(s, data, args)
            return
        require(not state.get("menu") or args.action in ("quick", "details"), "Close menus")
        data["controls"] = s.call("status")
        if case == "L2":
            return
        if case == "L3":
            checks.baseline(s, data, world)
        elif case == "L11" and args.action == "inspect":
            checks.persistence(s, data)
        elif args.action in ("start", "reload", "quit"):
            require(case in ("L11", "L12", "C2", "L13a", "L13b", "L14"), "Unexpected restart case")
            before = data["before"] = s.call("snapshot")
            data["inventory"] = checks.observe(s)
            data["journals"] = checks.journals(s)
            checks.occupants(before)
            if args.action == "reload" and case in ("L13a", "L13b", "L14"):
                expected = {"L13a": (5, 10), "L13b": (9, 6), "L14": (5, 6)}[case]
                require((before["party"]["capacity"], before["size"]) == expected, "Unexpected capacity")
            if args.action == "reload":
                s.navigate("reload", expected_session=s.key)
                after = data["after"] = s.call("snapshot")
                require(
                    checks.occupants(before) == checks.occupants(after) and before["items"] == after["items"],
                    "Reload changed occupants",
                )
                archive = s.scenario("wait-save", case + "-return")
                from palworld_live import archives

                saved = archives.inventory(archive / "source", s.world, config.oodle)
                archives.same({"world": args.guid, "inventory": data["inventory"]["inventory"]}, saved)
            elif args.action == "quit":
                s.navigate("quit", expected_session=s.key)
                s.driver.game.wait(timeout=45)
                from palworld_live import archives

                archive = report.attempt / "exit"
                archives.capture(config, "testings", archive, expected=s.driver.exit_stamp)
                saved = archives.inventory(archive, s.world, config.oodle)
                archives.same({"world": args.guid, "inventory": data["inventory"]["inventory"]}, saved)
                if case == "L11":
                    import live_autosave

                    live_autosave.verify_party(
                        list(checks.occupants(before)[0]),
                        live_autosave.party_ids(*archives.decode(archive, s.world, config.oodle)),
                    )
        else:
            checks.exercise(s, case, data, args)

    with bridge.reserve(config.ue4ss):
        for case in cases:
            status = report.check(case, lambda data, case=case: step(case, data), live=True)
            statuses.append(status)
            if status in ("BLOCKED", "FAIL"):
                break
    return statuses

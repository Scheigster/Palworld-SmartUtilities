"""Keep a single attached driver and pin the player across requests."""

import json
import subprocess
import threading
import time
import uuid
from pathlib import Path

from palworld_live import driver
from slib_tools import ROOT

TOOLS = ROOT / "tools"


def wait_until(read, accept=bool, timeout=5):
    deadline = time.monotonic() + timeout
    timer = threading.Event()
    while True:
        result = read()
        if accept(result):
            return result
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Observation deadline exceeded. Inspect evidence before retrying.")
        timer.wait(min(remaining, 0.045))


def lua(value):
    if isinstance(value, dict):
        return "{" + ",".join(f"[{lua(k)}]={lua(v)}" for k, v in value.items()) + "}"
    if isinstance(value, (tuple, list)):
        return "{" + ",".join(map(lua, value)) + "}"
    return json.dumps(value, ensure_ascii=False)


class Session:
    def __init__(self, config, report):
        self.config = config
        self.report = report
        self.world = config.worlds["testings"]
        self.mods = config.ue4ss / "Mods"
        self.driver = driver.Driver(config, [], ROOT / "Scripts", "party_observer")
        self.driver.lib_scripts = self.mods / "SLib/Scripts"
        self.dll = report.attempt / "slate.dll"
        self.identity = self.key = ""

    def navigate(self, command, targets=(), **options):
        state = driver.navigate(
            self.config, self.driver.step, command, targets, self.driver.restart, **options
        )
        if command in ("load", "reload", "restart"):
            self.identity = ""
            self.key = state["session"]
        return state

    def attach(self):
        if not hasattr(self.driver, "game"):
            self.driver.attach(driver.process(self.config))
        state = self.navigate("status")
        if state.get("alias") != "testings" or (self.key and state["session"] != self.key):
            raise ValueError("Expected the same Testings session")
        self.key = state["session"]
        return state

    def slate(self):
        if not self.dll.exists():
            subprocess.run(
                [
                    "pwsh",
                    "-NoProfile",
                    "-File",
                    TOOLS / "Build-SlateInput.ps1",
                    "-TestWorld",
                    self.world["guid"],
                    "-Output",
                    self.dll,
                ],
                check=True,
            )

    def call(self, action, param=""):
        args = [
            self.mods.as_posix(),
            TOOLS.as_posix(),
            self.world["guid"],
            self.dll.as_posix(),
            self.identity,
            self.key,
            action,
            param,
        ]
        path = lua((Path(__file__).parent / "probe.lua").resolve().as_posix())
        result = self.driver.call(
            f"assert(os.time() < {int(time.time()) + 6}); "
            f"return assert(loadfile({path}))({','.join(map(lua, args))})"
        )
        if result["key"] != self.key:
            raise ValueError("Unexpected player")
        self.identity = result["session"]
        return result["result"]

    def gesture(self, events, target="", rod=False):
        self.slate()
        trace = uuid.uuid4().hex
        self.call(
            "gesture",
            {"events": events, "target": target, "rod": rod, "id": trace, "expires": int(time.time()) + 5},
        )
        return wait_until(lambda: self.call("poll", trace), lambda t: t["done"])["samples"]

    def scenario(self, name, label=None):
        import live_scenarios

        folder = self.report.attempt / (label or name)
        engine = live_scenarios.Scenario(self.driver, self.navigate, folder, name)
        engine.run()
        return folder

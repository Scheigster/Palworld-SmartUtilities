"""Disposable, title-only dependency cases and the healthy startup gate."""

import shutil
import subprocess
import tempfile
from pathlib import Path

from palworld_live import driver
from slib_tools import ROOT

from .backup import linked, tree
from .checks import require
from .session import lua, wait_until

NEXUS = "https://www.nexusmods.com/palworld/mods/6281?tab=files"
STEAM = "https://steamcommunity.com/sharedfiles/filedetails/?id=3859254147"
MATRIX = (
    ("SmartUtilities", "missing", "click_left", NEXUS),
    ("PalworldSmartUtilities", "outdated", "click_left", STEAM),
    ("PalworldSmartUtilities", "outdated", "click_right", None),
    ("SmartUtilitiesTestPkg", "outdated", "back", None),
    ("SmartUtilitiesTestPkg", "outdated", "click_right", STEAM),
    ("SmartUtilities", "incomplete", "click_right", None),
)


def cases(reference):
    if not reference:
        return MATRIX
    ref = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", reference + "^{commit}"], cwd=ROOT, text=True
    ).strip()
    changes = subprocess.check_output(["git", "diff", "--name-only", ref, "--"], cwd=ROOT, text=True)
    if any(Path(p).name in {"dependency_dialog.lua", "native_dialog.lua"} for p in changes.splitlines()):
        return MATRIX
    return MATRIX[:2]


def log(s):
    file = s.config.ue4ss / "UE4SS.log"
    require(file.stat().st_mtime >= s.driver.game.create_time(), "Stale game log")
    return [
        line
        for line in file.read_text(encoding="utf-8", errors="replace").splitlines()
        if "[SmartUtilities]" in line or "Unregistering script hook" in line
    ]


def title(s):
    s.driver.launch()
    require(s.navigate("status").get("title"), "Not at title")


def healthy(s, data, default=True):
    title(s)
    lines = data["startup"] = log(s)
    text = "\n".join(lines)
    require(
        not any(k in text for k in ("Disabled:", "disabled.", "filters unavailable", "error:")),
        "Inspect startup errors",
    )
    if default:
        require(
            "Native combat filters ready" in text
            and "Utility Pals=true Utility Tools=true Smart Spheres=true" in text,
            "Unexpected startup",
        )
    else:
        require("Utility Pals=" in text, "Missing configuration log")
    s.navigate("load", ["testings"])


def dialogs(s, data, args):
    source = args.staging.resolve(strict=True) / "Mods"
    require(source.is_relative_to(s.report.path), "Use verified private staging")
    for mod in ("SmartUtilities", "SLib"):
        tree(source / mod)
    for name in {"SLib", *(r[0] for r in MATRIX)}:
        require(not (s.mods / name).exists() and not linked(s.mods / name), "Stash originals before C1")
    script = lua(Path(__file__).with_name("dialog.lua").resolve().as_posix())

    def call(action="inspect", addr=None):
        value = s.driver.menu_call(f"return assert(loadfile({script}))({lua(action)}, {addr or 'nil'})")
        require(action == "inspect" or value["ok"], "Title action failed")
        return value

    def modal():
        return wait_until(call, lambda d: d["visible"] and not d["loading"], timeout=15)

    def dismiss(d, action):
        call(action, d["addr"])
        wait_until(call, lambda v: not v["visible"])

    for i, (name, reason, action, url) in enumerate(cases(args.reference)):
        require(driver.process(s.config) is None, "Close the game before C1")
        row = data[str(i + 1)] = {"reason": reason, "button": action}
        # Keep each disposable tree on the Mods volume and move it as a unit.
        with tempfile.TemporaryDirectory(dir=s.config.ue4ss) as scratch:
            tmp = Path(scratch)
            shutil.copytree(source / "SmartUtilities", tmp / name)
            if reason != "missing":
                lib = tmp / "SLib"
                shutil.copytree(source / "SLib", lib)
                if reason == "outdated":
                    (lib / "Scripts/SLib/version.lua").write_text("return {major=1,minor=11}\n")
                else:
                    (lib / "Scripts/SLib/targets.lua").unlink()
                lib.rename(s.mods / "SLib")
            (tmp / name).rename(s.mods / name)
            title(s)
            dialog = row["dialog"] = modal()
            require(
                reason in dialog["message"] and "Smart Utilities disabled" in dialog["message"],
                "Unexpected warning",
            )
            dismiss(dialog, action)
            if i == 0:
                call("open_quit")
                quit_dialog = row["quit"] = modal()
                require((quit_dialog["left"], quit_dialog["right"]) == ("Yes", "No"), "Leaked dialog hook")
                dismiss(quit_dialog, "back")
            lines = row["log"] = log(s)
            require(
                any("Disabled: SLib" in line and reason in line for line in lines)
                and not any("Native combat filters ready" in line for line in lines),
                "Gameplay not disabled",
            )
            urls = [
                line.split("Requested SLib download page: ")[1]
                for line in lines
                if "Requested SLib download page: " in line
            ]
            require(urls == ([url] if url else []), "Unexpected download page")
            s.navigate("quit")
            s.driver.game.wait(timeout=45)
            require(driver.process(s.config) is None, "Process still running")
            (s.mods / name).rename(tmp / name)
            if reason != "missing":
                (s.mods / "SLib").rename(tmp / "SLib")

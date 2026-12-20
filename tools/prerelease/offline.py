"""Independent offline jobs, with one output directory per attempt."""

import importlib.util
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from slib_tools import ROOT, SLIB

from .evidence import digest


def verify_packages(folder, staging, sources):
    sums = {}
    for line in (folder / "SHA256SUMS.txt").read_text().splitlines():
        checksum, name = line.split("  ")
        if name in sums:
            raise ValueError("Duplicate checksum")
        sums[name] = checksum.lower()
    files = sorted(folder.glob("*.zip"))
    if set(sums) != {f.name for f in files} or len(files) != len(sources):
        raise ValueError("Unexpected archive list")
    staging.mkdir()
    for path, (mod, root) in zip(files, sorted(sources.items()), strict=True):
        if not path.name.startswith(mod + "-v") or digest(path) != sums[path.name]:
            raise ValueError(f"Bad archive or checksum for {mod}")
        prefix = f"Mods/{mod}/"
        expected = {
            prefix + f.relative_to(root).as_posix(): f for f in (root / "Scripts").rglob("*") if f.is_file()
        }
        expected[prefix + "LICENSE"] = root / "LICENSE"
        with zipfile.ZipFile(path) as archive:
            if sorted(archive.namelist()) != sorted([*expected, prefix + "enabled.txt"]):
                raise ValueError(f"Unexpected runtime files in {mod}")
            archive.extractall(staging)
        for name, source in expected.items():
            if digest(staging / name) != digest(source):
                raise ValueError(f"Package mismatch: {name}")
    return sums


def minhook():
    path = Path(tempfile.gettempdir()) / "SU-MinHook-v1.3.4"
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            clone = Path(tmp) / "src"
            subprocess.run(
                [
                    "git",
                    "clone",
                    "-q",
                    "--depth",
                    "1",
                    "--branch",
                    "v1.3.4",
                    "https://github.com/TsudaKageyu/minhook.git",
                    clone,
                ],
                check=True,
            )
            try:
                clone.rename(path)
            except FileExistsError:
                pass
    return path  # Build.ps1 checks the exact commit and clean tree on every use.


def run(report, cases, args):
    out = report.attempt

    def job(case, data):
        def command(*cmd):
            with (out / f"{case}.log").open("xb") as log:
                result = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=False)
            data["exit"] = result.returncode
            result.check_returncode()

        ps = ["pwsh", "-NoProfile", "-File"]
        if case == "O1":
            workers = ["-n", "auto"] if importlib.util.find_spec("xdist") else []
            data["workers"] = workers or ["serial"]
            xml = out / "pytest.xml"
            command(
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-ra",
                "--durations=10",
                *workers,
                f"--junitxml={xml}",
                "tests",
            )
            suite = ET.parse(xml).find("testsuite")
            data.update(suite.attrib)
            data["skips"] = [node.get("message") for node in suite.iter("skipped")]
            if data["skips"] or os.name != "nt":
                return "REVIEW"
        elif case == "O2":
            binary = out / "Combat.dll"
            command(
                *ps,
                "native/Build.ps1",
                "-MinHook",
                minhook(),
                "-Output",
                binary,
                *(["-GameExecutable", args.exe] if args.exe else []),
            )
            data["sha256"] = digest(binary)
            if data["sha256"] != digest(ROOT / "Scripts/SmartUtilities/Combat.dll"):
                raise ValueError("Rebuilt Combat.dll differs")
            if not args.exe:
                return "REVIEW"
        else:
            folder = args.packages or out / "packages"
            if not args.packages:
                command(
                    *ps,
                    "tools/Build-Release.ps1",
                    "-Version",
                    args.version,
                    "-IncludeSLib",
                    "-OutDir",
                    folder,
                )
            data["sha256"] = verify_packages(folder, out / "staging", {"SLib": SLIB, "SmartUtilities": ROOT})
            if f"SmartUtilities-v{args.version}.zip" not in data["sha256"]:
                raise ValueError("Wrong candidate version")

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(report.check, case, lambda data, c=case: job(c, data)) for case in cases]
        return [f.result() for f in futures]

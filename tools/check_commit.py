"""Run the same read-only checks on the Git index locally and in CI."""

from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

import check_lua
from slib_tools import ROOT

BASELINE = Path("tools/luals-baseline.txt")


def diagnostics(root, report):
    for uri, findings in report.items():
        decoded = unquote(urlsplit(uri).path)
        path = Path(decoded.removeprefix("/") if sys.platform == "win32" else decoded)
        name = path.relative_to(root).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        for finding in findings:
            start = finding["range"]["start"]
            line, column = start["line"], start["character"]
            rule = finding["code"]
            source = lines[line] if line < len(lines) else ""
            # Ignore line shifts and indentation, but distinguish multiple accesses on one line.
            offset = column - (len(source) - len(source.lstrip()))
            key = f"{name} | {rule} | {offset} | {source.strip()}"
            message = f"{name}:{line + 1}:{column + 1} [{rule}] {finding['message']}"
            yield key, finding["severity"], message


def check_report(root, report):
    known = Counter((root / BASELINE).read_text(encoding="utf-8").splitlines())
    ignored = failures = 0
    for key, severity, message in diagnostics(root, report):
        if severity == 2 and known[key] > 0:
            known[key] -= 1
            ignored += 1
        else:
            print(message)
            failures += 1
    print(f"LuaLS: {ignored} known warnings, {failures} blocking diagnostics, {known.total()} unused entries.")
    return int(bool(failures))


def main():
    with TemporaryDirectory(prefix="smart-utilities-") as folder:
        root = Path(folder).resolve()
        subprocess.run(["git", "checkout-index", "--all", f"--prefix={root.as_posix()}/"], cwd=ROOT, check=True)
        quality = subprocess.call(
            ["pwsh", "-NoProfile", "-File", "tools/Test-Quality.ps1", "-Strict", "-IndexRoot", root], cwd=ROOT
        )
        if quality:
            return quality
        report = root / ".tmp/diagnostics.json"
        status = check_lua.run(root, "Warning", report)
        if status not in (0, 1) or not report.is_file():
            raise SystemExit(f"LuaLS failed to generate a report (exit {status}).")
        data = json.loads(report.read_text(encoding="utf-8"))
        if status and not data:
            raise SystemExit("LuaLS failed without diagnostics.")
        return check_report(root, data or {})


if __name__ == "__main__":
    sys.exit(main())

"""Run from the checkout with python tools/prerelease."""

import argparse
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slib_tools import PALWORLD_MODS, ROOT, SLIB

from prerelease import plan
from prerelease.evidence import Report, private, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only", required=True, help="Comma-separated IDs or phases: " + ", ".join(plan.PHASES)
    )
    parser.add_argument("--run", required=True, help="Private run name under docs-local/pre-release")
    parser.add_argument("--project", type=Path, default=ROOT, help="Checkout owning the private report")
    parser.add_argument("--version")
    parser.add_argument("--viewport", nargs=2, type=int)
    parser.add_argument("--staging", type=Path)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--packages", type=Path)
    parser.add_argument("--execute", action="store_true", help="Allow the selected live operations")
    parser.add_argument("--ready", action="store_true", help="Confirm dependency and save preflight")
    parser.add_argument("--guid", help="Independently verified Testings GUID")
    parser.add_argument("--action", default="inspect")
    parser.add_argument("--reference", help="Published reference revision")
    parser.add_argument("--route", help="Repeatable performance route and environment identifier")
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    try:
        cases = plan.select(args.only)
    except ValueError as exc:
        parser.error(str(exc))
    print(" -> ".join(cases), flush=True)
    if args.plan:
        return 0
    offline = cases[0].startswith("O")
    if "O3" in cases and not args.version:
        parser.error("Supply --version for O3")
    if not offline and not (args.execute and args.guid):
        parser.error("Live steps require --execute and --guid")
    if len(cases) > 1 and args.action != "inspect":
        parser.error("Select a single case for a specific action")
    if not offline and sys.version_info < (3, 12):
        parser.error("Use Python 3.12+ for Windows junction checks")
    path = private(args.project.resolve(strict=True), args.run)
    report = Report(path)
    start = time.monotonic()
    revisions = {}
    for folder in (ROOT, SLIB, PALWORLD_MODS):
        revisions[folder.name] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=folder, text=True
        ).strip()
    write(
        report.attempt / "scope.json",
        {
            "args": vars(args)
            | {
                "project": str(args.project),
                "exe": str(args.exe),
                "packages": str(args.packages),
                "staging": str(args.staging),
            },
            "revisions": revisions,
            "changes": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        },
    )
    if offline:
        from prerelease.offline import run
    else:
        from prerelease.live import run
    statuses = run(report, cases, args)
    print(f"{time.monotonic() - start:.2f}s | {report.report}")
    if len(statuses) != len(cases) or set(statuses) - {"PASS", "REVIEW"}:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

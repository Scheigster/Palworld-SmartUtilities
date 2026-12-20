"""Private, append-only evidence. A failed retry never erases an earlier result."""

import hashlib
import json
import re
import subprocess
import threading
import time
import uuid


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def private(root, name):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", name):
        raise ValueError("Invalid run name")
    path = root / "docs-local" / "pre-release" / name
    if path.resolve() != path or "savegames" in path.as_posix().lower().split("/"):
        raise ValueError("Expected private directory outside SaveGames without links")
    subprocess.run(["git", "check-ignore", "-q", "--", path / "report.md"], cwd=root, check=True)
    return path


def write(path, data):
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)


class Report:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.path = path
        self.attempt = path / ("attempt-" + uuid.uuid4().hex[:12])
        self.attempt.mkdir(parents=True)
        self.report = path / "report.md"
        if self.report.resolve() != self.report:
            raise ValueError("Linked report")
        if not self.report.exists():
            self.report.write_text(
                "# Smart Utilities pre-release\n\n**Verdict** — INCOMPLETE\n", encoding="utf-8"
            )
        with self.lock, self.report.open("a", encoding="utf-8") as file:
            file.write("\n| Check | Result | Seconds | Evidence |\n|---|---|---:|---|\n")

    def record(self, case, status, seconds, details):
        path = self.attempt / f"{case}.json"
        write(path, {"case": case, "status": status, "seconds": seconds, "details": details})
        line = f"| {case} | {status} | {seconds:.2f} | {path.relative_to(self.path).as_posix()} |"
        print(line, flush=True)
        with self.lock, self.report.open("a", encoding="utf-8") as file:
            print(line, file=file)

    def check(self, case, action, *, live=False):
        start = time.monotonic()
        details = {}
        try:
            status = action(details) or ("REVIEW" if live else "PASS")
        except Exception as exc:  # noqa: BLE001 - preserve partial evidence for every failing check
            status = "BLOCKED" if isinstance(exc, (TimeoutError, ImportError, FileNotFoundError)) else "FAIL"
            details["error"] = f"{type(exc).__name__}: {exc}"
            print(details["error"], flush=True)
        self.record(case, status, time.monotonic() - start, details)
        return status

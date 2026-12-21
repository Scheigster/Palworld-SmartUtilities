"""Protocol order is independent of the order of CLI arguments."""

PHASES = {
    "offline": ("O1", "O2", "O3"),
    "backup": ("L1",),
    "c1": ("C1",),
    "populated": tuple(f"L{i}" for i in range(2, 12)),
    "restarts": ("L12", "C2", "L13a", "L13b", "L14"),
    "isolation": ("C3",),
    "perf": ("C4",),
    "restore": ("L15",),
}
ORDER = sum(PHASES.values(), ())


def select(spec):
    ids = [case for part in spec.split(",") for case in PHASES.get(part, [part])]
    if len(set(ids)) != len(ids) or set(ids) - set(ORDER):
        raise ValueError("Unknown or overlapping check(s)")
    if set(ids).intersection(PHASES["offline"]) and not set(ids) <= set(PHASES["offline"]):
        raise ValueError("Finish offline checks before live work")
    return [case for case in ORDER if case in ids]

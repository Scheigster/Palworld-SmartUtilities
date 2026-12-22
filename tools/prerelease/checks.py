"""Reusable observations and explicit gestures for a populated Testings session."""

import time

import live_autosave
from palworld_live import archives, probe

from .evidence import digest
from .session import wait_until

GESTURES = {
    "L6": {
        "tap": [(50, "ls_down"), (170, "ls_up")],
        "long": [(50, "ls_down"), (290, "ls_up"), (800, "sample")],
        "double": [(50, "ls_down"), (130, "ls_up"), (220, "ls_down"), (400, "ls_up")],
        "alt": [(20, "alt_down"), (100, "alt_up")],
        **{
            role: [(20, "alt_down"), (60, key + "_down"), (130, key + "_up"), (180, "alt_up")]
            for role, key in zip(("ground", "water", "air", "unused"), ("one", "two", "three", "four"))
        },
    },
    "L9": {
        "wheel": [
            (20, "alt_down"),
            (100, "scroll_down"),
            (360, "scroll_down"),
            (620, "scroll_down"),
            (880, "scroll_down"),
            (1140, "scroll_up"),
            (1400, "alt_up"),
        ],
        "pages": [
            (20, "y_down"),
            (450, "right_pad_down"),
            (510, "right_pad_up"),
            (650, "down_pad_down"),
            (710, "down_pad_up"),
            (850, "left_pad_down"),
            (910, "left_pad_up"),
            (1050, "right_pad_down"),
            (1110, "right_pad_up"),
            (1250, "down_pad_down"),
            (1310, "down_pad_up"),
            (1450, "y_up"),
        ],
        "cancel": [(20, "alt_down"), (500, "sample"), (520, "alt_up")],
        "grapple": [(20, "lt_down"), (90, "y_down"), (560, "sample"), (580, "y_up"), (650, "lt_up")],
        "context": [(20, "alt_down"), (100, "alt_up")],
    },
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def occupants(snapshot):
    def row(container):
        slots = container["slots"] or {}
        return tuple(slots.get(str(i)) for i in range(container["capacity"]))

    groups = (
        row(snapshot["party"]),
        row(snapshot["box"]),
        sorted((row(c) for c in snapshot["workers"]), key=str),
    )
    ids = [v for group in [*groups[:2], *groups[2]] for v in group if v]
    require(len(ids) == len(set(ids)) and "0-0-0-0" not in ids, "Invalid or duplicate Pal")
    return groups


def observe(s):
    return probe.observe(s.driver.call, s.world["guid"], archives.PLAYER)


def baseline(s, data, world):
    current = data["current"] = s.call("snapshot")
    party, _, _ = occupants(current)
    require(len(party) == 9 and current["size"] == 10, "Unexpected capacities")
    before = data["inventory"] = observe(s)
    from palworld_live import bridge

    level, user = [
        bridge.decompress(s.config.oodle, (world / file).read_bytes())
        for file in ("Level.sav", f"Players/{archives.UID}.sav")
    ]
    saved = live_autosave.party_ids(level, user)
    require(tuple(None if x == "0-0-0-0" else x for x in saved) == party, "Party differs from L1")
    original = archives.verify_inventory(level, user, s.world, (), pending_exit=False)
    data["delta"] = archives.changes(original, {"world": s.world["guid"], "inventory": before["inventory"]})
    require(not data["delta"], "Inventory differs from L1")
    s.scenario("wait-save", "baseline")


def journals(s):
    root = s.mods / "shared"
    patterns = ("SmartUtilities_state_store.json*", "SmartUtilities_tools-" + s.world["guid"] + "-0-0-0-1.json*")
    return {path.name: digest(path) for pattern in patterns for path in root.glob(pattern)}


def persistence(s, data):
    data["journals_before"] = journals(s)
    before = data["before"] = s.call("snapshot")
    party, box, workers = occupants(before)
    require(workers and all(party) and len(party) == 9, "Missing worker or party records")
    obs = data["inventory"] = observe(s)
    weapons = obs["inventory"]["WeaponLoadOut"]
    require(
        weapons["capacity"] == 10 and {6, 7, 8, 9} <= {i["slot"] for i in weapons["items"]},
        "Fill all four tool slots",
    )
    initial = s.scenario("wait-save") / "source"
    reference = archives.inventory(initial, s.world, s.config.oodle)
    live_autosave.verify_party(
        list(party), live_autosave.party_ids(*archives.decode(initial, s.world, s.config.oodle))
    )
    folder = s.scenario("party-reload")  # Includes sealed replay and a fresh return save.
    after = data["after"] = s.call("snapshot")
    require((party, box, workers) == occupants(after), "Party, storage or workers changed")
    require(before["items"] == after["items"], "Tool or bag identities changed")
    returned = data["returned"] = observe(s)
    for stage in ("before", "during", "exit", "return"):
        saved = archives.inventory(folder / stage, s.world, s.config.oodle)
        delta = data[stage + "_delta"] = archives.changes(reference, saved)
        require(not delta, f"Inventory changed at {stage}")
    data["live_delta"] = archives.changes(
        reference, {"world": s.world["guid"], "inventory": returned["inventory"]}
    )
    require(not data["live_delta"], "Return save differs from live inventory")
    data["journals_after"] = journals(s)
    require(data["journals_after"] == data["journals_before"], "Inspect journal changes on reload")


def quick(s, data, args):
    s.slate()
    start = data["original"] = s.call("inventory")
    require(
        start.get("pick") and start.get("bag") and start["pick"] != start["bag"], "Need two distinct picks"
    )
    require(args.viewport, "Supply the verified viewport width and height")
    w, h = args.viewport
    require(w > 0 and w * 9 == h * 16, "Expected 16:9")
    current = start
    trace = data["swaps"] = []
    for i in range(4):
        if i == 2:
            s.call("focus_bag", current)
            wait_until(lambda: s.call("inventory"), lambda r: r.get("source") == -2)
        s.call("quick", dict(current, mouse=i < 2, x=round(w * 410 / 2560), y=round(h * 290 / 1440)))
        previous = current
        current = wait_until(
            lambda: s.call("inventory"),
            lambda r, previous=previous: (
                r.get("bag") == previous["pick"] and r.get("pick") == previous["bag"]
            ),
        )
        trace.append(current)
        require(current["page"] == start["page"] and current["quick"], "QuickEquip or page changed")


def sphere(s, data, action):
    if action in ("wild", "alpha"):
        s.slate()
        aimed = data["aim"] = s.call("aim", action == "alpha")
        wait_until(lambda: s.call("sphere"), lambda v: v.get("target") == aimed["id"])
    initial = data["initial"] = s.call("sphere")
    if action in ("wild", "alpha"):
        require(
            initial.get("target") == aimed["id"] and bool(initial.get("boss_bar")) == (action == "alpha"),
            "Target or gauge changed",
        )
    if action == "turn":
        s.slate()
        s.call("turn")
        data["turned"] = wait_until(lambda: s.call("sphere"), lambda v: not v.get("target"))
    elif action != "inspect":
        require(action in ("wild", "alpha", "cycle"), "Unknown sphere action")
        pick = initial.get("pick")
        require(pick and len(pick["owned"]) >= 3, "Need an eligible target and three sphere tiers")
        key = {"A": "a", "Two": "two", "E_AccentAigu": "two"}.get(initial["binding"]["keys"][0])
        require(key, "Unsupported sphere key")
        trace = data["steps"] = []
        owned = pick["owned"]
        start = owned.index(pick["id"])
        for offset in range(int(pick["already_selected"]), 3):
            wanted = owned[(start + offset) % len(owned)]
            s.gesture([(20, key + "_down"), (100, key + "_up")], target=initial["target"])

            def reached(v, wanted=wanted):
                require(
                    all(v.get(k) == initial[k] for k in ("target", "counts", "loadout")),
                    "Sphere target, stock or loadout changed",
                )
                return v.get("current") == wanted

            trace.append(wait_until(lambda: s.call("sphere"), reached))


def exercise(s, case, data, args):
    action = args.action
    if case == "L10":
        sphere(s, data, action)
    elif case == "L8" and action == "quick":
        quick(s, data, args)
    elif case == "L4" and action == "palbox":
        s.slate()
        s.call("palbox")
        data["gesture"] = s.gesture([(60, "f_down"), (140, "f_up")])
    elif case == "L4" and action == "details":
        s.slate()
        focus = data["start"] = s.call("focus")
        require(focus.get("pal") and not focus["list"], "Focus a utility Pal first")
        for stage, expected in (("opened", True), ("closed", False)):
            s.call("detail", focus)
            focus = data[stage] = wait_until(
                lambda: s.call("focus"), lambda f, expected=expected: f["list"] == expected
            )
            require(focus["pal"] == data["start"]["pal"], "Focus changed")
    elif case == "L7" and action == "work":
        samples = data["work"] = []
        start = time.monotonic()
        for i in range(8):
            wait_until(lambda i=i: time.monotonic() >= start + i * 2)
            samples.append(s.call("work"))
    elif case == "L9" and action == "cast":
        require(data["controls"]["weapon"] == 9 and not data["controls"]["fishing"], "Aim the equipped rod")
        data["cast"] = s.gesture(
            [(20, "neutral"), (50, "right_down"), (750, "left_down"), (950, "left_up"), (1100, "right_up")],
            rod=True,
        )
        wait_until(lambda: s.call("status"), lambda row: row["fishing"])
        trace = data["lock"] = s.gesture(
            [
                (20, "alt_down"),
                (90, "scroll_down"),
                (200, "alt_up"),
                (500, "y_down"),
                (580, "y_up"),
                (950, "sample"),
            ],
            rod=True,
        )
        require(all(row["weapon"] == 9 and row["fishing"] for row in trace), "Fishing lock lost")
    elif action in GESTURES.get(case, {}):
        data["trace"] = s.gesture(GESTURES[case][action])
        require(all(v.get("frame_ms") is not None for v in data["trace"]), "Missing frame clock")
        if action == "pages":
            require(len({v["selected"] for v in data["trace"]}) == 1, "Browsing cycled a Pal")
    else:
        require(action == "inspect", "Unsupported action")
        data["snapshot"] = s.call("snapshot")
        occupants(data["snapshot"])
        if case in ("L5", "L7", "L8", "L9", "L12", "L13a", "L13b", "L14", "C2"):
            data["inventory"] = observe(s)
        if case in ("L7", "L12"):
            data["combat"] = s.call("combat")

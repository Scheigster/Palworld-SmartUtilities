"""Verify a native Palworld autosave while its party menu stays open."""

import json
from pathlib import Path
import re
import struct
import time

from slib_tools import ROOT, SLIB
from palworld_live.bridge import arguments, connect, copy_snapshot, lua_text, reserve, signature, world_and_player

SLOT_ARRAY = b"Slots\0\x0e\0\0\0ArrayProperty\0"
GUID = b"Guid\0" + bytes(17)
SLOT_NUM = b"\x08\0\0\0SlotNum\0\x0c\0\0\0IntProperty\0"


def verify_party(*parties):
    baseline = parties[0]
    if len(baseline) != 9 or len(set(baseline)) != 9 or "0-0-0-0" in baseline:
        raise ValueError("Expected nine distinct occupied party slots")
    if any(party != baseline for party in parties[1:]):
        raise ValueError("Autosave or live state contains a different party")


def party_ids(level, player):
    field = player.index(b"OtomoCharacterContainerId\0")
    guid_at = player.index(GUID, field, field + 180) + len(GUID)
    container = player[guid_at : guid_at + 16]
    section = level.index(b"CharacterContainerSaveData\0")
    owner = level.index(container, section)
    slots = level.index(SLOT_ARRAY, owner, owner + 2048)
    length = struct.unpack_from("<Q", level, slots + 24)[0]
    end = slots + 52 + length
    blob = level[slots + 52 : end]
    if not level.startswith(SLOT_NUM, end) or struct.unpack_from("<i", level, end + 37)[0] != 9:
        raise ValueError("Expected nine slots in the saved party")
    if struct.unpack_from("<i", blob)[0] != 9:
        raise ValueError("Expected nine saved character records")
    records = {}
    for match in re.finditer(rb"RawData\x00", blob):
        pos = match.start()
        has_index = b"SlotIndex\0" in blob[max(0, pos - 53) : pos]
        index = struct.unpack_from("<i", blob, pos - 8)[0] if has_index else 0
        if index in records:
            raise ValueError("Duplicate saved slot index")
        records[index] = "-".join(map(str, struct.unpack_from("<4i", blob, pos + 72)))
    if set(records) != set(range(9)):
        raise ValueError("Missing or unexpected saved slot index")
    return [records[i] for i in range(9)]


def snapshot(files, folder, oodle, expected_stamp=None):
    data = copy_snapshot(files, folder, oodle, expected_stamp)
    return None if data is None else party_ids(*data[:2])


def run(args, *, call=None, include_meta=False, emit=print):
    world, player = world_and_player(args)
    files = (world / "Level.sav", world / "Players" / f"{args.uid}.sav")
    if include_meta:
        files += (world / "LevelMeta.sav",)
    deadline = time.monotonic() + args.timeout
    lua_deadline = int(time.time()) + args.timeout + 2
    states = []
    if call is None:
        call = connect(args)
    args.artifacts.mkdir(parents=True, exist_ok=False)
    baseline = snapshot(files, args.artifacts / "before", args.oodle)
    if baseline is None:
        raise ValueError("Reference save changed while copying")
    verify_party(baseline)
    script = lua_text(Path(__file__).with_suffix(".lua").resolve().as_posix())
    code = (
        # The shared live driver checks this key before changing worlds.
        "assert(not UEB.smart_utility_test or UEB.smart_utility_test().finished, 'Test already running'); "
        f"UEB.smart_utility_test = assert(loadfile({script}))("
        f"{lua_text((ROOT / 'Scripts').as_posix())}, {lua_text((SLIB / 'Scripts').as_posix())}, "
        f"{{ world = {lua_text(world.name)}, player = {lua_text(player)}, expires = {lua_deadline}, "
        f"expected = {{{','.join(map(lua_text, baseline))}}} }}); return true"
    )
    try:
        call(code)
        reference = saved = current = None
        while time.monotonic() < deadline:
            result = call(f"return UEB.smart_utility_test({'true' if saved else 'false'})")
            for event in result["events"][len(states) :]:
                states.append(event)
                state = event["state"]
                emit(state, flush=True)
                if state == "failed":
                    raise ValueError(event["data"])
                if state == "open":
                    current = event["data"]
                    verify_party(baseline, current)
                    reference = signature(files)
                if state == "complete":
                    if saved is None:
                        raise ValueError("Menu closed without a verified autosave")
                    verify_party(baseline, current, saved, event["data"])
                    emit("Autosave preserved all nine InstanceIds while the native party menu was open.")
                    return
            if reference is not None and saved is None:
                stamp = signature(files)
                if all(new[0] > old[0] for new, old in zip(stamp, reference)):
                    time.sleep(0.35)
                    try:
                        saved = snapshot(files, args.artifacts / "during", args.oodle, stamp)
                    except PermissionError:
                        continue
                    if saved is not None:
                        verify_party(baseline, current, saved)
            time.sleep(0.2)
        raise TimeoutError("No matching autosave and close confirmation before the deadline")
    finally:
        (args.artifacts / "events.json").write_text(json.dumps(states, indent=2), encoding="utf-8")


def main():
    parser = arguments(__doc__)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Fa-f0-9]{32}", args.uid) or args.game_pid <= 0:
        parser.error("Provide a valid player GUID and game PID")
    try:
        with reserve(args.ue4ss):
            run(args)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"Live test failed: {error}\n")


if __name__ == "__main__":
    main()

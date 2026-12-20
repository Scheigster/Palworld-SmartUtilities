"""Back up only the configured solo copy. Never follow mod junctions."""

import json
import shutil

from .evidence import digest, write

MODS = ("SmartUtilities", "SLib", "shared", "DarnMenu", "SpherePouch", "mods.txt")


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def tree(path, dest=None, *, links=False):
    result = {}

    def walk(src, target):
        name = src.relative_to(path).as_posix()
        if linked(src):
            if not links:
                raise ValueError(f"Unexpected link at {name}")
            result[name] = {"target": str(src.resolve(strict=True))}
        elif src.is_dir():
            result[name] = "directory"
            if target:
                target.mkdir(parents=True)
            for child in src.iterdir():
                walk(child, target / child.name if target else None)
        else:
            result[name] = digest(src)
            if target:
                target.parent.mkdir(parents=True, exist_ok=True)
                with src.open("rb") as source, target.open("xb") as out:
                    shutil.copyfileobj(source, out)
                if digest(target) != result[name]:
                    raise ValueError(f"Copy mismatch at {name}")

    walk(path, dest)
    return result


def files(entries):
    return {k: v for k, v in entries.items() if isinstance(v, str) and v != "directory"}


def markers(mods):
    return {
        mod.name: {
            "enabled": (mod / "enabled.txt").is_file(),
            "links": {p.name: str(p.resolve(strict=True)) for p in mod.iterdir() if linked(p)},
        }
        for mod in mods.iterdir()
        if mod.is_dir() and not linked(mod)
    }


def snapshot(config, folder):
    save = config.files("testings")[0].parent
    mods = config.ue4ss / "Mods"
    folder.mkdir()
    manifest = {"guid": save.name, "save": tree(save, folder / "world"), "markers": markers(mods), "mods": {}}
    for name in MODS:
        src = mods / name
        if src.exists():
            manifest["mods"][name] = tree(src, folder / "Mods" / name, links=True)
    write(folder / "manifest.json", manifest)
    verify(folder, save.name, config)


def load(folder):
    data = json.loads((folder / "manifest.json").read_text(encoding="utf-8-sig"))
    if "TestingsGuid" not in data:
        return data, folder / "world"

    # Import the original PowerShell manifest without rewriting its evidence.
    def hashes(key):
        return {k: v["Sha256"].lower() for k, v in data[key].items()}

    mods = {
        name: hashes(key)
        for name, key in (
            ("SLib", "SLibFiles"),
            ("shared", "SharedFiles"),
            ("SmartUtilities", "SmartUtilitiesFiles"),
        )
    }
    mods["mods.txt"] = {".": data["ModsTxtSha256"].lower()}
    recorded = {
        m["Name"]: {
            "enabled": m["EnabledTxt"],
            "links": {link["Name"]: link["Target"] for link in m["SubLinks"]},
        }
        for m in data["ModsState"]
        if m["IsDir"]
    }
    guid = data["TestingsGuid"]
    return {"guid": guid, "save": hashes("SaveFiles"), "mods": mods, "markers": recorded}, folder / (
        "save-" + guid
    )


def verify(folder, guid, config=None):
    if folder.resolve() != folder:
        raise ValueError("Linked backup")
    data, world = load(folder)
    if data["guid"] != guid or not set(data["mods"]) <= set(MODS):
        raise ValueError("Wrong backup")
    expected = files(data["save"])
    if not {"Level.sav", "LevelMeta.sav", "Players/" + "0" * 31 + "1.sav"} <= expected.keys():
        raise ValueError("Incomplete world backup")
    if files(tree(world)) != expected:
        raise ValueError("Damaged backup")
    for name, contents in data["mods"].items():
        if files(tree(folder / "Mods" / name)) != files(contents):
            raise ValueError(f"Damaged {name} backup")
    if config:
        mods = config.ue4ss / "Mods"
        if files(tree(config.files("testings")[0].parent)) != expected:
            raise ValueError("World differs from backup")
        if markers(mods) != data["markers"]:
            raise ValueError("Mod list, enabled markers or junction targets changed")
        for name, contents in data["mods"].items():
            if files(tree(mods / name, links=True)) != files(contents):
                raise ValueError(f"Restoration mismatch for {name}")
    return world


def restore(config, folder, guid, stamp, *, checkpoint=False):
    """Swap verified trees while offline. Retain every displaced tree for recovery."""
    world = verify(folder, guid)
    data, _ = load(folder)
    save = config.files("testings")[0].parent
    if save.name != guid or save.parent.parent.name.lower() != "savegames":
        raise ValueError("Unexpected Testings location")
    parent = save.parent.parent.parent / ("SU-" + stamp)
    jobs = [(world, save, parent)]
    if checkpoint:
        mods = config.ue4ss / "Mods"
        for name, entries in data["mods"].items():
            if any(isinstance(v, dict) for v in entries.values()):
                raise ValueError("Checkpoint must contain standalone packages")
            jobs.append((folder / "Mods" / name, mods / name, config.ue4ss / ("SU-" + stamp)))

    prepared = []
    for source, dest, outside in jobs:
        if outside.resolve() != outside or dest.resolve() != dest or linked(dest):
            raise ValueError("Unexpected link during restore")
        outside.mkdir(exist_ok=True)
        old, new = outside / (dest.name + ".old"), outside / (dest.name + ".new")
        if old.exists() or new.exists() or linked(old) or linked(new):
            raise ValueError("Recovery path exists")
        if dest.exists():
            tree(dest)
        copied = tree(source, new)
        if tree(new) != copied:
            raise ValueError("Staging mismatch")
        prepared.append((dest, old, new))

    verify(folder, guid)
    applied = []
    try:
        for dest, old, new in prepared:
            if dest.exists():
                dest.rename(old)
            applied.append((dest, old, new))
            new.rename(dest)
        verify(folder, guid, config)
    except BaseException:
        for dest, old, new in reversed(applied):
            if dest.exists():
                dest.rename(new)
            if old.exists():
                old.rename(dest)
        raise
    return [str(old) for _, old, _ in applied if old.exists()]

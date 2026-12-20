import hashlib
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest
from conftest import REPO_ROOT, SLIB


@pytest.mark.skipif(os.name != "nt", reason="The deploy script creates NTFS junctions")
def test_deploy_copy_preserve_and_link(tmp_path):
    mods = tmp_path / "Mods/NativeMods/UE4SS/Mods"
    mods.mkdir(parents=True)
    target = mods / "SmartUtilities/Scripts"
    deploy = REPO_ROOT / "Deploy-Mod.ps1"

    def run(*options):
        subprocess.run(["pwsh", "-NoProfile", "-File", str(deploy),
                        "-PalworldDir", str(tmp_path), *options], check=True)

    subprocess.run(["pwsh", "-NoProfile", "-File", str(SLIB / "Deploy-Mod.ps1"),
                    "-PalworldDir", str(tmp_path)], check=True)
    assert (mods / "SLib/Scripts/SLib/pal_ui.lua").is_file()
    run()
    for module in ("i18n", "journal", "json", "pals", "pal_picker", "pal_status", "pal_controls", "hud", "input", "gestures", "shortcuts", "targets"):
        assert (mods / f"SLib/Scripts/SLib/{module}.lua").is_file()
    assert (target / "main.lua").exists()
    for name in ("Combat.dll", "MinHook-LICENSE.txt"):
        assert (target / "SmartUtilities" / name).read_bytes() == (REPO_ROOT / "Scripts/SmartUtilities" / name).read_bytes()
    (target / "config.lua").write_text("return { language='en' }")
    run("-PreserveConfig")
    assert "language='en'" in (target / "config.lua").read_text()
    run("-Link")
    assert target.samefile(REPO_ROOT / "Scripts")
    run()
    assert not target.samefile(REPO_ROOT / "Scripts")


def test_deploy_rejects_duplicate_legacy_installation(tmp_path):
    mods = tmp_path / "Mods/NativeMods/UE4SS/Mods"
    legacy = mods / "SmartUtility"
    legacy.mkdir(parents=True)
    marker = legacy / "existing-data"
    marker.write_text("keep")
    result = subprocess.run(
        ["pwsh", "-NoProfile", "-File", str(REPO_ROOT / "Deploy-Mod.ps1"),
         "-PalworldDir", str(tmp_path)],
        check=False, capture_output=True,
    )
    assert result.returncode and b"Move the existing SmartUtility" in result.stderr
    assert marker.read_text() == "keep"
    assert not (mods / "SmartUtilities").exists()
    assert not (mods / "PalSchema").exists()


def test_main_requires_slib_1_12(lua):
    main_lua = (REPO_ROOT / "Scripts/main.lua").as_posix()
    lua.execute(f"""
        package.loaded["SLib.version"] = {{ major = 1, minor = 11 }}
        printed = {{}}
        print = function(msg) printed[#printed + 1] = tostring(msg) end
        dofile("{main_lua}")
        assert(#printed == 1 and printed[1]:find("SLib 1.12", 1, true))
    """)


@pytest.mark.skipif(os.name != "nt", reason="Windows deployment")
def test_deploy_refuses_slib_older_than_1_12(tmp_path):
    mods = tmp_path / "Mods/NativeMods/UE4SS/Mods"
    lib = mods / "SLib/Scripts/SLib"
    lib.mkdir(parents=True)
    (lib / "pal_ui.lua").write_text("return {}")
    for module in ("inventory_view", "input", "gestures"):
        (lib / f"{module}.lua").write_text("return {}")
    (lib / "version.lua").write_text("return { major = 1, minor = 11 }")
    result = subprocess.run(["pwsh", "-NoProfile", "-File", str(REPO_ROOT / "Deploy-Mod.ps1"),
                             "-PalworldDir", str(tmp_path)], check=False, capture_output=True)
    assert result.returncode and b"SLib 1.12" in result.stderr
    assert not (mods / "SmartUtilities").exists()


def test_distribution_only_copies_runtime_files(tmp_path):
    source, game = tmp_path / "source", tmp_path / "game"
    mods = game / "Mods/NativeMods/UE4SS/Mods"
    mods.mkdir(parents=True)
    shutil.copytree(REPO_ROOT / "Scripts", source / "Scripts")
    deploy = shutil.copy(REPO_ROOT / "Deploy-Mod.ps1", source)
    runtime = {p.relative_to(source / "Scripts") for p in (source / "Scripts").rglob("*") if p.is_file()}
    for extra in ("Scripts/debug.lua", "Scripts/SmartUtilities/test.lua", "Scripts/SmartUtilities/Combat.pdb",
                  "Scripts/SmartUtilities/setting.bak", "Scripts/config.lua.tmp"):
        (source / extra).write_text("development only")
    subprocess.run(["pwsh", "-NoProfile", "-File", str(SLIB / "Deploy-Mod.ps1"),
                    "-PalworldDir", str(game)], check=True)
    subprocess.run(["pwsh", "-NoProfile", "-File", str(deploy), "-PalworldDir", str(game)],
                   env=dict(os.environ, SLIB_ROOT=str(SLIB)), check=True)
    target = mods / "SmartUtilities"
    assert {p.relative_to(target) for p in target.rglob("*") if p.is_file()} == (
        {Path("Scripts") / name for name in runtime} | {Path("enabled.txt")})
    assert not (mods / "PalSchema").exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows release packaging")
def test_build_release_produces_only_the_runtime_archive(tmp_path):
    out = tmp_path / "dist"
    subprocess.run(
        ["pwsh", "-NoProfile", "-File", str(REPO_ROOT / "tools/Build-Release.ps1"),
         "-Version", "1.0.0-rc1", "-OutDir", str(out)],
        env=dict(os.environ, SLIB_ROOT=str(SLIB)),
        check=True,
    )
    main_zip = out / "SmartUtilities-v1.0.0-rc1.zip"
    assert list(out.glob("*.zip")) == [main_zip]
    expected_main = {
        f"Mods/SmartUtilities/Scripts/{p.relative_to(REPO_ROOT / 'Scripts').as_posix()}"
        for p in (REPO_ROOT / "Scripts").rglob("*") if p.is_file()
    } | {"Mods/SmartUtilities/enabled.txt", "Mods/SmartUtilities/LICENSE"}
    with zipfile.ZipFile(main_zip) as zf:
        assert set(zf.namelist()) == expected_main
        assert zf.testzip() is None
        assert zf.read("Mods/SmartUtilities/Scripts/SmartUtilities/Combat.dll") == (
            REPO_ROOT / "Scripts/SmartUtilities/Combat.dll"
        ).read_bytes()
    lines = (out / "SHA256SUMS.txt").read_text(encoding="utf-8").strip().splitlines()
    expected_sums = [f"{hashlib.sha256(main_zip.read_bytes()).hexdigest().upper()}  {main_zip.name}"]
    assert lines == expected_sums


@pytest.mark.skipif(os.name != "nt", reason="Windows release packaging")
def test_release_with_separate_slib_loads_from_clean_extraction(lua, tmp_path):
    out = tmp_path / "release"
    subprocess.run(
        ["pwsh", "-NoProfile", "-File", str(REPO_ROOT / "tools/Build-Release.ps1"),
         "-Version", "1.0.0-rc1", "-OutDir", str(out), "-IncludeSLib"],
        env=dict(os.environ, SLIB_ROOT=str(SLIB)), check=True,
    )
    archives = sorted(out.glob("*.zip"))
    version = lua.execute((SLIB / "Scripts/SLib/version.lua").read_text())
    assert [p.name for p in archives] == [
        f"SLib-v{version.major}.{version.minor}.zip", "SmartUtilities-v1.0.0-rc1.zip"
    ]
    assert sorted((out / "SHA256SUMS.txt").read_text().splitlines()) == sorted(
        f"{hashlib.sha256(p.read_bytes()).hexdigest().upper()}  {p.name}" for p in archives
    )
    ue4ss = tmp_path / "clean install" / "UE4SS"
    for path, mod, source in zip(archives, ("SLib", "SmartUtilities"), (SLIB, REPO_ROOT), strict=True):
        with zipfile.ZipFile(path) as archive:
            assert archive.testzip() is None
            expected = {f"Mods/{mod}/{p.relative_to(source).as_posix()}"
                        for p in (source / "Scripts").rglob("*") if p.is_file()}
            assert set(archive.namelist()) == expected | {f"Mods/{mod}/enabled.txt", f"Mods/{mod}/LICENSE"}
            assert archive.read(f"Mods/{mod}/LICENSE") == (source / "LICENSE").read_bytes()
            archive.extractall(ue4ss)
        assert (ue4ss / "Mods" / mod / "enabled.txt").is_file()

    mods = ue4ss / "Mods"
    lua.globals().package.path = ";".join(
        (mods / mod / "Scripts/?.lua").as_posix() for mod in ("SmartUtilities", "SLib")
    )
    lua.globals().package.cpath = ""
    for mod in ("SLib", "SmartUtilities"):
        for path in (mods / mod / "Scripts" / mod).glob("*.lua"):
            lua.globals().require(f"{mod}.{path.stem}")
    lua.execute("""
        local config = require("config")
        local settings = require("SmartUtilities.settings")
        local cfg = assert(settings.resolve(settings.import(config)))
        assert(cfg.progression == "milestones" and cfg.master == "LeftAlt")
        assert(not config.debug and not config.debug_unlock_all)
    """)

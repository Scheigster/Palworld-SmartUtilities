import hashlib
import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest
from conftest import REPO_ROOT, SLIB, require_mod

PACK = REPO_ROOT / "PalSchema" / "SmartUtilities"


def read(relative):
    return json.loads((PACK / relative).read_text(encoding="utf-8"))


def test_medal_shop_appends_four_localized_key_items(lua):
    items = read("items/gear.json")
    offers = read("raw/DT_ItemShop.json")["DT_ItemShopCreateData"]["Medal_Shop_1"]["productDataArray"]["Items"]
    assert {row["StaticItemId"]: row["OverridePrice"] for row in offers} == {
        "SmartUtility_Ground": 50, "SmartUtility_Glider": 75,
        "SmartUtility_Water": 100, "SmartUtility_Air": 150,
    }
    assert len(items) == len(offers) == 4
    for role in require_mod(lua, "SmartUtilities.slot_definitions").list.values():
        item = items[role.item]
        assert item["TypeA"] == "Essential" and item["MaxStackCount"] == 1
        assert item["IconTexture"].startswith("$resource/SmartUtilities/")
        icon = PACK / "resources/images" / (Path(item["IconTexture"]).name + ".png")
        assert icon.read_bytes().startswith(b"\x89PNG")
        for lang in ("fr", "en"):
            texts = read(f"translations/{lang}/gear.json")
            assert texts["DT_ItemNameText"]["ITEM_NAME_" + role.item]
            assert texts["DT_ItemDescriptionText"]["ITEM_DESC_" + role.item]


@pytest.mark.skipif(os.name != "nt", reason="The deploy script creates NTFS junctions")
def test_deploy_copy_preserve_and_link(tmp_path):
    mods = tmp_path / "Mods/NativeMods/UE4SS/Mods"
    (mods / "PalSchema/mods").mkdir(parents=True)
    target = mods / "SmartUtilities/Scripts"
    companion = mods / "PalSchema/mods/SmartUtilities"
    deploy = REPO_ROOT / "Deploy-Mod.ps1"

    def run(*options):
        subprocess.run(["pwsh", "-NoProfile", "-File", str(deploy),
                        "-PalworldDir", str(tmp_path), *options], check=True)

    subprocess.run(["pwsh", "-NoProfile", "-File", str(SLIB / "Deploy-Mod.ps1"),
                    "-PalworldDir", str(tmp_path)], check=True)
    assert (mods / "SLib/Scripts/SLib/pal_ui.lua").is_file()
    run()
    assert (target / "main.lua").exists() and not companion.exists()
    for name in ("Combat.dll", "MinHook-LICENSE.txt"):
        assert (target / "SmartUtilities" / name).read_bytes() == (REPO_ROOT / "Scripts/SmartUtilities" / name).read_bytes()
    (target / "config.lua").write_text("return { language='en' }")
    run("-PreserveConfig", "-PalSchema")
    assert "language='en'" in (target / "config.lua").read_text()
    assert (companion / "items/gear.json").exists()
    run("-Link", "-PalSchema")
    assert target.samefile(REPO_ROOT / "Scripts") and companion.samefile(PACK)
    run("-PalSchema")
    assert not target.samefile(REPO_ROOT / "Scripts") and not companion.samefile(PACK)


@pytest.mark.parametrize(("legacy_path", "options"), [
    ("SmartUtility", []),
    ("PalSchema/mods/SmartUtility", ["-PalSchema"]),
])
def test_deploy_rejects_duplicate_legacy_installation(tmp_path, legacy_path, options):
    mods = tmp_path / "Mods/NativeMods/UE4SS/Mods"
    legacy = mods / legacy_path
    legacy.mkdir(parents=True)
    marker = legacy / "existing-data"
    marker.write_text("keep")
    result = subprocess.run(
        ["pwsh", "-NoProfile", "-File", str(REPO_ROOT / "Deploy-Mod.ps1"),
         "-PalworldDir", str(tmp_path), *options],
        check=False, capture_output=True,
    )
    assert result.returncode and b"Move the existing SmartUtility" in result.stderr
    assert marker.read_text() == "keep"
    assert not (mods / "SmartUtilities").exists()
    assert not (mods / "PalSchema/mods/SmartUtilities").exists()


def test_main_requires_slib_1_6(lua):
    main_lua = (REPO_ROOT / "Scripts/main.lua").as_posix()
    lua.execute(f"""
        package.loaded["SLib.version"] = {{ major = 1, minor = 5 }}
        printed = {{}}
        print = function(msg) printed[#printed + 1] = tostring(msg) end
        dofile("{main_lua}")
        assert(#printed == 1 and printed[1]:find("SLib 1.6", 1, true))
    """)


@pytest.mark.skipif(os.name != "nt", reason="Windows deployment")
def test_deploy_refuses_slib_older_than_1_6(tmp_path):
    mods = tmp_path / "Mods/NativeMods/UE4SS/Mods"
    lib = mods / "SLib/Scripts/SLib"
    lib.mkdir(parents=True)
    (lib / "pal_ui.lua").write_text("return {}")
    (lib / "version.lua").write_text("return { major = 1, minor = 5 }")
    result = subprocess.run(["pwsh", "-NoProfile", "-File", str(REPO_ROOT / "Deploy-Mod.ps1"),
                             "-PalworldDir", str(tmp_path)], check=False, capture_output=True)
    assert result.returncode and b"SLib 1.6" in result.stderr
    assert not (mods / "SmartUtilities").exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows deployment")
def test_distribution_only_copies_runtime_files(tmp_path):
    source, game = tmp_path / "source", tmp_path / "game"
    mods = game / "Mods/NativeMods/UE4SS/Mods"
    (mods / "PalSchema/mods").mkdir(parents=True)
    for folder in ("Scripts", "PalSchema"):
        shutil.copytree(REPO_ROOT / folder, source / folder)
    deploy = shutil.copy(REPO_ROOT / "Deploy-Mod.ps1", source)
    runtime = {p.relative_to(source / "Scripts") for p in (source / "Scripts").rglob("*") if p.is_file()}
    pack = {p.relative_to(PACK) for p in PACK.rglob("*") if p.is_file()}
    for extra in ("Scripts/debug.lua", "Scripts/SmartUtilities/test.lua", "Scripts/SmartUtilities/Combat.pdb",
                  "Scripts/SmartUtilities/setting.bak", "Scripts/config.lua.tmp", "PalSchema/SmartUtilities/raw/dev.json",
                  "PalSchema/SmartUtilities/resources/images/draft.png"):
        (source / extra).write_text("development only")
    subprocess.run(["pwsh", "-NoProfile", "-File", str(SLIB / "Deploy-Mod.ps1"),
                    "-PalworldDir", str(game)], check=True)
    subprocess.run(["pwsh", "-NoProfile", "-File", str(deploy), "-PalworldDir", str(game), "-PalSchema"],
                   env=dict(os.environ, SLIB_ROOT=str(SLIB)), check=True)
    target = mods / "SmartUtilities"
    companion = mods / "PalSchema/mods/SmartUtilities"
    assert {p.relative_to(target) for p in target.rglob("*") if p.is_file()} == (
        {Path("Scripts") / name for name in runtime} | {Path("enabled.txt")})
    assert {p.relative_to(companion) for p in companion.rglob("*") if p.is_file()} == pack


@pytest.mark.skipif(os.name != "nt", reason="Windows release packaging")
def test_build_release_produces_clean_main_and_companion_archives(tmp_path):
    out = tmp_path / "dist"
    subprocess.run(
        ["pwsh", "-NoProfile", "-File", str(REPO_ROOT / "tools/Build-Release.ps1"),
         "-Version", "1.0.0-rc1", "-OutDir", str(out)],
        env=dict(os.environ, SLIB_ROOT=str(SLIB)),
        check=True,
    )
    main_zip = out / "SmartUtilities-v1.0.0-rc1.zip"
    companion_zip = out / "SmartUtilities-PalSchema-v1.0.0-rc1.zip"
    expected_main = {
        f"Mods/SmartUtilities/Scripts/{p.relative_to(REPO_ROOT / 'Scripts').as_posix()}"
        for p in (REPO_ROOT / "Scripts").rglob("*") if p.is_file()
    } | {"Mods/SmartUtilities/enabled.txt"}
    expected_companion = {
        f"Mods/PalSchema/mods/SmartUtilities/{p.relative_to(PACK).as_posix()}"
        for p in PACK.rglob("*") if p.is_file()
    }
    with zipfile.ZipFile(main_zip) as zf:
        assert set(zf.namelist()) == expected_main
        assert zf.testzip() is None
        assert zf.read("Mods/SmartUtilities/Scripts/SmartUtilities/Combat.dll") == (
            REPO_ROOT / "Scripts/SmartUtilities/Combat.dll"
        ).read_bytes()
    with zipfile.ZipFile(companion_zip) as zf:
        assert set(zf.namelist()) == expected_companion
        assert zf.testzip() is None
    lines = (out / "SHA256SUMS.txt").read_text(encoding="utf-8").strip().splitlines()
    expected_sums = [
        f"{hashlib.sha256(path.read_bytes()).hexdigest().upper()}  {path.name}"
        for path in (main_zip, companion_zip)
    ]
    assert lines == expected_sums

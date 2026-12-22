# Smart Utilities

Target single-player Palworld 1.1 on Windows (Steam build 27199634), UE4SS v4.0.0 and Lua 5.4.

Write repository and GitHub content in English, including code, comments, configuration, READMEs, docs, commits, issues, labels, milestones, pull requests, reviews, discussions and release notes. Keep localized resources and player-facing translations in their target languages. Reply to the user in French.

Follow the [commit and release policy](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/RELEASES.md). Use English Conventional Commits with an imperative title of at most 72 characters. Before publication, prepare separate technical and player drafts and wait for approval of both texts for the exact revision and version.

For issue creation, substantial revision or triage, follow the shared issue-writing guide with English prose and headings ("User impact" and "Acceptance criteria"). Keep attribution, type, readiness and priority conventions. Preserve quoted evidence and third-party authorship.

Update both English and French when changing player-facing text.

## SLib and local setup

- Install SLib 1.12 or later in the 1.x series as a separate UE4SS mod beside SmartUtilities. `Scripts/main.lua` loads it from `../SLib/Scripts` relative to the installed mod directory. DarnMenu is optional.
- For development, use `../Palworld-SLib` and the Palworld-Mods workspace (`../..` under `MyMods`, `../Palworld-Mods` for sibling clones). Set `SLIB_ROOT` and `PALWORLD_MODS_ROOT` for alternate source roots. Use the revisions in [CI](.github/workflows/ci.yml) to reproduce a failure. The deployed mods cannot substitute for these checkouts.
- Reuse SLib directly for session checks, inventory access, transfers, journals, widgets, the Pal picker, shortcuts and sphere tracking. Keep gameplay decisions in `Scripts/SmartUtilities/`. For example, `SLib.targets` tracks the target and `sphere_selector.lua` chooses the sphere.
- When a change needs a new SLib API, check the version gates in `Scripts/main.lua` and `Deploy-Mod.ps1`, the CI pin, [installation requirements](README.md#installation) and `tests/test_pack.py`. Update the deployment allowlist when adding or renaming runtime modules.

## Protect saves and live objects

- Run engine calls on the GameThread. Never touch UObjects in `LoopAsync`. Defer click handling until `ProcessEvent` returns. In delayed callbacks, reacquire the context and check the same player, pawn, containers and originating menu before acting.
- Install the party size hook before a world loads. Never shrink at the title screen. Keep the physical order in `slot_definitions.lua` independent of tower unlock order. The party menu guard may temporarily hide empty slots only on the two party screens.
- A failed read is unknown. Abort the operation. Only shrink after verifying every extra slot is empty. Keep withdrawals available when a module is disabled.
- Check capacity before recalling a Pal. In `ue4ss_adapter.lua`, verify both endpoints by InstanceId before and after each native swap, even if the call throws. Base workers need `RequestSwapWorkerSlot_ToServer` because a generic swap leaves their actors behind.
- Select equipped tools in place through `direct_tools.lua`. For inventory edits, preserve the journal and transfer checks in `tools.lua` and `SLib.item_transfer`. Keep legacy recovery paths intact.
- Persist IDs and plain data through `SLib.journal` in `state_store.lua` and `tool_store.lua`. Store journals in `Mods/shared/` with the `SmartUtilities_` prefix via `storage.lua` (migrating legacy files beside `Scripts` automatically) so the mod folder holds no runtime data. Preserve unreadable files and backups.

## Settings and UI

- Before sourcing visual assets, adding icons or generating development previews, follow the [shared visual asset rules](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/VANILLA_UI.md#visual-assets).
- Keep gameplay defaults and migrations in `settings.lua` and live option flags in `menu_schema.lua`. DarnMenu imports gameplay settings once. The saved profile still wins after DarnMenu is uninstalled. Technical overrides stay in `Scripts/config.lua`.
- Before changing UI, follow the [vanilla UI procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/VANILLA_UI.md). Capture the in-game reference before coding and provide before and after screenshots.
- Route notifications through `notify` in `Scripts/main.lua` and `SLib.hud_toast`. Outside debug mode, reserve toasts for slot removal and inventory locks. Keep contextual prompts on their targets.

## Checks and deployment

Run PowerShell 7 from the repository root. Install test dependencies with `python -m pip install pytest lupa`. Run only the checks relevant to the change.

| Change | Command |
| --- | --- |
| Lua syntax and default bindings | `python -m pytest -q tests/test_lua_syntax.py` |
| Pal transfers and recovery | `python -m pytest -q tests/test_slots.py tests/test_safety.py` |
| Tool selection | `python -m pytest -q tests/test_direct_tools.py` |
| Sphere recommendations | `python -m pytest -q tests/test_smart_spheres.py` |
| Windows deployment and ZIP contents | `python -m pytest -q tests/test_pack.py` |
| Native filters | `pwsh -NoProfile -File ./native/Build.ps1` runs the C++ tests and rebuilds the tracked `Combat.dll` with MSVC x64 and MinHook v1.3.4. |

For local deployment, close Palworld and [deploy SLib first](README.md#from-source). Restart the game after deployment. Avoid hot reload.

Validate engine behavior on a reserved save copy. Follow the [shared UEBridge procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/LIVE_TESTS.md) and [Smart Utilities scenarios](docs/LIVE_TESTS.md). Use the shared `.venv-live` and `live.local.toml` in Palworld-Mods. For slot changes, compare occupants after saving and reloading. Report offline checks and in-game results separately.

# Smart Utilities pre-release test plan

Run this plan for one Windows single-player candidate. Deliver a private report even if the first check fails. A verdict covers the tested revision and packages only. Leave publication, tagging and release notes to the [release process](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/RELEASES.md).

## 1. Start the report before testing

From the repository root in PowerShell 7, create a private report from the [template](#report-template) and fill it in as you go. Keep reports, captures and saves out of Git and public tickets. Leave tracked files unchanged.

```pwsh
$run = "$(Get-Date -Format yyyyMMdd-HHmmss)-$(git rev-parse --short HEAD)"
$out = "docs-local/pre-release/$run"
$report = "$out/report.md"
git check-ignore -q -- $report
if ($LASTEXITCODE -ne 0) { throw "Report path must be ignored" }
$plan = Get-Content docs/PRE_RELEASE.md -Raw
$template = [regex]::Match($plan, '(?ms)^```markdown\r?\n(.+?)\r?\n^```')
if (!$template.Success) { throw "Missing report template" }
New-Item -ItemType Directory -Path $out -ErrorAction Stop
New-Item -ItemType File -Path $report -Value $template.Groups[1].Value -ErrorAction Stop
```

- Record the version, full commit, working tree changes, SLib and Palworld-Mods revisions, game build, UE4SS, Lua, enabled mods and profile. Resolve source roots as in [AGENTS.md](../AGENTS.md). Compare with the [CI pins](../.github/workflows/ci.yml). Keep the actual candidate dependencies for the live run.
- Review the diff since the last published version against the [player guide](../README.md). Select [conditional cases](#conditional-coverage) now. Add a reproduction and expected result for each changed behavior missing below. Use [live observations](LIVE_TESTS.md) for reproduction details only. Start every result as `NOT RUN`.
- Run commands one at a time. Record exit codes and evidence before advancing. On failure, finish independent offline checks. Resolve any failed or missing required offline check before launching the game.

## 2. Check the candidate offline

**O1 — Existing tests.** Use Windows Python with `pytest` and `lupa`. Run the following groups together once for the candidate. Keep slow tests last and use the failing node IDs for diagnosis. Include new relevant tests found in the diff.

```pwsh
$groups = @(
    'lua_syntax dependency modules darn'
    'safety slots plans session runtime'
    'combat mount_status mount_recall gamepad'
    'tools direct_tools inventory_ui pickaxe context_tools resource_tracking grapple_aim'
    'smart_spheres'
    'live_autosave live_scenarios manual_observer slate_input'
    'pack'
)
$cases = ($groups -split ' ') | ForEach-Object { "tests/test_$_.py" }
python -m pytest -q -ra --durations=5 --junitxml="$out/pytest.xml" @cases
```

Record totals and reasons for skips. Check `DARN_MENU_SCRIPTS` if the optional DarnMenu integration skips. Windows deployment, ZIP extraction and Lua loading must run. The live driver tests here exercise the harness only.

**O2 — Native filters.** Set `$gameExe` to the installed shipping executable and `$version` to the candidate version. Use MSVC x64 and the pinned MinHook checkout selected by the build script. Write the test build outside `Scripts`.

```pwsh
pwsh -NoProfile -File ./native/Build.ps1 -GameExecutable $gameExe -Output "$out/Combat.dll"
Get-FileHash "$out/Combat.dll", "./Scripts/SmartUtilities/Combat.dll"
```

Require both C++ tests to pass. Investigate any hash mismatch before claiming the shipped DLL was verified. Keep the candidate binary intact.

**O3 — Packages.** Use the exact candidate ZIPs and checksum file if supplied. Otherwise build once for this run.

```pwsh
pwsh -NoProfile -File ./tools/Build-Release.ps1 -Version $version -IncludeSLib -OutDir "$out/packages"
Get-FileHash "$out/packages/*.zip"
```

Match both SHA-256 values to `SHA256SUMS.txt`. Extract to an empty staging directory. Compare runtime files to the candidate sources including `Combat.dll`, defaults, markers and licenses. Reject extra journals, profiles, test helpers or missing files. Keep these ZIPs for every healthy startup.

## 3. Protect the test world and check startup

**L1 — Isolation.** Read the local Palworld-Mods [shared procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/LIVE_TESTS.md) before touching the installation. Use its `.venv-live`, `live.local.toml` and UEBridge setup. Check for a mod-local override. On the shared machine only `testings` (Testings) is reserved. Verify its folder GUID and solo metadata. Never open, register or modify Palpagos Islands or its records. Ignore historical `full` and `secondary` aliases.

With Palworld closed, back up Testings, matching journals and backups, profiles, configs, mod folders, enabled markers and junction targets. Verify a file list and hashes outside SaveGames. Preserve every dependency owning saved items, including any GUID-bound Sphere Pouch modules. Stop before loading on a missing dependency, unverified backup, unknown build or ambiguous world. Run C1 here if triggered.

**L2 — Title.** Install the extracted SLib first, then Smart Utilities, with no development links. Preserve the matching journals for populated saves. Use a fresh settings profile without DarnMenu first. Set `$workspace` to the Palworld-Mods root. Keep Steam open, use only the isolated desktop and keep its read-only viewer visible. Send no Windows input.

```pwsh
$live = Join-Path $workspace '.venv-live/Scripts/python.exe'
& $live tools/live.py doctor
& $live tools/live.py launch
& $live tools/live.py status
```

Require `offline` before launch, then the title screen. Inspect the current startup log for all three modules enabled, `Native combat filters ready` and no dependency, party size or configuration error. Only then run `& $live tools/live.py load testings` and confirm `status` returns `testings` with menus closed.

**Stop rule for every live step.** On a timeout, inspect the driver JSON and `status` before retrying. An action may already have executed. On uncertain identity, isolation loss, unreadable state, unexpected transfer, crash or suspected data loss, stop mutations and preserve evidence. Returning to title, including through `quit`, saves the world. Follow [recovery guidance](../README.md#saves-and-uninstallation) before any further save. Resume only from a verified state.

## 4. Exercise the features in one populated session

**L3 — Baseline.** Compare first-load state with the pre-launch backup. Expect nine party and ten loadout slots with both modules enabled and the default party size. Record every party, storage and base worker InstanceId by slot, plus all six inventories, capacities, item IDs, quantities and durability. List intentional changes before making them. Capture a fresh on-disk reference with menus closed.

```pwsh
& $live tools/live.py wait-save "$run-start"
```

Check tower locks first. If progression prevents filling the party, switch to Free on the test profile and restart after recording the lock checks. Use guarded GameThread probes for state and Slate events for interaction. Follow [controller and keyboard palette](LIVE_TESTS.md#controller-and-keyboard-palette) with the verified Testings GUID and a fresh helper DLL outside Mods. The dedicated `tools/slate_input.py` replay requires a different fixture. Record which path actually ran. Direct Lua calls cannot validate bindings. Synthetic input leaves physical devices and Steam Input unverified.

| ID | Exercise | Required observation |
| --- | --- | --- |
| L4 | At the Palbox, check picker search, sorting, pages, Stats/Passives, assignment and cancel. Open and close Party details for each role. | Tower unlock order is Ground, Glider, Water, Air. Only compatible Pals move. Focus and preview return to the same slot. Combat order stays intact. A relocked occupant can leave. |
| L5 | Swap with storage, combat and an empty then occupied base worker slot. Reverse each swap. Try an invalid drop and close during pending recall. | Both endpoints match after every move. No orphan worker, duplicate ID or delayed move. Gliding still works. See [base workers](LIVE_TESTS.md#base-worker-transfers-december-19-2026). |
| L6 | Call, switch and recall Ground, Water while swimming and Air. Glide, dismount, inspect HUD, saddle restrictions and feeding. Try Alt tap, double tap, Alt+1–3, L3 in both sprint modes and menu suppression. | Correct Pal, rider, prompt and vitals. One action per gesture. Combat cycling skips utility slots. No summon in menus. |
| L7 | Test mounted attacks, wheel orders, [work blocking](../tools/check_utility_work.lua) and the [passive donor control](LIVE_TESTS.md#passive-transfer-control). Use a combat Pal as a positive control. | Utility attacks, hostile orders, job reservations and shared bonuses are blocked by default. Recall restores the order. The combat control retains its job or bonus. |
| L8 | Move all four tools via right-click, drag and controller Y. Repeat [QuickEquip swaps](LIVE_TESTS.md#quickequip-from-the-bag-december-20-2026) without moving focus. Cancel a drag and try moving the held tool. Select from a weapon, empty hands and a grenade stack. | Each accepted move happens once in the intended slot. Rejected moves change nothing. Selection in place preserves all ten slots and restores the previous hand and grenade count. |
| L9 | Face wood, ore and fish. Check Multicutter priority, harvest, cast and try switching while fishing. Use Alt+wheel, Y pages, Alt hold and LT+Y. Cancel then fire the grapple. | Prompt follows target and input device. Fishing locks selection. Empty slots are skipped. Browsing never cycles Pals. Grapple restores the prior item after cancellation or pull. Account for loot and wear. |
| L10 | Aim at wild and Alpha Pals, switch targets and turn away. Vary stock. Select the suggestion then cycle twice. | Correct bar, cheapest qualifying sphere or strongest fallback, rounded native rate or marked estimate, green check on selection. Manual cycling stays free. The suggestion clears when stock or target disappears. See [capture rates](LIVE_TESTS.md#smart-spheres-capture-rates-december-20-2026). |

**L11 — Persistence.** Fill five combat and four utility slots and all four tool slots. Record the expected positions. Close menus and wait for all nine distinct party records on disk. Keep the inventory idle through this sequence.

```pwsh
& $live tools/live.py wait-save "$run-filled"
& $live tools/live.py run party-reload --label "$run-party"
& $live tools/live.py wait-save "$run-return"
& $live tools/live.py diff "$run-filled" "$run-return"
& $live tools/live.py replay "$run-party"
```

`party-reload` includes the party-menu autosave, exit, reload and next save. Require nine unchanged IDs in order and a successful offline replay. Inspect the actual inventory diff even when the command succeeds. Independently compare saved and live party, Palbox and base occupants, tool identities and journals to expected positions. Account for every difference since L3. Keep this verified populated save and its matching journals as a private checkpoint after a clean `quit`.

## 5. Group restarts by configuration

Close the game with `& $live tools/live.py quit` between package or startup setting changes. Check the title log before each load. Restore the populated checkpoint with its journals before independent destructive cases. After each capacity change, close the relevant menus, save, reload, compare occupants and inventories, then verify the exit save. Never shrink an unknown or occupied slot.

| ID | Configuration and actions | Pass condition |
| --- | --- | --- |
| L12 | Enable DarnMenu. Check English and French prompts. Apply sphere toggle, threshold, custom key, context prompts and work blocking. Set Free progression, a direct tool key and bonus inclusion for restart. Try a duplicate binding. | Live options respond on Apply. Conflicts preserve the last valid settings. After restart all roles unlock, the tool key works and the same donor grants exactly one bonus. Remove DarnMenu on the next shutdown and verify the saved profile still wins. |
| L13 | Disable Utility Pals alone, then Utility Tools alone in independent runs. Withdraw one at a time. Try a full destination before making room. | A refused withdrawal preserves identities and capacity. Occupied slots stay accessible. After final withdrawal and menu closure, verify **5/10** then **9/6** respectively. The other module and Smart Spheres still work. |
| L14 | Follow [uninstallation](../README.md#saves-and-uninstallation) on Testings. Empty both sets, disable both and restart. | Verify **5/6**, all Pals accounted for, tools returned, no pending recovery or resize lock. Only then test the copy without Smart Utilities using the shared generic driver. Check autosave and exit, reinstall and re-enable. Expect **9/10** with eight empty extra slots and preserved preferences. |

### Conditional coverage

Record the trigger and outcome for each case. If the candidate changes a path, require its relevant case. Missing prerequisites then count as blocked.

- **C1** — For dependency or installer changes, use [title warning checks](LIVE_TESTS.md#slib-title-warning-december-20-2026) on disposable packages before L2. Missing, old or incomplete SLib must disable gameplay. Stay at title until healthy packages are restored.
- **C2** — For migration changes, use a backed-up previous profile and matching journals on Testings. Follow [updating](../README.md#updating). Verify custom and disabled shortcuts survive, obsolete defaults migrate once and occupants survive a second restart.
- **C3** — For cross-world changes, run `run world-isolation --other <alias> --label <unique-label>` and replay **only** with a second separately authorized, backed-up copy with different inventory. Otherwise keep the single-world configuration.
- **C4** — For performance changes, repeat the same route, menu opens and reloads on the previous build and candidate under identical conditions. Compare frame times, memory and log errors. Investigate reproducible regressions.

## 6. Restore and decide

**L15 — Cleanup, including interrupted runs.** Once safe to exit, quit through the driver. With the game closed, disable UEBridge and test observers, restore the original Testings files, journals, settings, mods and junctions. Verify file lists, hashes and link targets against L1, accounting for intentionally disabled test helpers. Report any mismatch immediately. Retain private evidence outside SaveGames.

- **NO-GO** for a confirmed failure, unexplained integrity difference or failed restoration. Preserve the first failure and exact reproduction even if a retry passes.
- **INCOMPLETE** if a required check is blocked, skipped, inconclusive or lacks evidence and no failure is confirmed. Name the smallest missing check and its prerequisite.
- **GO** only when O1–O3, L1–L15 and triggered cases pass with evidence. List optional exclusions separately. Never infer physical input, multiplayer or third-party compatibility from these checks.

Return the verdict, offline and live summaries, remaining risks and local report path to the user. Confirm `git check-ignore -v -- $report` and inspect `git status --short`. Keep the report private and untracked.

## Report template

```markdown
# Smart Utilities pre-release — <version> / <SHA> / <date>

**Verdict** — INCOMPLETE
**Scope** — <candidate, changes, dependencies, ZIP hashes, environment and profile>

## Offline
<pytest totals, skips, duration, native comparison, package verification>

## In game
<world alias, sessions, input methods, enabled modules and observed behavior>

| Check | Expected | Observed | Result | Evidence |
| --- | --- | --- | --- | --- |
| <ID and subcase> | <criterion> | <actual measurement> | NOT RUN | <command, log, archive label or private capture> |

## Integrity and restoration
<capacities, ID comparisons, inventory deltas, reload, backup and restoration checks>

## Findings and limits
<severity, steps, expected vs actual, first failure, retries, blockers and next check>
```

Use one row per check and split mixed outcomes by subcase. Use `PASS`, `FAIL`, `BLOCKED`, `NOT RUN` or `N/A` with a reason. Reserve `N/A` for untriggered or out-of-scope checks. Reference private artifacts by label and omit personal paths, raw IDs and save data.

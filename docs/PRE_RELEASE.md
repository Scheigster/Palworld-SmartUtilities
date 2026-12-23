# Smart Utilities pre-release

Run the [runner](../tools/prerelease/) from the candidate checkout in PowerShell 7. A run covers one Windows solo revision and one pair of ZIPs. Keep publication, tagging and both approved drafts in the [release process](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/RELEASES.md).

**Validation scope.** The offline jobs, simulated sessions, rollback and Lua loading have automated coverage. Qualify the live actions on Testings before relying on them. A completed probe records `REVIEW`. Only the observations below can close a case. Never infer physical controller, Steam Input, multiplayer or third-party coverage.

## Select and resume

Set `SLIB_ROOT` and `PALWORLD_MODS_ROOT` to the SLib and master source checkouts. Compare against the [CI revisions](../.github/workflows/ci.yml). Record the candidate SHA, dirty files, dependencies vs CI pins, build, UE4SS, Lua, enabled mods, profile and changes since the last release. Add cases for changed behavior outside the table. Mark each conditional case required or N/A with a reason.

```pwsh
$run = "$(Get-Date -Format yyyyMMdd-HHmmss)-$(git rev-parse --short HEAD)"
$out = ".tmp/pre-release/$run"
$workspace = $env:PALWORLD_MODS_ROOT
$live = Join-Path $workspace '.venv-live/Scripts/python.exe'
python tools/prerelease --run $run --only populated,restarts,perf,restore --plan
```

Preserve `.tmp/pre-release/` during cleanup. If upgrading an older checkout, move the entire ignored `docs-local/pre-release/` directory there before resuming, including baselines and backups. Never merge existing run folders. Reuse the run name for every invocation. Use `--project <checkout>` if another checkout owns the private report and local configuration. The runner code, tools and source revisions come from the invoking checkout. Verify runtime files match the original candidate before resuming.

- `--plan` expands phases or comma-separated IDs in protocol order without contacting the game. Select a single ID for `--action`.
- `--only populated` launches, loads, collects default observations and runs persistence. `--only restarts` samples the current configuration for all restart IDs. Neither command changes profiles or performs the operator exercises. Use individual IDs at configuration and interaction boundaries.
- The runner appends to `$out/report.md` and creates a fresh `attempt-*/` with scope, per-case JSON, timings and logs. Keep archives and IDs private. Record expected vs observed, measured deltas, subcase verdict, artifact path and first failure even after a successful retry. Untested checks remain NOT RUN.

## Offline gate

Install pytest, lupa and optionally pytest-xdist in Windows Python. Set `DARN_MENU_SCRIPTS` to an offline DarnMenu Scripts copy. Set `$version` and `$gameExe` to the candidate version and installed shipping executable.

```pwsh
python tools/prerelease --run $run --only offline --version $version --exe $gameExe
```

Supply `--packages <directory>` to verify existing ZIPs with SHA256SUMS.txt. Otherwise O3 builds both archives. Keep the O3 attempt's `staging` directory as `$stage`. Stop before live work until all required checks pass.

| ID | Evidence |
| --- | --- |
| O1 | All tests, including deployment, clean extraction and Lua loading. Review JUnit skips. xdist uses `-n auto` when installed. |
| O2 | Both MSVC tests pass against the executable. Rebuilt Combat.dll matches the tracked file. The build rechecks the clean MinHook commit on every cache hit. |
| O3 | Both ZIP hashes, exact entry lists, markers, licenses and extracted file contents match. |

## Protect Testings and start

Read the [shared driver procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/LIVE_TESTS.md). Use only the isolated desktop, visible read-only viewer and GameThread probes. Never send Windows input. Verify the local override, solo metadata and Testings GUID independently. Never open, register or change Palpagos Islands or its records. Confirm all saved-item owners including GUID-bound Sphere Pouch and PalSchema before loading.

**Stop on doubt.** Lost isolation, uncertain identity, a failed read, a crash or an unexplained transfer ends mutations. A timeout may follow a completed action. Inspect the JSON and `& $live tools/live.py status` before retrying. Returning to title, reloading and quitting save the world. Follow [recovery](LIVE_TESTS.md#safe-removal) before any further save.

1. With the game closed, set `$guid` to the verified folder name. L1 copies Testings, package folders, journals, profiles and shared files outside SaveGames. Inspect the manifest, links and enabled markers. Keep original linked trees intact. Preserve other custom dependencies separately.
2. Enable the pinned bridge and confirm `doctor` reports offline. For dependency or installer changes, stash original SU and SLib outside Mods. Run C1 with `$reference` set to the last published revision. The missing and outdated cases cover both download destinations. Changes to either dialog module or omitting the reference select all six starts. Check Close, Back, incomplete SLib, hook removal and the native quit confirmation [at title](LIVE_TESTS.md#slib-title-warning). Download buttons may open their URLs. On failure inspect disposable folders before reinstalling.
3. Install staged SLib then SmartUtilities as independent directories. Restore matching journals and start with a fresh profile without DarnMenu. Set `--ready` only after verifying the package, profile, dependencies and safety of the next save. L2 checks startup and loads Testings. L3 compares party and inventories with L1 and captures a fresh save. Check 9/10, all six inventories, box and workers, durability, locks and allowed deltas. If needed, check locks before switching to Free and restarting.

```pwsh
$base = @('tools/prerelease','--run',$run,'--execute','--guid',$guid)
& $live @base --only backup
# Enable UEBridge, check doctor and prepare disposable folders before C1.
& $live tools/live.py doctor
& $live @base --only c1 --reference $reference --staging $stage
# Install and check the healthy packages before L2.
& $live @base --only L2,L3 --staging $stage --ready
```

## Populated session

Use `& $live @base --only L6 --action double` as the command pattern. Omit the action to inspect. Use separate observations around each manual operation. Record every intended transfer before moving anything. The Slate DLL is built into the private attempt from a world-specific cache.

| ID | Runner actions and remaining checks |
| --- | --- |
| L4 | `palbox` moves to the nearest loaded terminal at forward offset 180 and presses F. Check picker search, sorting, pages, Stats/Passives, assignment and cancel. Check Ground, Glider, Water, Air tower order and relocked withdrawal. In Party move down seven and left four, then use `details` on each role. Verify the same hovered Pal and focus after return. |
| L5 | Inspect before and after each [swap](LIVE_TESTS.md#base-worker-transfers). Reverse storage, combat and empty/occupied worker moves. Verify both endpoints, controller handoff, no orphan, invalid drop, pending recall cancellation and gliding. |
| L6 | `alt`, `ground`, `water`, `air`, `unused`, L3 `tap`, `long`, `double`. Review frame_ms and one action per gesture in both sprint modes. Check double Alt, swimming, switching, recall, glide, dismount, HUD, feeding, saddle refusal, menu suppression and combat cycling. |
| L7 | Inspect order, attack, defense and donor effects. Run `work` while a utility Pal is deployed. Compare with a combat Pal, including [passive control](LIVE_TESTS.md#passive-transfer-control), attack, hostile order, reservation and recall. |
| L8 | With two distinct steel picks in bag index 1 and equipment slot 7, open inventory and run `quick --viewport 2560 1440` using the actual 16:9 dimensions. Check two right-clicks and two Y swaps with stable focus. Exercise all four tools, drag, cancel, held refusal and selection from weapon, empty hands and grenades. Compare all ten slots and counts. |
| L9 | `wheel`, `pages`, `context`, `cancel`, `grapple`. With the rod aimed at water use `cast` for lock checks, then cancel fishing and verify selection unlocks. Check [palette](LIVE_TESTS.md#controller-and-keyboard-palette), empty slots, Pal selection, wood, ore, Multicutter priority, cast and fishing lock, device prompts, grapple pull and prior hand. Account for loot and wear. |
| L10 | Near eligible Pals run `wild` and `alpha` separately. Each aims and cycles. Use `cycle` for an already aimed target, `turn` to clear. Compare the [actual bar](LIVE_TESTS.md#smart-spheres-capture-rates), green check, rounded native or approximate rate and two free manual steps. The reduced-stock calculation is a prediction. Also vary real stock and verify fallback and disappearance. |

### Resume at L10

Use the existing L1 manifest and run name. Check Testings with menus closed and enough distinct sphere tiers. Do not retry an aim on an absent target. Position the fixture first. Review each result before continuing.

```pwsh
& $live @base --only L10
& $live @base --only L10 --action wild
& $live @base --only L10 --action alpha
& $live @base --only L10 --action turn
# After checking the HUD, restoring stock and filling all nine Pals and four tools
& $live @base --only L10,L11 --ready
& $live @base --only L11 --action quit --ready
& $live @base --only L11 --action checkpoint
```

L11 keeps the inventory idle. It captures the filled save, runs party-menu autosave, exit, reload and sealed replay, then reuses the fresh return save. Compare nine distinct IDs in order, box and workers by slot, inventory deltas at all stages, journals and the final exit. Independently audit saved box and base records against live positions. Account for every change since L3 before keeping the populated checkpoint.

## Restart boundaries

Use the following commands separately. Replace `L13a` with the active ID. Close Palworld first. Reset only before independent destructive cases. Move additional test-only mods out first so markers match. Reset swaps in the verified world and matching standalone mod trees together, retaining displaced copies outside SaveGames and Mods. Stop on any mismatch.

```pwsh
& $live @base --only L13a --action reset
# Prepare this startup profile with the game closed.
& $live @base --only L13a --action start --ready
# Exercise withdrawals and close the affected menus.
& $live @base --only L13a --action reload --ready
& $live @base --only L13a --action quit --ready
```

- **L12** Enable DarnMenu. Check EN/FR, Apply for sphere toggle, threshold, key, prompts and work blocking. Reject conflicts without losing settings. Set Free, a direct tool key and bonus inclusion. Restart with DarnMenu removed to prove persistence, all roles, binding and exactly one donor effect together.
- **C2** For migrations use a backed-up legacy profile and matching journals. Verify custom and disabled keys survive, old defaults migrate once and occupants survive the second startup. Keep that profile between starts.
- **L13a/b** Reset separately. Disable Pals alone then Tools alone. Verify refusal with full destination, occupied access and withdrawal one at a time. Verify 5/10 then 9/6 after closure, reload and exit, with spheres and the other module functional. Never shrink an unknown or occupied slot.
- **L14** Follow [uninstallation](LIVE_TESTS.md#safe-removal). Empty both sets, disable both and restart. Require 5/6, returned tools, all Pals accounted for and no recovery or resize lock. Only then remove SU and use the shared generic driver for autosave and exit. Reinstall and enable both. Verify 9/10, eight empty extras and preserved preferences.
- **C3** Cross-world changes require a second separately authorized and backed-up copy with distinguishable inventory. Use the shared `run world-isolation --other <alias> --label <unique>` and replay. The single-world runner blocks this case.

## C4 performance

For performance changes install the [shared perf tools](https://github.com/Scheigster/Palworld-Mods/tree/main/tools/perf). Use identical hardware, drivers, settings, dependencies, checkpoint and camera. Include those identifiers in `$route`. PresentMon may prompt for elevation. Never foreground the game. The runner uses capture.py sampling and analyze.py frame statistics over the isolated QPC window, including inventory opening, return to title and reload. Keep these results separate from foreground captures.

```pwsh
$perf = @('--only','perf','--reference',$reference,'--route',$route,'--seconds','60','--ready')
# Run once on the verified reference if no matching baseline exists.
& $live @base @perf --action baseline
# Restore the fixture and load the candidate before comparison.
& $live @base @perf
```

The cache key includes the game build, resolved reference SHA, route, duration and collector hashes. Change the route ID if conditions change. Compare median, p95, p99, peak RSS and log errors. Investigate reproducible regressions and keep raw evidence.

## Restore and decide

**L15** applies after interruptions too. Once safe, quit cleanly. Disable UEBridge and observers, restore original mods, settings, journals, links and markers with Palworld closed. Run `& $live @base --only restore --action restore-world` to exchange Testings for L1 and check hashes. Use `& $live @base --only restore` for verification alone. Retain recovery paths until the audit passes. Check `git check-ignore -v -- "$out/report.md"` and `git status --short`.

- **NO-GO** for a confirmed failure, unexplained integrity difference or failed restoration.
- **INCOMPLETE** for missing evidence, REVIEW, blocked or skipped requirements. Identify the smallest missing check.
- **GO** only after O1–O3, L1–L15 and triggered cases pass with evidence for these packages. Report offline and live outcomes separately, exclusions, risks and private report path.

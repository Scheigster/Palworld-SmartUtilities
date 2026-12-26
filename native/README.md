# Native filter compatibility

Run from the repository root with MSVC x64 and PowerShell 7. The audit maps the file without executing it, prints resolved RVAs in hex and exits unsuccessfully if any group is unavailable. It does not need SLib, MinHook or a running game.

```powershell
$exe = Join-Path $PalworldDir 'Pal\Binaries\Win64\Palworld-Win64-Shipping.exe'
pwsh -NoProfile -File native/Build.ps1 -GameExecutable $exe -AuditOnly
```

Omit `-AuditOnly` to also run the native tests, simulate live conflicts in a private copy and rebuild the tracked DLL with MinHook 1.3.4. The normal build without `-GameExecutable` runs the policy and host tests without a game file.

## How a patch is evaluated

The DLL and the audit use the same resolver. Each non-leaf candidate must start at a Windows x64 unwind entry and match its length. The two leaf accessors use aligned, exact bodies. The resolver hashes the whole body after clearing reviewed address operands. Short prologues only prefilter candidates. It checks selected call destinations, Unreal name registrations and the work decision table separately. Exactly one candidate must satisfy the combined checks. In game, the selected code must also match the disk image byte for byte before installation.

| Group | Required evidence beyond the shared controller and holder checks |
| --- | --- |
| Palette | Both directions call the corresponding `_ToServer` and `_Internal` events. The input wrapper reads PlayerInput at +0x408 and calls the resolved key query. |
| Party Pal Presets | Creation, overwrite and solo server application must call the same slot-copy function. Check the holder and local save lookups and the server's instance ID accessor. |
| Mount attacks | The skill function calls the matching pawn accessor. |
| Direct orders | The order handler matches, including its owner access at +0x90. |
| Passive bonuses | The grant path reads the owner and calls the resolved trainer lookup. |
| Work | Field, base and follow events agree with the tick dispatch, decision byte at +0x48 and switch cases. Reservation, assignment and worker accessors must also resolve. |

The controller check covers role +0x150, player flag +0x320 and local-controller virtual slot +0x768. The component lookup checks the +0x90 owner access and the PalOtomoHolderComponentBase class literal. The preset and four combat groups also require the container at +0x240, count at +0x88, actor lookup and GetMaxOtomoNum. These checks are evidence of the compiled layout. They cannot prove object lifetime, calling conventions or unchanged gameplay semantics.

The [preset hooks](bridge.cpp) restrict only the temporary pointer arrays returned to the three reviewed callers. Keep the return addresses in sync with the call edges in [the resolver](resolve.hpp). Never shorten the live container. The solo server call must run synchronously inside the UI request. Verify the saved element stride, original slot index and handle ID offsets against reflection on each update. The original slot index distinguishes utility entries in old presets even when empty combat slots were omitted. The server receives a filtered view only after the ordered instance IDs match the UI request.

The chest shortcut wraps only the synchronous call to `TryFixAssignNearestWorkSelectedOtomo` for the targeted chest. The work decision, reservation and fixed assignment must agree for the active utility Pal throughout that call. Keep the exception on the calling thread and clear it even on a Lua error. Other workers and subsequent work decisions retain the configured protection.

## Reference and limits

Steam 27405241 resolves 27 targets and six groups offline. Compared to the addresses in the old bridge, the pawn accessor moved from 0x56f1950 to 0x56f1970 and the key query from 0x5960340 to 0x5960360. The other 18 addresses match. The original 27199634 executable was unavailable for a comparison of normalized bodies.

The optional generator uses Capstone and pefile to reproduce `signatures.hpp` from the exact reviewed reference. Run `python native/signatures.py $exe` with that file only. Its extraction RVAs and file hash are absent from the DLL. On a future failure, inspect the affected function, its callers, register usage and layouts before updating the reference. Never relax uniqueness or generate replacement signatures from an unverified patch.

After restarting, check the UE4SS log and test on a reserved solo copy following [the live scenarios](../docs/LIVE_TESTS.md). Verify holding Y and pressing both directions, including simultaneous input, leaves the selected Pal unchanged. Verify ordinary cycling after release, mount attacks and their HUD, peaceful orders, passive effects and work toggles. The offline checks do not exercise UE4SS name lookup or gameplay.

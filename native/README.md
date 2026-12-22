# Native filter compatibility

Run from the repository root with MSVC x64 and PowerShell 7. The audit maps the file without executing it, prints resolved RVAs in hex and exits unsuccessfully if any group is unavailable. It does not need SLib, MinHook or a running game.

```powershell
$exe = Join-Path $PalworldDir 'Pal\Binaries\Win64\Palworld-Win64-Shipping.exe'
pwsh -NoProfile -File native/Build.ps1 -GameExecutable $exe -AuditOnly
```

Omit `-AuditOnly` to also run the native tests, simulate live conflicts in a private copy and rebuild the tracked DLL with MinHook 1.3.4. The normal build without `-GameExecutable` runs the policy and host tests without a game file.

## Local multiplayer experiment

Audit each executable separately. The Windows dedicated executable is
`Pal/Binaries/Win64/PalServer-Win64-Shipping-Cmd.exe` under the server root.
The resolver found 20 targets and all five groups on dedicated build
27406539 and client build 27405241. The two builds of Combat.dll matched.
The server installs only the combat groups. Successful resolution does not
prove that a gameplay event passed through the hook.

In authority mode the game thread publishes a replacement owner list every
300 ms. The controller, holder and party container must all match the same
entry and the list expires after 1.2 seconds. Duplicate addresses clear the
list. The hook compares those numbers with independently resolved native
objects. Palette input remains local. Solo does not publish an owner list.

Build the separate control channel with
`pwsh -NoProfile -File native/Build-Peer.ps1`. It uses Windows Winsock and
CNG, with no executable offsets or MinHook dependency. It binds exclusively
to IPv4 loopback on TCP 8211. Each direction authenticates up to 2048 bytes
per frame with HMAC-SHA-256 over both connection nonces in sender order,
a per-direction counter and the payload. Only verified frames reach the
JSON parser. The channel closes after six seconds without verified input.
Run `python -m pytest tests/test_peer.py` with the lab stopped and TCP 8211
free. See [the multiplayer matrix](../docs/MULTIPLAYER.md) for private
profile setup, live results and remaining checks.

## How a patch is evaluated

The DLL and the audit use the same resolver. Each non-leaf candidate must start at a Windows x64 unwind entry and match its length. The two leaf accessors use aligned, exact bodies. The resolver hashes the whole body after clearing reviewed address operands. Short prologues only prefilter candidates. It checks selected call destinations, Unreal name registrations and the work decision table separately. Exactly one candidate must satisfy the combined checks. In game, the selected code must also match the disk image byte for byte before installation.

| Group | Required evidence beyond the shared controller and holder checks |
| --- | --- |
| Palette | Both directions call the corresponding `_ToServer` and `_Internal` events. The input wrapper reads PlayerInput at +0x408 and calls the resolved key query. |
| Mount attacks | The skill function calls the matching pawn accessor. |
| Direct orders | The order handler matches, including its owner access at +0x90. |
| Passive bonuses | The grant path reads the owner and calls the resolved trainer lookup. |
| Work | Field, base and follow events agree with the tick dispatch, decision byte at +0x48 and switch cases. Reservation, assignment and worker accessors must also resolve. |

The controller check covers role +0x150, player flag +0x320 and local-controller virtual slot +0x768. The component lookup checks the +0x90 owner access and the PalOtomoHolderComponentBase class literal. The four combat groups also require the container at +0x240, count at +0x88, actor lookup and GetMaxOtomoNum. These checks are evidence of the compiled layout. They cannot prove object lifetime, calling conventions or unchanged gameplay semantics.

## Reference and limits

Steam 27405241 resolves 20 targets and five groups offline. Compared to the addresses in the old bridge, the pawn accessor moved from 0x56f1950 to 0x56f1970 and the key query from 0x5960340 to 0x5960360. The other 18 addresses match. The original 27199634 executable was unavailable for a comparison of normalized bodies.

The optional generator uses Capstone and pefile to reproduce `signatures.hpp` from the exact reviewed reference. Run `python native/signatures.py $exe` with that file only. Its extraction RVAs and file hash are absent from the DLL. On a future failure, inspect the affected function, its callers, register usage and layouts before updating the reference. Never relax uniqueness or generate replacement signatures from an unverified patch.

After restarting, check the UE4SS log and test on a reserved solo copy following [the live scenarios](../docs/LIVE_TESTS.md). Verify holding Y and pressing both directions, including simultaneous input, leaves the selected Pal unchanged. Verify ordinary cycling after release, mount attacks and their HUD, peaceful orders, passive effects and work toggles. The offline checks do not exercise UE4SS name lookup or gameplay.

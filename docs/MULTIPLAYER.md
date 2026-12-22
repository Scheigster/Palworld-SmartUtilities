# Multiplayer parity

Solo behavior is defined by [the scenarios](LIVE_TESTS.md). Use the shared
[isolated driver](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/LIVE_TESTS.md)
for Windows testing. A passing Lua test is not a network result.

| Feature | Authority and client responsibilities | Dedicated acceptance check |
| --- | --- | --- |
| Party and glider | Server owns five combat positions plus Ground, Water, Air and Glider. Client displays the replicated slots. | Preserve all nine IDs through travel and reconnect. Cycle only the five combat positions. |
| Palbox and Party | Server validates ownership, capacity, role, saddle, progress and current occupants. Client waits for both endpoints. | Assign, remove, reorder, swap with storage and a base worker. Refuse stale IDs, expedition Pals and a full box. |
| Travel | Server controls spawn, recall and riding. Client keeps selection and possession in sync. | Summon, ride, switch, dismount, glide, recall and interrupt during travel. |
| Combat and work | Authority applies attack, order, work and passive filters. Local HUD mirrors the result. | Check ordinary combat Pals, deployed utility Pals, rider skills and restoration of the previous order. |
| Progress and arena | Authority checks milestones and arena transitions. | Check tower order, free mode, entry with a mount, exit and rejected actions. |
| Utility Tools | Server owns six weapon and four tool positions. Client selects tools in place. | Equip and remove grapple, pickaxe, axe and rod. Check context selection, multicutter, rapid switches and previous weapon. |
| Grapple and fishing | Client routes aim and fire through native controls. | Cancel, fire, restore, toggle from rod aim and protect active fishing. |
| Smart Spheres | Local target, stock and rate drive native sphere selection. | Verify cycling, custom binding, capture display, threshold, stock exhaustion and stale targets. |
| HUD and controls | Bind local controller only. Respect menu, chat and interaction priority. | Exercise prompts, Party and Palbox focus, palette, controller gestures, keyboard and EN/FR settings. |
| Recovery | Scope journals by world and player. Reconcile replicated IDs before committing. | Disconnect during transfer, reconnect, reload, compare every ID and count. Test refusal, delay, duplicate and missing peer. |
| Disable and uninstall | Allow withdrawals. Only the authority may shrink verified empty slots. | Disable separately, empty both extensions, save, restart without mods and compare all containers. |

Repeat with a listen host and a guest before claiming co-op support. Test a
second player independently. Never infer server support from the local combat DLL.

## Windows lab setup

Protocol 5 is an opt-in Windows experiment. Only one real player has been
tested. Keep the dedicated game on UDP 127.0.0.1:8211. Peer.dll uses TCP on
the same loopback address and port for presence and preflight. There is no
shared pairing folder, external listener, port forwarding or cross-machine
transport. Keep both processes and the Windows account trusted. The control
channel authenticates frames but does not encrypt them. It cannot police a
modified client that sends its own game RPCs.

1. With both processes stopped, verify a separate save backup, the approved
   world and player, executable builds and both deployments. Use isolated
   copies and the shared lab driver. Deploy the network-aware SLib revision
   pinned in CI and Smart Utilities from source on both sides.
2. Replace any protocol 4 profile. Keep a private `multiplayer.json` beside
   each mod's `Scripts` folder. Generate a different key for every player
   with PowerShell 7. Copy the same 32 hexadecimal characters to the matching
   client and server entries. Keep keys, identities and saves out of Git.

```powershell
[Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(16))
```

3. Use the server world GUID in uppercase hex and the PlayerState UID as
   four signed decimal components. A server profile can list up to eight
   distinct players. For a single player it also accepts the client format
   with the role changed to `server`.

```json
{
  "role": "server",
  "world": "<world GUID>",
  "players": {
    "<A-B-C-D>": "<first player key>",
    "<E-F-G-H>": "<second player key>"
  },
  "progression": "milestones",
  "retire": false
}
```

Each client gets only its own entry.

```json
{
  "role": "client",
  "world": "<world GUID>",
  "player": "<A-B-C-D>",
  "key": "<first player key>",
  "progression": "milestones",
  "retire": false
}
```

For a future listen-host test, use the server format with `role` set to
`host` and add a top-level `player` matching the host's entry in `players`.
The host uses the local authority controller and never connects to itself.
Guests still need separate keys. Do not start a dedicated server alongside
a listen host. The single-player configuration needs no multiplayer profile.

Start the server and join through the isolated lab procedure. Check both
processes before each scenario. Keep eligibility, module and protection
settings aligned. The profile overrides progression (`milestones` or `free`).
Retirement disables both extensions. Restart both processes after changing
authority settings. A local change that breaks agreement suspends pairing.

The game thread polls the channel every 300 ms. The authority checks all
resolved controllers, including unlisted players. A duplicated player, pawn,
holder, controller, party, Palbox, bag or weapon container excludes the
affected owners. Tool support requires both inventory IDs. A change of
controller, holder, party, Palbox, inventory IDs or socket invalidates the
session. A closed channel discards even an unconsumed grant. Profiles must agree
on protocol, world, player, retirement, progression and gameplay flags.
Presence expires after four seconds. The server validates current occupants,
worker location, progression, riding and arena state before answering a move.
Worker approval requires the player's guild on the authority to match the
camp owner. Missing, zero or mismatched guild IDs block the transfer.
Approval reserves the terminal slot and both Pal IDs across clients
and reconnects through the approval and replication windows. A listen host
uses the same reservation before a local worker move. A second request,
including an immediate reversal, may be refused for up to eight seconds.
The client consumes a decision once, checks the endpoints again and observes
both sides of the native game swap. There is no lock between preflight and
the game applying the RPC. Never resend an ambiguous move. Recheck both
processes and the saved IDs before making a new decision. An unrecognized
Pal must be inspected. Tool recovery can reconcile an older saved loadout
against the exact withdrawn ID, container and vacant destination without
issuing another swap. A reconnect also finishes an interrupted edit when
both replicated endpoints show its exact result. Partial replication and an
unexpected item leave the journal intact. Automatic checks of an unresolved
edit or empty selected extension stop after eight seconds. A client stuck on
an empty extension can select the weapon the server actually holds. This
requires a recent report, the same loadout and item ID, and confirmation
that the extension is empty on both sides. It does not move items. Keep
both mods installed while extensions are occupied.

For removal, return all utility Pals and tools to ordinary slots while both
mods are active. Dismount, recall, select a normal weapon and finish fishing
or grappling. Stop both processes and back up the result. Set `retire` to
`true` in both profiles and reconnect. Verify five party and six loadout
slots server-side, save, stop and verify the saved IDs before removing either
mod. Restore the original deployments. If a check fails, keep both backups
and investigate with the same compatible versions.

## Evidence and remaining work

### Protocol 5 on Steam client 27405241 and Windows server 27406539

One authenticated player joined the private server. A temporary Lua harness
called the mod handlers. UEBridge read both processes. No keyboard or
controller events were injected.

- With no client mod, different progression modes or a staged client
  advertising protocol 6 to a protocol 5 server, both sides kept five party
  and six equipment positions. Matching profiles extended them to nine and
  ten. No saved item or Pal ID changed in any of the three refusal tests.
- Delaying the first decision check by 5.6 seconds expired the proposal.
  The handler reported failure and both processes still showed the mount
  in slot 0. A fresh request moved it to slot 5 and a separate return
  restored slot 0. Both operations reported success.
- The ground mount moved between combat slot 0, utility slot 5 and Palbox
  slot 0 and returned. Riding changed the server order from 0 to 2 and
  recall restored 0. No tower flags were set. Milestones excluded all three
  mounts while free mode allowed them. Native filters initialized on the
  server. One rejected skill call cannot establish which filter rejected it.
- Closing only the pairing socket immediately after the game swap and before
  its first observation interrupted confirmation. After automatic re-pairing
  both processes showed the same single mount in slot 5. The client warned
  about the unrecognized occupant. A separate verified return to slot 0
  succeeded. This did not interrupt the game's UDP connection.
- An autosave captured the intermediate Palbox state before the last moves.
  On retirement, both processes and the on-disk records showed the same
  three unique Pals across the party and Palbox and all 46 inventory records
  across six containers. Wait for a verified save before uninstalling.
- Two rod-to-empty-hand cycles finished at index 2 on both processes with
  no selected or held weapon. Rod aim turned on and off. Starting from a
  saved rod in slot 9 and a more recent withdrawal journal recovered the
  precise rod ID without moving it again. A new withdrawal then succeeded.
  A grapple shot produced active pull at 100 to 500 ms and about 3.3 m of travel.
- Cycling from Giga to Mega and back left 100 of each of eight sphere types.
  The first run found no eligible capture gauge or fishing target.
  An exploratory wild-actor probe crashed the isolated client. Its cause is
  unconfirmed. The disposable run was stopped and audited before restarting.
- The original server save matched all 66 file hashes after restoration.
  The isolated solo regression loaded and reloaded Testings with nine
  unchanged Pal IDs and zero changes in 106 inventory entries. The isolated
  deployment lacked the Pal journal and raised the expected recovery warning.
  The Party status hook initially registered only on reload. With bounded
  retry it registered during startup in both the dedicated client and the
  second solo run. The original 55 solo files matched after restoration.
- On a separate disposable copy, the server added one multicutter. Its
  unique ID moved between native index 2 and utility index 7. Both mining
  and chopping requests selected it. A real oak at 2.6 m then triggered
  the normal context handler. Both processes selected and held the same
  cutter and returned to the rifle at index 1. No harvesting input was sent.
- The client quit after requesting a withdrawal and before its first
  observation. The server stayed up. Rejoining exposed a pending journal
  despite both sides observing the cutter at index 2. With the fix, a fresh
  client reconciled that journal without another move. After a further
  equip and withdrawal, the saved party and Palbox still contained exactly
  the three original Pal IDs. All 46 original inventory records matched,
  plus the single expected cutter. The restored original matched 66 hashes.
- A visible level 1 Sheepball at 10.55 m produced an exact basic sphere
  recommendation of 100% at a 65% threshold while Giga was selected.
  Other nearby Pals with hidden gauges yielded no target. This checks the
  recommendation only. No throw or capture was observed.
- A separate run dropped the TCP connection with an approved party move
  still pending on the client. The old channel returned a refusal before
  any game RPC. All three Pal IDs stayed put. After pairing again, the
  ground mount moved from party index 0 to 5, to storage index 0, back to
  5 and finally to 0. Both processes agreed at every step. The save kept
  all 46 inventory records and the three original Pal IDs.
- After leaving with the pickaxe selected at index 7, a fresh copy of the
  original save reproduced an empty client selection at 7 while the server
  held the axe at 0. The startup handler observed 7, received the server
  selection and returned to 0. Both processes selected and held the same
  axe ID. The harness observed the handler without issuing a selection.
- A direct native selection of empty index 2 from the axe left the server
  selector on 0 with no held actor. This remains a known discrepancy outside
  the mod's stow handler. Equipping the rod then selected the same ID at 9
  on both processes. Stowing through the mod returned both to empty index
  2 with no held or selected item. All 46 saved inventory entries matched.
- Without a base, a worker proposal was refused on the dedicated server.
  The server exposed the camp ownership getter and the player's guild
  through `PlayerState.GuildBelongTo`. Its `GetId()` and `ID` values
  matched and were nonzero. The group manager lookup used in older
  integrations was unavailable. Guild comparison and worker moves were
  exercised with Lua fixtures only.

### Full party and passive controls on the dedicated server

The private lab has three separate snapshots of the same authorized
dedicated player and world. They contain synthetic Pals based on records
from the three-mount lab backup. Each new Pal has a new instance ID and
matching character, container and guild records. The test did not require a
solo save. Keep the snapshots, manifests and client journals private.

| Snapshot | Starting state | Purpose |
| --- | --- | --- |
| Initial | Five ordinary party slots and five Pals in storage, including two Galeclaw | Exercise expansion and the four assignments from storage |
| Full | Five combat Pals, Direhowl, Azurobe, Nitewing and Galeclaw in the party, one spare Galeclaw in storage | Restart with all four utility slots occupied and the matching client journals |
| Passive | Same as Full, with Stronghold Strategist on the spare Galeclaw | Compare the same donor in storage, combat and the glider slot |

With free progression, both processes agreed on all ten IDs after each
assignment and after exchanging the two Galeclaw twice. The native glider
handle followed the selected ID. After a full restart both processes
resolved all nine party actors and the Eagle glider object. All three
mounts were ridden and recalled separately. The order changed from 0 to 2
and back each time. Assigning the spare Galeclaw to Ground was refused.
The saved party and Palbox retained ten distinct Pals, each with one guild
reference. All 46 inventory records matched the original. Glider deployment
in flight remains unverified.

For the passive control, restart both processes from the same snapshot
between settings. Return the donor to storage between placements. Compare
buffed defense and effects granted by that instance on both processes.
Both returned the values below. Shot attack stayed at 100.

| Exclude utility bonuses | Storage | Combat index 4 | Glider index 8 |
| --- | --- | --- | --- |
| On | 100, zero effects | 110, one effect | 100, zero effects |
| Off | 100, zero effects | 110, one effect | 110, one effect |

The native combat swap in the harness required a Palbox page refresh.
Until then, the client showed the same ID in combat and storage while the
server had already completed the swap. Refreshing the page reconciled the
two views without another swap. With Galeclaw in both positions, the native
glider lookup returned the combat Pal. It returned the utility Pal again
after the combat donor went back to storage. One autosave retained the
intermediate combat assignment. Verify saved positions after the final
autosave before reusing a test result.

### Coverage boundaries and next runs

| Environment | Checks |
| --- | --- |
| Offline Windows | Two Lua clients with separate DLLs and keys used real loopback sockets. Two proposals for one worker produced one grant. Closing the winning socket revoked its pending grant while the other client could still request a move. Lua fixtures cover shared identities, host scope and guest loss, full groups, duplicate gliders, full storage, worker round trips, changed terminals, saddle and tower gates, arena lookup failure, stale decisions and delayed or refused replication. |
| One player with additional lab content | The enriched snapshots have no established base. Verify worker and full-box transfers, saddle loss, tower unlocks, arena travel, work and attack restrictions with controls, gliding in flight, mining, chopping, fishing battle and real capture. Record IDs before and after each transition. |
| One player with input and UI observation | Check actual keyboard and controller gestures, HUD focus, menus, EN/FR settings, live toggles and restoration after travel. Exercise an interrupted game connection during a pending move and mixed released binaries. Do not infer these from handler calls or protocol tests. |
| Two independently authenticated players | Use a separately authorized fixture with both saved players. Verify simultaneous assignments, no cross-player approval or equipment changes, distinct orders and passive effects, two workers at one terminal, and loss of one player during the other's move. Repeat as listen host and guest, then swap roles. The shared dedicated driver supports explicit group checks. Its default path still rejects a second controller. |
| Separate machines | Requires an approved transport beyond loopback. Do not expose or forward this lab listener. |

### Two-player acceptance sequence

1. Record each client's party, storage, loadout, bag, active Pal, order and
   selected weapon. Confirm both identities on the authority. Use distinct
   items and Pals of the same type so a species or name match cannot hide
   an ownership error. Keep identifiers in the private run record only.
2. Move different Pals into the same numbered utility slot on both clients
   simultaneously. Draw different tools and restore them. Compare each
   player's endpoints, orders and passive effects against their own baseline.
3. At one shared base, request the same worker on both clients, then
   different workers. Verify a single winner for the contested slot. Check
   the worker actors as well as the saved IDs. A player without access must
   receive no usable approval. Wait for reservations to expire before undo.
4. Disconnect one client before authorization, after approval and after a
   native move in separate runs. The other player must remain usable. On
   reconnect, discard old approvals, inspect all endpoints and count every
   unique ID once across the relevant containers. Never repeat an uncertain
   move. Include a no-mod client and a mismatched client as negative controls.
5. Recall, withdraw, save, restart, compare and test removal. Repeat as
   listen host and guest in an authorized co-op setup, then reverse roles.
   Record game builds, mod revisions, role, input device, expected result,
   observations and save comparison for each case. A missing observation
   leaves that case open.

### Earlier Windows evidence through protocol 4

The Windows lab used an authenticated Steam client and a separate dedicated
server on loopback. A temporary Lua harness called the mod's assignment and
shortcut handlers. UEBridge observed both processes and drove adapter checks.
These checks do not exercise physical input.

- Both processes observed nine party and ten equipment slots. Ground, water
  and flying mounts moved from the first three party slots to their utility
  positions. A Palbox round trip initially exposed a stale empty cell on the
  client. The repeat passed with a native page refresh and server preflight.
- A mount's replicated actor could appear before it accepted a ride request.
  After waiting for it to settle, ground → water → air and air → ground →
  water both passed with recall. The server observed peaceful order while
  riding and restored the previous order after recall in both runs.
- The grapple, pickaxe, axe and rod could be equipped, selected and stowed.
  The three mount IDs and four equipped tools survived a full restart.
  Moving the journalled pickaxe back to its bag slot before another restart
  exercised automatic recovery. Both processes observed it in its tool slot.
  Grapple aim and return to the original rifle passed. With empty hands,
  the server selector could still point to the rod after the client switched.
- Sphere cycling changed the selected type in both directions and preserved
  stock. Milestone and free mode gave different eligibility results.
- Retirement preserved the ten-slot loadout while the rod was still stored.
  Removing the rod reduced the loadout to six. After restarting without
  Smart Utilities or SLib installed, both processes observed five party and
  six equipment slots, including the original three mount IDs. All 46 item
  records across six inventories matched the baseline by type, ID and count.
- Protocol 4 repeated all four assignments with server preflight, followed
  by a client-only reconnect. The server renewed the session and both sides
  observed the recovered pickaxe. A subsequent restart in retirement mode
  loaded an earlier save with that pickaxe in the bag. The client now
  reconciles that exact ID without moving it again. The ground mount went
  back to storage. The other three tools were withdrawn and the saved
  loadout returned to six slots with the same 46 item records.
- With Utility Pals disabled in the saved settings and Tools enabled, both
  peers observed five party and ten equipment slots. On reconnect the test
  harness simulated an unavailable bag and then a missing pickaxe for one
  read each. The same pickaxe returned to its equipment slot and persisted
  on disk. A 1.6-second delay before checking its final withdrawal let the
  server shrink first. The client confirmed the exact bag item at capacity
  six and cleared the journal. All 46 saved inventory entries matched.

For a solo regression check, the first two minimal deployments stalled on
the loading screen with and without Smart Utilities. The isolated run with
the extended Palbox, PalSchema packs and DarnMenu loaded the authorized
solo copy and reloaded through the title screen. All nine Pal IDs and ten
loadout positions matched. The driver reported zero inventory changes across
106 occupied slots. With no Pal journal in the isolated deployment, the
existing utility Pals triggered the expected recovery warning.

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

The game thread polls the channel every 300 ms. A change of controller,
holder, party, Palbox or socket invalidates the session. Profiles must agree
on protocol, world, player, retirement, progression and gameplay flags.
Presence expires after four seconds. The server validates current occupants,
worker location, progression, riding and arena state before answering a move.
The client consumes a decision once, checks the endpoints again and observes
both sides of the native game swap. There is no lock between preflight and
the game applying the RPC. Never resend an ambiguous move. Recheck both
processes and the saved IDs before making a new decision. An unrecognized
Pal must be inspected. Tool recovery can reconcile an older saved loadout
against the exact withdrawn ID, container and vacant destination without
issuing another swap. Keep both mods installed while extensions are occupied.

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
  No eligible capture gauge, nearby resource or fishing target was observed.
  An exploratory wild-actor probe crashed the isolated client. Its cause is
  unconfirmed. The disposable run was stopped and audited before restarting.
- The original server save matched all 66 file hashes after restoration.
  The isolated solo regression loaded and reloaded Testings with nine
  unchanged Pal IDs and zero changes in 106 inventory entries. The isolated
  deployment lacked the Pal journal and raised the expected recovery warning.
  The Party status hook initially registered only on reload. With bounded
  retry it registered during startup in both the dedicated client and the
  second solo run. The original 55 solo files matched after restoration.

### Coverage boundaries and next runs

| Environment | Checks |
| --- | --- |
| Offline Windows | Two simultaneous Lua clients with separate DLLs and keys, wrong key, routing, reconnect, invalidated channel, host scope and guest loss. Lua fixtures cover full groups, duplicate gliders, full storage, worker round trips, changed terminals, saddle and tower gates, arena lookup failure, stale decisions and delayed or refused replication. |
| One player with additional lab content | The authorized fixture has three mounts, no established base, no glider and no multicutter. Verify five combat Pals plus all four roles, worker and full-box transfers, saddle loss, tower unlocks, arena travel, work and passive effects with controls, resource selection, multicutter, fishing battle and real capture. Record IDs before and after each transition. |
| One player with input and UI observation | Check actual keyboard and controller gestures, HUD focus, menus, EN/FR settings, live toggles and restoration after travel. Exercise an interrupted game connection during a pending move and mixed released binaries. Do not infer these from handler calls or protocol tests. |
| Two independently authenticated players | Verify simultaneous assignments, no cross-player approval or equipment changes, distinct orders and passive effects, two workers at one terminal, and loss of one player during the other's move. Repeat as listen host and guest, then swap roles. Use a separately authorized fixture and driver that permit both identities. The current lab driver rejects a second controller. |
| Separate machines | Requires an approved transport beyond loopback. Do not expose or forward this lab listener. |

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

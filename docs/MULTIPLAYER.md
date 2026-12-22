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

This opt-in experiment supports one trusted Windows user running separate
game and server processes on loopback. It requires the network-aware SLib
revision pinned in CI on both sides. It does not provide transport for another
machine. Never expose the pairing directory on a network or use this setup on
a public server. File access is trusted. The session tokens prevent stale
acknowledgments and do not authenticate an untrusted process.

1. With both processes stopped, verify the server save backup and the existing
   mod deployments. Prepare separate test installations as described in the
   shared driver guide. Deploy SLib and Smart Utilities from source on both.
2. Create a private directory outside the mod and save folders. Put a private
   `multiplayer.json` beside each mod's `Scripts` folder. Use the same values
   on both sides except for `role`, which is `server` or `client`. Replace
   both placeholders with the server's selected world and native player UID
   (four signed decimal components from PlayerState).
3. Start the server on loopback and join through the game menu. Check the
   server log and the replicated layout before moving anything.

```json
{
  "role": "server",
  "world": "<32 uppercase hexadecimal characters>",
  "player": "<A-B-C-D>",
  "directory": "D:/PrivateLab/Pair",
  "progression": "milestones",
  "retire": false
}
```

Each process resolves its own saved gameplay settings before pairing, even
without DarnMenu installed. Keep the module and eligibility settings aligned.
The pairing profile sets progression (defaulting to milestones) and retirement
disables both slot extensions regardless of the saved settings.

The client and server exchange presence every 750 ms. A four-second expiry,
a different protocol, progression mode, retirement flag, player or container
identity prevents pairing. A new controller requires a new acknowledgment.
The server checks proposed Pal moves, manual tool assignments and tool
recovery against its own occupants and rules. Both peers need protocol 4.
A positive response permits one native client swap. There is no transaction
lock between that check and the game processing the RPC. The client waits
for both endpoints and never compensates a timeout with a second swap.
On reconnect, recovery waits for the bag and the journalled item to replicate
before requesting a move. After a timeout, inspect both sides before acting
again. Keep the mod installed on both sides while extended slots are occupied,
including after a disconnect.

For removal, return all utility Pals and tools to ordinary slots while both
mods are active. Dismount, recall, select a normal weapon and finish fishing
or grappling. Stop both processes and back up the result. Set `retire` to
`true` in both profiles and reconnect. Verify five party and six loadout
slots server-side, save, stop and verify the saved IDs before removing either
mod. Restore the original deployments. If a check fails, keep both backups
and investigate with the same compatible versions.

## Evidence and remaining work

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
- Outstanding checks include five occupied combat slots plus a glider, worker
  swaps, arena transitions, grapple firing, fishing, capture prompts, physical
  controls, live menu edits, interrupted operations and co-op. The Party status
  Setup hook was unavailable at startup and registered later in solo. The
  native combat module targets the local game. Dedicated attack, work and
  passive filters still need server support.

For a solo regression check, the first two minimal deployments stalled on
the loading screen with and without Smart Utilities. The isolated run with
the extended Palbox, PalSchema packs and DarnMenu loaded the authorized
solo copy and reloaded through the title screen. All nine Pal IDs and ten
loadout positions matched. The driver reported zero inventory changes across
106 occupied slots. With no Pal journal in the isolated deployment, the
existing utility Pals triggered the expected recovery warning.

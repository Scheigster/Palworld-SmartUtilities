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

The client and server exchange presence every 750 ms. A four-second expiry,
a different protocol, progression mode, retirement flag, player or container
identity prevents pairing. A new controller requires a new acknowledgment.
The server checks proposed Pal moves against its own occupants and rules.
A positive response permits one native client swap. There is no transaction
lock between that check and the game processing the RPC. The client waits
for both endpoints and never compensates a timeout with a second swap.
After a timeout, inspect both sides before acting again. Keep the mod installed
on both sides while extended slots are occupied, including after a disconnect.

For removal, return all utility Pals and tools to ordinary slots while both
mods are active. Dismount, recall, select a normal weapon and finish fishing
or grappling. Stop both processes and back up the result. Set `retire` to
`true` in both profiles and reconnect. Verify five party and six loadout
slots server-side, save, stop and verify the saved IDs before removing either
mod. Restore the original deployments. If a check fails, keep both backups
and investigate with the same compatible versions.

## Evidence and remaining work

The Windows lab used a real authenticated client and a separate dedicated
server. UEBridge exercised the native endpoints and adapter functions.
The following results do not certify the full UI or input path.

- Both processes observed nine party and ten loadout slots. Three distinct
  mounts moved into the utility slots, were summoned, ridden, dismounted and
  recalled individually, and survived a complete restart with identical IDs.
  All three returned to their original party slots.
- A storage round trip exposed a stale empty cell on the client. A native
  page sync revealed the correct occupant. The subsequent server preflight
  and reconnect checks have Lua coverage.
- The pickaxe moved from the bag to the extended loadout, could be held and
  returned to the bag. After a restart it was in the bag. The six inventories
  contained the same 46 item records as the baseline. Protocol 3 restores
  only the exact journalled tool after both sides confirm the bag slot and
  empty loadout position. This recovery path has Lua coverage only.
- The paired server now owns peaceful orders and restores the previous order
  on recall or peer expiry. The client keeps withdrawals available while
  waiting for the server to retire empty slots. Both need a live repeat.
- Sphere cycling changed the selected type and preserved stock. Milestone
  and free mode gave different eligibility results.
- Still unverified in game: five occupied combat slots plus a glider, worker
  swaps, full mount switching, combat and passive filters on the server,
  arena transitions, the other tool roles, capture prompts, controller and
  keyboard gestures, settings, interrupted operations and complete removal.
  The native combat module targets the local game. Do not rely on it for
  dedicated-server enforcement. Solo live regression and co-op are pending.

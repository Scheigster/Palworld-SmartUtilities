# Smart Utilities

Read the master AGENTS.md first. Look in `PALWORLD_MODS_ROOT`, then `../..` under `MyMods` or a sibling `../Palworld-Mods`. If unavailable, use the [shared rules](https://github.com/Scheigster/Palworld-Mods/blob/main/AGENTS.md), including the [live test procedure](https://github.com/Scheigster/Palworld-Mods/blob/main/docs/LIVE_TESTS.md).

Target single-player Windows. Keep gameplay policy here and shared infrastructure in SLib. Check runtime and deployment version gates, CI pins, packaging and the workspace catalog when requirements change. Use [translation checks](docs/LOCALIZATION.md) for all shipped locales.

## Save safety

- Reacquire the player, pawn, containers and original menu after deferral. Install party hooks before world load. Never shrink at title or with unknown or occupied extras. Preserve withdrawals when disabled and keep physical slot order independent of unlock order.
- Check recall capacity and both endpoint InstanceIds before and after each swap, even on exceptions. Use the worker-specific request for base workers to avoid orphaned actors. Preserve transfer journals, unreadable files, backups and legacy recovery. Persist IDs and plain data only.
- Keep saved preferences across DarnMenu removal. Reserve non-debug toasts for slot removal and inventory locks. Preserve contextual prompts.

See [live scenarios and recovery](docs/LIVE_TESTS.md), [pre-release checks](docs/PRE_RELEASE.md) and [native compatibility](native/README.md).

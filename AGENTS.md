# Palworld-SmartUtilities

## Repository Language

Write all repository content in English, including source code, comments, documentation, README files, and configuration prose. This repository rule takes precedence over general language guidance for written artifacts. Internationalization resources and localized user-facing strings may retain their target languages.


UE4SS Lua 5.4 mod for Palworld 1.0.5 on Windows, for solo play and co-op hosts. See [README.md](README.md) for commands, key bindings, and uninstall instructions.

- `Scripts/main.lua` orchestrates events on the GameThread. Deferred callbacks must resolve the same player, pawn, and container. Never access the engine from `LoopAsync`.
- `slot_definitions.lua` defines physical offsets independently of unlock order. `pal_classifier.lua`, `slot_manager.lua`, `unlock_policy.lua`, and `view_model.lua` can be tested outside UE4SS.
- `ue4ss_adapter.lua` isolates UObjects and hooks. Apply the party size before loading. Never remove slots at the title screen. The Party Menu Guard hides them only on the two party screens.
- Use only native swaps confirmed by InstanceId. Never treat a failed read as an empty slot. Check capacity before recalling a Pal, then recheck both endpoints before each swap. Shrink only after all extra slots are empty.
- `palbox_picker.lua` handles Palbox search. Defer clicks until after ProcessEvent returns. `darn_menu.lua` imports settings once. Notifications use `SLib.hud_toast.show`. Outside debug mode, only the evacuation confirmation appears.
- `state_store.lua` never serializes UObjects. The mirror stays next to Scripts, outside the repository when using a junction. The MIT-licensed codec is in `json.lua`.
- Pal slots unlock with each distinct tower boss defeated or are all available in Free mode. All four tool slots are free.
- Follow the [shared vanilla UI integration procedure](../PalworldMods/docs/VANILLA_UI.md) when creating or changing an interface. Capture the in-game reference before coding and provide before and after screenshots.
- Run targeted checks from the repository root with `pytest -q tests`. UE4SS test doubles cannot replace in-game validation on a backup copy of a save.
- For live tests with UEBridge, follow the shared procedure in [`../PalworldMods/docs/LIVE_TESTS.md`](../PalworldMods/docs/LIVE_TESTS.md). The shared `palworld_live` engine, `.venv-live`, and `live.local.toml` are centralized in `PalworldMods`. SmartUtilities scenarios and probes are documented in [docs/LIVE_TESTS.md](docs/LIVE_TESTS.md).

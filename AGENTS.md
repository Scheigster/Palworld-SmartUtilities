# PalworldUtilitySlots

Mod UE4SS (Lua 5.4) pour **Palworld 1.0.5** — phase **PoC de faisabilité** pour des slots dédiés aux Pals utilitaires (montures terrestre/aquatique/volante, planeur, accessoires) sans occuper les 5 slots d'équipe combat (`0..4`).

## Déploiement & Hotkeys

- Nom déployé : `UtilitySlots`
- Hotkeys PoC (pavé numérique `0..4`, sans collision avec `BaseMonitor` `F8`/`X`, `PalDumper` `F9`, `ConsoleEnablerMod` `F10`, `FOVControl` `Num5`/`Num6` ni `Keybinds` `Ctrl+Num5..9`) :
  - `Num1` : Sonde lecture seule (état runtime + réflexion UClass/UFunction/UProperty -> `poc_report.log`)
  - `Num2` : Test 1 & 2 — Extension `Otomo` (`5 -> 7`) + transfert Palbox -> slots `5` (monture) & `6` (planeur/porteur)
  - `Num3` : Test 3a — Invocation directe slot `5` + tentative auto-mount + restauration index combat
  - `Num4` : Test 3b — Invocation directe slot `6` + restauration index combat
  - `Num0` : Test 4 — Safe-Shrink (évacuation slots `>= 5` vers Palbox + retour à 5 slots)

## Architecture

- `Scripts/UtilitySlots/poc_logic.lua` : logique pure Lua (classification des espèces, sélection de candidats Palbox, plan d'évacuation *safe-shrink*, clamping du cycle combat `0..4`, formatage du rapport).
- `Scripts/UtilitySlots/ue4ss_adapter.lua` : glue UE4SS isolée (`pcall` + `:IsValid()`), réflexion dynamique et appels conteneur/invocation/monte.
- `Scripts/UtilitySlots/hud_toast.lua` : notifications HUD `ReceiveDrawHUD`.
- `Scripts/main.lua` : enregistrement des hotkeys, dispatch `ExecuteInGameThread`, garde-fou de cycle combat et écriture de `poc_report.log`.

## Tests

```pwsh
pytest -v PalworldUtilitySlots
```

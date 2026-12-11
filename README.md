# PalworldUtilitySlots (PoC)

Preuve de concept (PoC) pour **Palworld 1.0.5** / **UE4SS v4.0.0** visant à valider techniquement l'ajout de **slots dédiés pour Pals utilitaires** (montures terrestre, aquatique, volante, planeur type Galeclaw et accessoires) en dehors des 5 slots de l'équipe de combat (`0..4`).

> **Important (sécurité de sauvegarde)** : avant de lancer les tests d'extension (`F7`), fais une copie de sauvegarde de ton dossier `Saved\SaveGames` (ou teste sur une partie dédiée). Exécute toujours `Ctrl+F5` (*Safe-Shrink*) avant de sauvegarder/quitter si tu souhaites retirer le mod.

## Déploiement

Depuis la racine du dépôt `PalworldMods` (PowerShell 7) :

```pwsh
# Mode dev recommandé (jonction NTFS sur Scripts/ pour hot-reload UE4SS)
pwsh -NoProfile -File .\scripts\Deploy-Mods.ps1 -Mod PalworldUtilitySlots -Link

# Ou copie classique
pwsh -NoProfile -File .\scripts\Deploy-Mods.ps1 -Mod PalworldUtilitySlots -PreserveConfig
```

## Protocole de test PoC en jeu

Assure-toi d'avoir au moins **1 monture** (idéalement volante) et **1 Pal planeur** (Galeclaw / Hangyu / Celaray / Killamari) ou **porteur** (Cattiva / Lunaris / Kingpaca / Wumpo) dans ta **Palbox**, ainsi que 2 emplacements libres dans la Palbox pour l'évacuation.

1. **`F6` — Sonde lecture seule (100 % sans risque)**
   - Inspecte les instances runtime (`OtomoHolder`, `PalIndividualCharacterContainer`, `PalStorage`, `PalGliderComponent`, `PalRiderComponent`, `PalNetworkCharacterContainerComponent`, `PalGameSetting`) et dumpe leurs propriétés et signatures `UFunction` exactes dans `poc_report.log`.
2. **`F7` — Test 1 & 2 : Extension `5 -> 7` + Passifs en slots `>= 5`**
   - Tente d'agrandir le conteneur `Otomo` à 7 slots et de déplacer automatiquement une monture en slot `5` et un planeur/porteur en slot `6` depuis la Palbox.
   - **À vérifier en jeu** :
     - Si slot `6` contient **Galeclaw** (avec un planeur standard équipé), saute et plane : le boost de vitesse + tir en vol s'active-t-il ?
     - Si slot `6` contient un Pal de **poids max** (Cattiva, Lunaris, etc.), vérifie le delta `MaxWeight` affiché dans le toast et `poc_report.log`.
     - Teste les touches `1` / `3` : le cycle combat reste-t-il bien confiné à `0..4` ?
3. **`Alt + 1` / `Alt + 2` — Test 3 : Invocation directe + Auto-Mount**
   - `Alt + 1` : invoque le Pal du slot `5` près du joueur, tente un montage automatique (`PalRiderComponent`), puis restaure ton slot combat actif (`0..4`).
   - `Alt + 2` : invoque le Pal du slot `6`.
4. **`Ctrl + F5` — Test 4 : Safe-Shrink (Évacuation vers la Palbox)**
   - Rappelle tout Pal utilitaire actif, renvoie tous les Pals des slots `>= 5` vers des slots libres de la Palbox et ramène le conteneur `Otomo` à 5 slots.

## Où trouver le rapport

Le rapport détaillé est généré/complété automatiquement dans :
- Mode `-Link` : `PalworldUtilitySlots/poc_report.log` (ignoré par Git)
- Mode copie : `D:\SteamLibrary\steamapps\common\Palworld\Mods\NativeMods\UE4SS\Mods\UtilitySlots\poc_report.log`

## Tests automatisés

```pwsh
pytest -v PalworldUtilitySlots
```

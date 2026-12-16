# Palworld-SmartUtilities

Mod UE4SS Lua 5.4 pour Palworld 1.0.5, solo et hôte Windows. Voir [README.md](README.md) pour les commandes, les touches et la désinstallation.

- `Scripts/main.lua` orchestre les événements sur le GameThread. Les callbacks différés doivent retrouver le même joueur, pawn et conteneur. Ne pas utiliser `LoopAsync` pour accéder au moteur.
- `slot_definitions.lua` fixe les offsets physiques indépendamment de l’ordre des déblocages. `pal_classifier.lua`, `slot_manager.lua`, `unlock_policy.lua` et `view_model.lua` restent testables hors UE4SS.
- `ue4ss_adapter.lua` isole les UObjects et les hooks. Appliquer la taille avant chargement. Ne jamais retirer les slots sur le menu principal. Le Party Menu Guard ne les cache qu’aux deux écrans d’équipe.
- Utiliser uniquement des échanges natifs confirmés par InstanceId. Ne jamais traiter une lecture échouée comme une place libre. Vérifier la capacité avant le rappel, puis revérifier les deux extrémités avant chaque échange. Ne réduire qu’une fois tous les emplacements supplémentaires vides.
- `palbox_picker.lua` gère la recherche dans la Palbox. Différer les clics hors de ProcessEvent. `darn_menu.lua` importe les réglages une fois. `hud_toast.lua` utilise le canal DarnToasts ou le HUD de secours.
- `state_store.lua` ne sérialise aucun UObject. Le miroir reste à côté de Scripts, hors du dépôt en mode jonction. Le codec MIT est dans `json.lua`.
- Le compagnon optionnel est dans `PalSchema/SmartUtilities`. Maintenir la cohérence des identifiants, des tarifs, des icônes et des traductions. Conserver la forme additive `productDataArray.Items`.
- Pour créer ou modifier une interface, suivre la [procédure commune d’intégration à l’UI vanilla](../PalworldMods/docs/VANILLA_UI.md). Capturer la référence en jeu avant de coder, puis fournir les captures avant/après.
- Vérifications ciblées depuis la racine avec `pytest -q tests`. Les doubles UE4SS ne remplacent pas la validation en jeu sur une copie de sauvegarde.
- Essais en jeu (UEBridge) : suivre la procédure commune dans [`../PalworldMods/docs/LIVE_TESTS.md`](../PalworldMods/docs/LIVE_TESTS.md) (moteur partagé `palworld_live`, `.venv-live` et `live.local.toml` centralisés dans `PalworldMods`). Les scénarios et sondes propres à SmartUtilities sont dans [docs/LIVE_TESTS.md](docs/LIVE_TESTS.md).

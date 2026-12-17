# Essais en jeu — SmartUtilities

La [procédure commune](../../PalworldMods/docs/LIVE_TESTS.md) couvre la préparation de UEBridge 1.2.0, le lancement isolé avec `launch`, la fenêtre de visualisation `view`, le pilotage des copies et l’arrêt avec `quit`. Ne pas la dupliquer ni la réadapter ici.

Cette fiche couvre uniquement les scénarios, la sonde d’autosave et les relevés propres à SmartUtilities.

## Interfaces en jeu

Suivre la [procédure commune d’intégration à l’UI vanilla](../../PalworldMods/docs/VANILLA_UI.md). Pour Smart Spheres, comparer un Pal sauvage et un alpha avec plusieurs types de sphères disponibles et une sphère différente de la recommandation équipée. Vérifier la ligne sous les PV du premier et celle de la barre de boss du second. Éloigner le réticule jusqu’à la fermeture de la jauge, revenir sur la cible, puis passer d’un Pal à l’autre. Contrôler ensemble la visibilité de la jauge, l’identité du Pal et la suggestion. Équiper la sphère recommandée doit masquer uniquement la suggestion.

### Vues Stats et Passifs du 17 décembre 2026

Sur « SU Palbox Pleine », Steam 1.1 build 27199634, en anglais à 2 560 × 1 440 avec PalboxSearchbar et PalBoxReorganized128x30, ouvrir la case Terre à la base. La sonde a monté la vue du mod dans la Palbox du joueur, sans autoriser d’échange. Les boutons ont été actionnés par leurs événements UMG.

- Comparer les quatre `WBP_MainMenu_Pal_Skill_Passive` de la fiche du Starryon #556 avec sa ligne. Les badges du sélecteur ont repris les noms, l’ordre et les couleurs natifs. Sur les premières pages Terre, Eau, Air et Planeur, la sonde a contrôlé respectivement 13, 5, 3 et 6 badges, tous en visibilité 3 et associés aux bons identifiants. Vérifier les noms longs « Stronghold Strategist » et « Remarkable Craftsmanship ».
- Filtrer sur « Starryon », trier par endurance, passer en page 2 puis faire un aller-retour entre Passifs et Stats. Les 14 badges de la page ont conservé leur ordre. Le filtre « Serenity » n’a trouvé aucun Pal, bien que le #559 ait ce passif.
- Fermer depuis Passifs et rouvrir le sélecteur. La case a récupéré le focus et la liste s’est ouverte sur Stats. Les commandes en français ont été contrôlées avec le jeu en anglais. La localisation des badges suit la langue du jeu. Les gestes physiques et les autres résolutions restent à vérifier.

### Sélecteur sur une case occupée, 17 décembre 2026

Sur « SU Palbox Pleine » (Steam 27199634, anglais, 2 560 × 1 440, échelle Slate 1,333, PalboxSearchbar actif), la sonde UEBridge a remonté la vue du mod dans la Palbox active et simulé un clic gauche sur la case Terre occupée. L’appui a activé le glisser-déposer. Le relâchement a ouvert le sélecteur avec 19 candidats après la sortie du callback. Un second clic a fermé le sélecteur en laissant la Palbox ouverte.

En déclenchant `OnDragDetected` entre l’appui et le relâchement, le sélecteur est resté fermé. L’InstanceId de l’occupant est resté identique. La sonde a appelé les gestionnaires sans réaliser de dépôt ni envoyer d’entrée physique. Les tests Lua couvrent le dépôt, les clics avec et sans Maj et la case verrouillée.

### Icônes de rôle du 16 décembre 2026

Sur « SU Palbox Pleine » (Steam 27199634, anglais, 2 560 × 1 351), ouvrir la Palbox, puis l’onglet Équipe et revenir à la Palbox. Dans la fiche vanilla, `Image_PartnerSkill` et `Image_PartnerSkill_Sq` sont distinctes des cadres. Sous les jauges, vérifier les ressources des quatre images dans l’ordre Terre, Eau, Air, Planeur. Les textures `T_icon_skill_pal_017`, `019`, `018` et `008` correspondent au rôle de la case, même pour une monture hybride.

Après relance complète, les deux panneaux ont affiché les quatre silhouettes sans fond ni cadre. UEBridge a relevé les images en visibilité 3 (sans interception des entrées), avec leurs ancêtres visibles. À la réouverture de la Palbox, un nouveau panneau portait les quatre images. Les relevés après transition ne mesurent pas le délai entre deux frames. Les tests Lua couvrent les teintes de sélection et de verrouillage ainsi que le retour au libellé localisé si une texture manque.

### Cases verrouillées et notifications du 16 décembre 2026

Sur la copie « SmartUtilityTest » (Steam 27199634, anglais, fenêtre de 2 560 × 1 351, échelle d’application 1), observer la sixième case d’arme de l’inventaire. Dans `WBP_PalInGameMenuItemSlotButton`, `CanvasPanelLineLock` contient un fond sombre et `Line_Lock` à −45°, centré, de taille 108 × 1,5 pour un carré de 76. Les deux teintes ont un alpha de 0,3. L’opacité du panneau passe de 1 sur la case verrouillée à 0 sur la voisine ouverte.

La copie a sept victoires et ses cases supplémentaires sont évacuées. La sonde a monté la vue du mod dans les écrans du joueur et simulé de zéro à quatre victoires à l’entrée de `view.rows`, sans modifier les données du joueur. Après relance sans le pack marchand, la Palbox et l’onglet Équipe ont affiché respectivement quatre, trois, deux, une et zéro diagonale. Chaque trait de 72 × 1,5 suit le diamètre du portrait, ignore les entrées et dépend du panneau de la vue. À chaque changement de seuil, la sonde a lu la visibilité des ancêtres dans le même appel GameThread. L’ancien panneau était détaché et le nouveau visible. Ce contrôle ne mesure pas le délai entre deux frames. Les clics, le renvoi d’un occupant reverrouillé et les cases d’outils sans victoire sont couverts par les tests Lua.

Après une nouvelle relance sans DarnToasts, la sonde a exécuté la fonction `notify` de `main.lua` avec le HUD de SLib. Hors debug, `ko` est resté silencieux et `confirm_shrink` a affiché le raccourci. En debug, `ko` a affiché `[SmartUtilities] Pal knocked out`. Aucune évacuation lancée.

### HUD après un changement de monde, 16 décembre 2026

Lancer `secondary` sans monture, puis `switch full` sans quitter le jeu. Sur « SmartUtilityTest », attendre le sélecteur vanilla seul. Sur « SU Palbox Pleine », vérifier les textures de Starryon et Frostallion dans la jauge visible du joueur local. Refaire le trajet avec `switch secondary` puis `switch full`. Le test Lua couvre aussi le départ avec le planeur seul.

Avant correction, sur deux essais, le second monde contenait les trois montures mais aucun portrait dans la jauge visible. Trois instances de `WBP_Ingame_PalHPGauge_C` coexistaient. La première jauge du joueur avait un parent valide et une visibilité locale de 4, mais `IsVisible()` renvoyait faux. Comparer les adresses de la jauge retenue et de la jauge visible. Limiter l’inspection des enfants à cette dernière. Une sonde parcourant toutes les instances a coïncidé avec une violation d’accès UE4SS.

Après correction, les deux arrivées dans `full` ont affiché les deux portraits sur la jauge visible, avec trois puis cinq instances en mémoire. Le retour dans `secondary` a masqué les deux portraits.

À 2 560 × 1 440, passer Terre à zéro PV sur la copie et sortir Air. Dans l’équipe puis dans la Palbox, vérifier le portrait rougeâtre sans anneau et les PV vides de Terre, ainsi que l’anneau cyan d’Air. Après rappel, vérifier le fond rouge de Terre sur le HUD et rétablir les PV. Aucun masquage observé pendant les 90 relevés à l’invocation et 90 au rappel, demandés toutes les 16 ms.

### HUD en colonne du 16 décembre 2026

Sur « SU Palbox Pleine », à 2 560 × 1 440 en français, comparer un Pal de combat et la monture Terre à zéro PV. Les deux portraits utilisent le fond rouge natif `Image_PalDying`. Les deux montures occupent une colonne de 92 unités locales avec une touche pour Terre et deux pour Air. L’icône Alpha de Frostallion est absente du HUD utilitaire et présente dans la Palbox et l’équipe, avec les cadenas de favori. Après invocation, un seul portrait reste visible avec son anneau cyan. Aucun masquage observé sur 90 relevés à la montée et 90 à la descente, espacés d’au moins 16 ms. À 1 920 × 1 080, vérifier aussi le remplacement de Terre par Eau en nage.

### HUD permanent et double appui du 16 décembre 2026

Sur la copie « SU Palbox Pleine » en français à 2 560 × 1 440, vérifier les portraits à droite du sélecteur de combat, hors cible d’outil. La sonde UEBridge a exécuté la logique Smart Mount avec un ou deux appels espacés de 80 ms. Les tests Lua couvrent les événements de touche, y compris un second appui commencé avant l’expiration des 300 ms et relâché après, grappin désactivé. Aucun événement clavier Windows envoyé.

| État du joueur | Appui simple | Double appui |
| --- | --- | --- |
| À pied au sol | Terre (5) | Air (7) |
| En chute au-dessus de l’eau | Terre (5) | Air (7) |
| En nage | Eau (6) | Air (7) |
| Au sol avec Terre K.O. | Refus, portrait rouge | Air (7) |

Pour Terre et Air, suivre le parent natif, son enfant ajouté, la case déployée et l’état de monte à la montée puis à la descente. Sur 90 relevés par transition, demandés toutes les 16 ms et répartis sur environ 2,6 secondes de jeu, aucune disparition observée après correction. Après la descente, vérifier le maintien du portrait cyan jusqu’au rappel, puis le retour des deux choix. Dans l’équipe et dans la Palbox, vérifier simultanément Terre à zéro PV sans texte sur la barre et Air déployé. Rétablir les PV sur la copie.

À 1 920 × 1 080, le second essai a confirmé les deux portraits à pied, la montée sur Air avec Terre K.O., puis les mêmes indicateurs dans l’équipe et dans la Palbox. Après retour à 2 560 × 1 440, les neuf cases étaient présentes, Terre soigné et aucune monture déployée.

### Montures et alimentation du 16 décembre 2026 (avant le HUD permanent)

Copie « SU Palbox Pleine », Steam 1.1 build 27199634, français. Fermer tous les menus. Relever les neuf InstanceId et les quantités du sac de nourriture (conteneur FoodEquip). Dans la copie uniquement, abaisser la satiété d’un seul utilitaire rangé avec `SetFullStomach`, puis attendre la consommation native avant de passer au suivant. Ne déclencher aucune action de nourrissage. Smart Pal Feeding était actif pendant le test.

| Case | Satiété avant le repas | Satiété après le repas | Yakisoba restants |
| --- | ---: | ---: | ---: |
| Terre | 12 | 333 | 24 |
| Eau | 10 | 200 | 23 |
| Air | 10 | 331 | 22 |
| Planeur | 10 | 150 | 21 |

Le sac contenait initialement 25 yakisoba et un ragoût. À chaque étape, une seule portion a disparu et les huit autres valeurs de satiété sont restées identiques. Le ragoût est resté dans le sac. La satiété de Frostallion a aussi diminué pendant son déploiement.

Pour le rappel, amener les PV de Starryon à zéro sur la copie et vérifier `IsDead()`. Blesser légèrement Frostallion pour rendre le remplissage de sa jauge visible. L’invoquer, monter puis descendre sans rappeler. Vérifier le portrait de combat sélectionné, le portrait utilitaire et sa touche. Ouvrir successivement les Pals dans l’équipe et la Palbox de base. Vérifier les jauges, les anneaux rouge et cyan, les marques Alpha et Favori, puis refermer. Déclencher la branche Smart Mount hors cible d’outil et contrôler la disparition du portrait sans changement du Pal sélectionné. Rétablir les PV des deux Pals sur la copie.

Résultat sur le HUD local et les deux menus à 1 920 × 1 080 (échelle 1) et 1 600 × 900 (0,833). La sonde a relevé l’état de monte, la case déployée et la présence du portrait dans le canvas de la jauge native. Le portrait est revenu au premier relevé après la descente (16 à 24 ms de temps de jeu sur deux essais) et a disparu au premier relevé après le rappel (17 à 42 ms). Ces délais bornent les observations. La sonde a invoqué la fonction Smart Mount du mod via UEBridge. Les tests Lua couvrent l’appui et le relâchement d’Alt. Aucun événement clavier Windows envoyé.

Un crash moteur lors du passage de l’inventaire à l’équipe après changement de résolution n’a pas été reproduit après relance, sur quatre ouvertures de l’équipe et deux de la Palbox à 1 600 × 900. Cause indéterminée.

### Sélecteur de Pals du 17 décembre 2026

Sur « SU Palbox Pleine », Steam 1.1 build 27199634, en anglais à 2 560 × 1 440, ouvrir le gestionnaire à la base. La sonde a monté la vue du mod dans le canvas de la Palbox active, avec les affectations désactivées. PalboxSearchbar et PalBoxReorganized128x30 étaient actifs.

- Les quatre rôles ont conservé le même centre vertical. Le panneau de 420 unités commence à 330 dans le viewport de hauteur 1 080, même avec les 49 unités supplémentaires du bouton de changement des Pals de la base. Le sélecteur recouvre une partie de la liste de base jusqu’à sa fermeture.
- Cliquer sur les en-têtes via UMG. Le tri d’endurance est passé de Starryon (230) à Pyrin Noct (100) en inversant le sens. Le tri par nom a commencé par Chillet. Depuis la page 2, le tri par vitesse a rétabli la page 1. La recherche « Starryon » a survécu au changement de tri.
- Donner le focus au champ, saisir puis effacer le filtre avec `SetText`. Les actions enregistrées sur `WBP_PalStorageMenu` sont passées de cinq à deux, puis de nouveau à cinq après transfert du focus ou fermeture du sélecteur. La case Terre a récupéré le focus. La réouverture a rétabli le tri par défaut. La sonde n’envoie pas de touches physiques, dont Retour arrière.

### Indications, Palbox et inventaire du 16 décembre 2026

Essai sur « SU Palbox Pleine », Steam 1.1 build 27199634, français, 2560 × 1440, échelle Slate 1,333. PalboxSearchbar et PalBoxReorganized128x30 étaient actifs. Chaque modification du rendu a été suivie d’une relance complète. Les captures restent hors dépôt.

- **Indications.** Viser un gisement près d’une pierre à ramasser. Vérifier que le propriétaire de l’interaction est bien la pierre. La ligne passive `WBP_Ingame_Interact` du Multicutter doit alors rester dans le canvas du HUD local. Reculer juste au-delà de 5 m sans perdre la cible. « Approche-toi » et « Pierre » occupaient deux lignes de 48 unités, sans recouvrement. Ouvrir puis fermer l’inventaire et tourner la caméra à 175° puis à 0°. Sur 33 relevés en 1,020 s, le parent est resté visible pendant la rotation. La ligne a disparu puis est revenue au premier relevé suivant chaque rotation, respectivement 19 et 25 ms plus tard. Ce sont des bornes d’observation en temps de jeu. Aucun gisement avec une interaction propre n’a été trouvé. Le rattachement à `IndicatorVerticalBox` a été simulé en fournissant l’identité du coffre actif à la vue. Les variantes pioche, hache et canne ont aussi été injectées dans la vue.
- **Sélecteur.** Ouvrir le gestionnaire depuis la Palbox de base puis le sélecteur Terre. Avec 19 choix, le clic UMG sur la flèche a ouvert la deuxième page. Le filtre « Starryon » a rétabli la page 1 en gardant le focus. Une recherche sans résultat, la fermeture et la réouverture ont été vérifiées. Le bouton de la case Terre a récupéré le focus après chacune des deux fermetures. Les décors `WBP_Menu_btn` et `WBP_Common_NumArrow` sont passifs. Les clics passent par les boutons différés de SLib.
- **Cases utilitaires.** Sur le menu réel, la sonde a forcé la selle manquante, la récupération, le survol et les deux verdicts de dépôt. Vérifier le disque `FocusedFrame` derrière le portrait, la présence du verrou et la lecture simultanée de l’indication en en-tête et de l’avertissement sous les cases. Aucun échange de Pal pendant cet essai.
- **Inventaire.** Capturer les quatre cases natives. Dans la vue de sonde uniquement, masquer ces quatre sections et simuler l’indisponibilité des boutons d’outils. Les quatre sections de secours ont réutilisé `Canvas_EquipmentSlots`. Vérifier le focus sur la pioche et le symbole de réparation du Multicutter à 0/850. La sonde a demandé le focus au bouton UMG. Les gestes physiques de drag-and-drop et les autres résolutions restent à vérifier en jeu.

## Scénarios SmartUtilities

Exécuter depuis la racine de `Palworld-SmartUtilities` avec le venv partagé de `PalworldMods` (`tools/live.py` résout `PALWORLD_MODS_ROOT` ou `../PalworldMods`, et lit `PalworldMods/live.local.toml` sauf surcharge locale). Les commandes partent du monde à vérifier et y reviennent en cas de succès. Utiliser `--label` pour nommer l’archive.

```powershell
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live.py run party-autosave
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live.py run party-reload --label party-check
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live.py run world-isolation --other secondary
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live.py replay party-check
```

| Scénario | Preuve recherchée |
| --- | --- |
| `party-autosave` | Les neuf InstanceId restent dans l’ordre pendant l’autosave du menu d’équipe et après fermeture. |
| `party-reload` | Même contrôle, puis comparaison avec la sauvegarde de sortie, l’équipe rechargée et une autosave fraîche. |
| `world-isolation` | Les deux copies présentent des inventaires distincts. Chaque inventaire concorde avec sa sauvegarde de sortie et le premier est retrouvé au retour. |

## Sonde autonome d’autosave d’équipe (`tools/live_autosave.py`)

Préparer une copie solo réservée avec cinq Pals de combat et quatre utilitaires tous affectés, puis lancer jeu chargé (menus fermés, en arrière-plan) :

```powershell
V:\Projects\PalworldMods\.venv-live\Scripts\python tools/live_autosave.py `
  --copy $testWorldFolder `
  --ue4ss $ue4ssRoot `
  --game-dir $palworldInstall `
  --game-pid (Get-Process Palworld-Win64-Shipping).Id `
  --oodle $oodleDll `
  --artifacts $newReportDirectory
```

Le pilote vérifie le joueur, le monde et les neuf identifiants avant d’ouvrir l’inventaire par son action native et de sélectionner l’onglet d’équipe. La CLI exige deux fichiers réécrits après l’observation du menu ouvert, copie et décode l’autosave puis ferme le menu. Le test réussit si les neuf identifiants restent à leurs emplacements dans la sauvegarde et dans l’équipe en mémoire. Toute interruption du menu, changement de monde/conteneur ou sauvegarde différente arrête le test.

## Relevés et validations historiques

### Travail des Pals utilitaires, 16 décembre 2026

Sur Palworld Steam Windows 1.1 (27199634), charger la copie « SU Palbox Pleine » près du réfrigérateur. Vérifier `Native combat filters ready` et la nouvelle option activée dans **Jeu** sur un profil sans clé `block_utility_work`. Invoquer sans monter. Pour chaque mesure, contrôler `GetSpawnedOtomoID()`, l’acteur de la case, son `CharacterParameterComponent:GetWork()`, `IsAssignedFixed()` et l’action de son contrôleur via `ActionsComp:GetCurrentAction_BP()`.

La [sonde de travail](../tools/check_utility_work.lua) échoue si une tâche est réservée, même quand l’animation reste celle du suivi. Sur la copie vérifiée par le pilote, appeler depuis `Driver.call` le code Lua `return assert(loadfile(path))(ctx, 6)` avec le chemin absolu de la sonde et le contexte courant de `SLib.context`. Utiliser l’indice 6 pour la case Eau et 7 pour Air avec une équipe de combat de cinq Pals. Répéter la lecture pendant au moins 15 secondes pour couvrir la sortie de veille.

1. Frostallion en case 8 est resté en suivi (`BP_AIAction_OtomoFollow_C`) sans travail. En désactivant le réglage à chaud, le même acteur a rejoint le réfrigérateur en six secondes (`BP_AIAction_Worker_Working_C`, `PalWorkOnlyJoin`). Après réactivation, il a libéré le poste et repris le suivi sans rappel.
2. Sur le même réfrigérateur, appeler `SetOtomoWorkActionFixedAssign` sur la racine d’IA du Pal. Avec le blocage, aucune affectation. Sans le blocage, `IsAssignedFixed()` est passé à vrai. Réactiver le réglage a supprimé l’affectation et rétabli le suivi. La monte et le rappel ont aussi été vérifiés avec le blocage.
3. En case 1, Anubis a pris une tâche de production (`PalWorkProgress`) malgré le blocage des utilitaires.
4. En case 7, la monture aquatique (`FairyDragon_Water`) pouvait réserver une plantation tout en suivant le joueur. Avec le filtre de réservation, aucun des 14 relevés après invocation n’a montré de tâche. Après désactivation, le Pal a rejoint une plantation et travaillé dessus.
5. Avec le blocage, l’ordre direct sur la scierie (`BP_BuildObject_StationDeforest2_C`) a laissé la monture aquatique libre. Sans le blocage, le même Pal est passé à `BP_AIAction_Worker_Working_C` avec affectation fixe. Après réactivation, les deux lectures suivantes ont confirmé la libération du poste.

Ces essais couvrent le solo en base. La coupe d’un arbre en exploration, la récolte sauvage, la cuisson et une partie avec un second joueur restent à vérifier séparément.

### Sélection directe des outils du 17 décembre 2026

Sur la copie solo « SU Palbox Pleine », Palworld 1.1 Steam 27199634, en anglais à 2 560 × 1 440, relever les dix identifiants de `WeaponLoadout`, l’index sélectionné et l’objet en main. Le sélecteur démarre avec six entrées dans `spawnedWeaponsArray`. Sélectionner la case 9 à ce stade donne le bon index et un acteur factice. Après extension à dix entrées, `OnUpdateWeaponLoadoutSlot` prépare l’acteur de la case ciblée. Attendre la confirmation de son index et de son DynamicId avant de sélectionner la case. Vérifier ensuite l’identité en main.

- Grille pleine, enchaîner grappin, Multicutter, canne et hache puis ranger la hache. Contrôler le retour à l’objet initial et les dix cases après chaque action. Les deux sens de défilement natif depuis la hache ont ramené la sélection dans la plage débloquée.
- Grille vide, sélectionner une case native vide, déclencher la commande contextuelle de coupe et essayer chaque raccourci par son action Lua. Le Multicutter est prioritaire pour la coupe. Chaque rangement a rétabli les mains nues. Après remise des objets à leur place, la comparaison des sauvegardes a relevé zéro changement d’inventaire sur 182 cases occupées.
- Sauvegarder avec la hache en main, recharger puis redémarrer complètement. Vérifier que l’acteur est recréé et correspond au même exemplaire.
- Dans `WBP_Ingame_WeaponChange_C` du joueur, contrôler les enfants de `VerticalBox_List` et le focus de `CachedSelectedWeaponListWidget`. La liste conserve ses cinq lignes ou la ligne mains nues. Une ligne native supplémentaire reçoit le focus, puis disparaît au rangement.

Le pilote appelle les actions Lua sur le GameThread. Les entrées physiques, la récolte, le lancer du grappin, la pêche et la coop restent à valider avec cette sélection.

### Multicutter et catalogue du 15 décembre 2026

Relevé sur Palworld 1.1 Steam, build 27199634, avec la copie « SU Palbox Pleine ». Les tables chargées ont été lues par UEBridge. Les références de meshes et les textes anglais ont été recoupés dans le paquet du jeu.

- `DT_ItemDataTable` contient un seul `LaserMiningTool`. Sa texture est `T_itemicon_Weapon_LaserMiningTool`. Les grappins jouables vont de `GrapplingGun` à `GrapplingGun5`. Les six cannes combinent `FishingRod_01`, `02` ou `03` avec le suffixe `_1` ou `_2`. Les entrées Old, Good, Super, Legendary et Test ne sont pas jouables.
- `BP_MapObject_DamagableRock0018_C` référence `Chromium`. Les classes numérotées 0020, 0021 et 0022 référencent respectivement `SM_SkyIslandOre`, `SM_WorldTreeRock` et `SM_MagmaRock`. `BP_MapObject_DamagableWood0001_C` référence `Wood_Ancient` et `SM_pal_b09_Hickory_Pignut_Undergrowth`. Les règles par classe couvrent ces acteurs. Les deux Jungle Pine du biome b09 ont des types de feuillage `Unbreak`.
- Solmora et Solmora Lux utilisent `KingSunfish` et `KingSunfish_Thunder`, avec leurs selles `SkillUnlock_` respectives. Les deux ont 1 300 en nage rapide et 220 en endurance. Les tables des Pals et des passifs conservent les records de vitesse et d’endurance des montures terrestres (1 900 et 400), aquatiques (3 000 et 410) et volantes (3 300 et 350). Les sept Blueprints de planeur Tier4 gardent Eagle en tête à 1 700.
- Les dix sphères jouables gardent leur ordre. Croiser `CaptureSphereType` des Blueprints avec `PalGameSetting.CaptureSphereLevelMap` donne 7, 14, 20, 27, 33, 38, 44, 50, 58 et 64. Hyper a le type 5 et Ultra le type 4. `PalSphere_Ancient_1` correspond à Astrale / Sol, `PalSphere_Ancient_2` à Antique / Ancient.

Le Multicutter testé avait une durabilité de 0/850. Les actions Lua sur le GameThread ont vérifié le choix de case et les échanges avec le sac, les rechargements en cases 7 et 8, la sélection depuis ces deux cases devant un chêne et un gisement, puis le retour après annulation du grappin depuis la case 8. Le libellé français à taille 14 mesure 171 unités Slate. Les captures montrent le cartouche complet et sa disparition une fois l’outil en main.

L’évacuation des outils a rendu le Multicutter au sac et réduit la grille à six cases. Après remise en place et autosave, les identifiants des outils étaient identiques à ceux de la capture initiale. Seule la quantité de yakisoba avait diminué d’une unité. Les gestes souris et clavier sont couverts par les doubles des hooks. Le pilote n’envoie aucune entrée Windows.

### Mesures des scénarios du 15 décembre 2026

Depuis « SU Palbox Pleine », trois `wait-save` entrecoupés de deux `switch` via « SmartUtilityTest », puis un `diff` avant/après, ont pris 140,37 s cumulées dans la CLI. Le parcours `world-isolation --other secondary` a pris 80,99 s et sa première relecture 0,50 s. Les deux parcours ont retrouvé les 203 cases occupées d’origine. La séquence manuelle attend trois autosaves. Le scénario exploite aussi les deux écritures de sortie. La durée dépend du cycle de sauvegarde.

Le journal Codex des six appels réussis donne 809 tokens d’entrée hors cache et 362 générés, contre 611 et 119 pour l’appel groupé. Ces valeurs couvrent les tours d’émission des commandes avec le même lanceur, hors préparation, diagnostic des essais interrompus et relecture. Le contexte de chaque tour influe sur le cache.

Les contrôles en jeu ont couvert les deux scénarios d’équipe et l’isolation des inventaires.

### Mesures des transitions du 15 décembre 2026

Sur Palworld 1.0.5, les boutons du titre étaient déjà activés 2,28 s avant la disparition de l’écran de chargement lors d’une relance. Lancer une partie pendant cette transition a bloqué le jeu sur le titre. Le pilote attend que les widgets `WBP_LoadingScreen_C` et `WBP_LoadingScreen_Transition_C` soient invisibles avant de poursuivre.

Depuis « SU Palbox Pleine », deux exécutions de `switch secondary full` via « SmartUtilityTest » ont pris 39,75 s et 40,61 s dans la CLI, avec 71 et 73 appels Lua internes. Chaque rapport confirme deux sauvegardes de sortie et les deux mondes attendus, menus fermés. Une relance Steam avec chargement de la première copie a pris 45,38 s, avec remise de la fenêtre en arrière-plan. Le rechargement par le titre a pris 21,11 s et le retour au titre seul 4,64 s.

La seconde commande autonome a occupé un appel d’outil et 112 tokens générés dans le journal Codex. En incluant le tour suivant qui lit le résultat compact et demande le rapport, les deux tours totalisent 358 tokens d’entrée hors cache et 133 tokens générés. Le relevé historique de 113 s, 11 appels, 6 043 entrées hors cache et 1 293 tokens générés incluait aussi des contrôles et des recherches parallèles. Cette comparaison mesure le coût pratique des deux parcours, sans isoler le seul effet de la CLI.

### Validation en jeu du 14 décembre 2026

Sur « SU Palbox Pleine », le pilote a ouvert le menu d’équipe à 21 h 16 min 38 s avec Palworld en arrière-plan. L’autosave de 21 h 17 min 01 s contient les mêmes neuf InstanceId aux mêmes emplacements que la sauvegarde de référence. Le pilote a fermé le menu à 21 h 17 min 02 s et retrouvé la même équipe en mémoire.

Un essai complémentaire de rechargement par le titre via UEBridge a écrit une nouvelle sauvegarde à 21 h 23 min 44 s, rechargée ensuite par le jeu. Les neuf InstanceId occupaient les mêmes emplacements dans l’autosave du menu, la sauvegarde de sortie, l’équipe rechargée et l’autosave de 21 h 27 min 20 s. Les indices 5 à 8 correspondaient aux quatre affectations de `state_store.json`, dans l’ordre monture terrestre, aquatique, volante et planeur. Aucun de ces Pals ne figurait dans la Palbox de 3 840 Pals.

Après rechargement, `WBP_PalStatus_C.displayHandles` contenait uniquement les cinq Pals de combat, dans l’ordre de l’équipe. UMG signalait cinq lignes visibles et une sixième masquée dans `PalPanels`. Les neuf identités sont restées en place pendant l’ouverture et après la fermeture du menu. Dans l’autosave de 21 h 29 min 50 s, le contenu de l’équipe, de la Palbox, du sac et de la grille d’équipement était identique à celui de la référence prise avant le retour au titre.

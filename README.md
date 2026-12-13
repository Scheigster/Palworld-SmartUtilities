# Smart Utility

Quatre emplacements dédiés dans l’équipe native de Palworld, en plus des Pals de combat. Les montures restent hors de la rotation de combat. Le planeur fonctionne avec le saut normal. Le mod ne simule aucun passif de poids ou de compagnon.

**Cible** — Palworld 1.0.5 sous Windows, UE4SS v4.0.0, solo ou joueur hôte en coop. Les clients distants et les serveurs dédiés ne sont pas pris en charge.

**État** — Les mécanismes natifs ont été validés en jeu sur le POC à deux slots. La version à quatre slots a été testée hors jeu. Utilise une copie de sauvegarde pour le premier essai. La [roadmap](ROADMAP.md) distingue les vérifications déjà faites des essais en jeu restants.

## Outils dans l’inventaire

Sur une **copie de sauvegarde**, hors menu et à pied, **F6** contrôle la grille. **Ctrl+F6** ajoute quatre cases vides après les six cases natives. Sauvegarde puis recharge le monde avant d’y placer des outils. Si **F6** indique déjà dix cases, passe directement à l’inventaire.

Dans le sac, fais un **clic droit** sur un outil pour le placer dans sa case dédiée. Si elle est occupée, l’ancien outil prend la place du nouveau dans le sac. Tu peux aussi glisser un outil du sac ou d’une case d’arme inactive vers la case correspondante, ou cliquer sur cette dernière pour choisir l’exemplaire.

Pour le retirer, glisse-le vers une case vide du sac ou une case d’arme vide, débloquée et inactive. Le clic droit sur la case dédiée ou **Retirer** choisit automatiquement une place, en priorité dans le sac.

| Alt gauche + chiffre | Outil | Ligne |
| --- | --- | --- |
| 1 | Grappin | Tête |
| 2 | Pioche | Corps |
| 3 | Hache | Bouclier |
| 4 | Canne à pêche | Planeur |

Si **4** ouvre « Ordre au Pal », maintiens **Alt gauche** avant de presser **4** pour sortir ou ranger la canne. Le mod suspend la roue pendant l’appui sur Alt gauche. Dans l’inventaire, **R** masque les cases avec l’équipement tant que « Rangement Pratique Groupé » est ouvert.

Répète le raccourci pour reprendre l’objet précédent. **Changer d’arme**, par exemple à la molette, range automatiquement l’outil et conserve ta nouvelle sélection. Si la grille était pleine, l’objet déplacé retrouve sa case d’origine. Attends la fin du rangement avant de réorganiser la grille. Si tu as déjà remis l’outil dans le sac depuis une case prêtée vide, **F6** permet de vérifier où il se trouve.

Si la confirmation du rangement a été interrompue mais que l’outil est revenu dans sa case dédiée, réessaie le retrait par clic droit. Tu peux laisser le nouvel occupant de la case d’arme en place si elle était vide avant l’emprunt. Consulte le [guide de reprise](TOOL_SLOTS.md#reprise-et-retrait) si le refus persiste.

Le glisser-déposer depuis le sac et le retrait par clic droit ont été validés en jeu pour la pioche et la hache, ainsi qu’Alt gauche + 2 pour la pioche. Consulte le [guide des outils](TOOL_SLOTS.md) pour les conflits de touches, la reprise de l’ancien PoC et les essais restants.

### Viser au grappin avec Alt

Place le grappin dans sa case dédiée. À pied ou en chute, maintiens **Alt gauche** pendant **350 ms** pour le sortir. Attends le réticule, puis fais un **clic gauche** pour lancer le grappin. Tu peux relâcher Alt dès le lancer. Le mod reprend l’objet précédent après la traction.

Relâche Alt sans cliquer pour annuler et ranger le grappin. **Alt gauche + 1** reste disponible pour le garder en main. Si tu le tenais déjà, le maintien contrôle uniquement la visée.

Dans [config.lua](Scripts/config.lua), règle `config.grapple_hold_ms` en millisecondes ou mets `false` pour désactiver le maintien. Redémarre le jeu après une modification. Voir les [priorités et cas particuliers](TOOL_SLOTS.md#grappin-au-maintien).

### Sortir la hache, la pioche ou la canne en visant

À pied, approche-toi à moins de 5 m d’un arbre ou d’un gisement. Si l’outil est dans sa case dédiée, **[Alt] Sortir la hache** ou **[Alt] Sortir la pioche** apparaît près de la ressource. Tu peux bouger la caméra sans garder le réticule sur le tronc. Relâche **Alt gauche** pour équiper l’outil. Un nouvel appui sur la même ressource le garde en main.

Pour changer de cible, rapproche-toi de l’autre ressource et tourne ton personnage vers elle. **Approche-toi** indique que tu viens de dépasser les 5 m. Pour appeler ta monture, éloigne-toi ou tourne le dos à la ressource. **F6** affiche la distance, le nombre de ressources proches et la durée du suivi.

Depuis la rive, vise l’eau près d’une ombre de poisson visible. Le mod [détecte les ombres jusqu’à 25 m](CONTEXT_TOOLS.md#canne-à-pêche) du personnage. Quand **[Alt] Sortir la canne** apparaît, fais un appui bref sur **Alt gauche** pour équiper la canne assignée. Le lancer et le mini-jeu restent manuels. La portée du lancer reste celle du jeu.

Pour désactiver à la fois la détection et l’affichage, décommente `config.context_tools = false` dans [config.lua](Scripts/config.lua), puis redémarre le jeu. Les raccourcis manuels restent disponibles.

## Installation

1. Ferme Palworld et copie le dossier `%LOCALAPPDATA%\Pal\Saved\SaveGames`.
2. Depuis la racine du dépôt, lance une des commandes suivantes sous PowerShell 7.

```pwsh
# Mod Lua autonome, progression par tours
pwsh -NoProfile -File .\Deploy-Mod.ps1 -PreserveConfig

# Mod Lua avec le compagnon du Marchand de médailles, si PalSchema est installé
pwsh -NoProfile -File .\Deploy-Mod.ps1 -PalSchema -PreserveConfig

# Développement, avec jonctions NTFS vers les deux dossiers du dépôt
pwsh -NoProfile -File .\Deploy-Mod.ps1 -Link -PalSchema
```

Le script accepte `-PalworldDir` pour une installation personnalisée. Le dossier cible est `Mods\NativeMods\UE4SS\Mods\SmartUtility`. Le compagnon va dans `Mods\NativeMods\UE4SS\Mods\PalSchema\mods\SmartUtility`. Omettre `-PalSchema` laisse un compagnon existant en place.

En copie, `-PreserveConfig` conserve le fichier local. Les anciennes options du POC sont ignorées et les réglages absents prennent les valeurs par défaut. En mode `-Link`, la configuration active est celle du dépôt. Le script sauvegarde les anciennes copies dans un dossier `SmartUtility-backup-*` à la racine du jeu.

## Utilisation

### Dans le menu d’équipe

Ouvre **Pals dans l’équipe** avec **P** par défaut. Sous **Relâcher le Pal**, survole un portrait de la section **Pals utilitaires** pour voir le modèle 3D et la compétence partenaire. Clique pour ouvrir la fiche en lecture seule. Pour changer les affectations, ouvre la Palbox.

Dans les deux menus, une icône rougeâtre en haut à droite du portrait indique qu’il manque la selle de cette variante. Survole l’icône pour afficher **Selle manquante**.

### Dans la Palbox

Sous **Préréglage d’équipe**, survole un Pal utilitaire pour afficher sa fiche dans le panneau de droite. Les cases **Terre**, **Eau**, **Air** et **Planeur** acceptent les gestes suivants.

- **Glisser-déposer** entre la Palbox et une case utilitaire dans les deux sens. Les coins passent au vert si le dépôt est autorisé, au rouge s’il est refusé. Dépose le Pal sur une case vide pour le déplacer ou sur un autre Pal pour échanger leurs places, même si la Palbox est pleine. Entre deux rôles, chaque Pal doit être compatible avec sa destination.
- **Clic gauche** sur une case débloquée pour afficher les Pals compatibles de toutes les pages. Survole une ligne pour voir la fiche du Pal à droite, puis clique pour le choisir. La croix rouge ou un second clic sur la case ferme le sélecteur et laisse la Palbox ouverte.
- **Clic droit** sur un Pal utilitaire pour le renvoyer à la première place libre dans la Palbox. Le renvoi reste possible si le rôle a été reverrouillé. Si la Palbox est pleine, le Pal reste en place.

Le sélecteur classe les montures par vitesse de sprint, ou de nage rapide pour **Eau**, puis par endurance. Pour **Planeur**, il utilise la vitesse de vol plané au rang actuel, puis le rang de la compétence. Les jauges comparent les valeurs de base de toute la liste, hors bonus passifs. Le rang est sur cinq et un tiret indique une valeur indisponible.

Si le tri change la case visée pendant un glissement, recommence le geste. Fermer la Palbox annule un échange encore en attente du rappel.

### Raccourcis hors de la Palbox

| Touche par défaut | Action |
| --- | --- |
| Num 0 | Ouvrir ou fermer la gestion des slots |
| Alt gauche bref | Au sol, la ressource sélectionnée a priorité. Sinon, Smart Mount sélectionne Terre ou Air si Terre est vide. Dans l’eau, Eau. En chute, Air. En selle, descendre et rappeler. |
| Alt gauche maintenu | Viser avec le grappin assigné ou déjà en main. Clic gauche pour lancer, relâchement sans clic pour annuler. |
| Alt gauche deux fois au sol | Air dans les 300 ms |
| Num 1, Num 2, Num 3 | Terre, Eau, Air. Répéter pour rappeler ou choisir une autre monture pour changer. |
| Ctrl + Alt + Num 0 | Tout renvoyer en Palbox et réduire l’équipe (Safe-Shrink) |

**Smart Mount** se déclenche au relâchement d’**Alt gauche**. Maintenir la touche ne répète pas l’action. AltGr reste disponible. Pour rétablir Alt + F, décommente la ligne `config.hotkeys.smart` dans [config.lua](Scripts/config.lua) et utilise `config.hotkeys.smart = { "F", "ALT" }`.

Appuie sur **0 du pavé numérique**, choisis **Assigner** ou **Remplacer**, puis recherche un Pal par nom, espèce ou identifiant interne. Seuls les Pals de la Palbox compatibles avec le rôle sont listés. Un remplacement échange les deux Pals sans place libre supplémentaire. **Renvoyer** libère un seul slot. En cas d’alerte de récupération (ancien POC, rôle incompatible ou changement de progression), vérifie les occupants et renvoie-les avant de les réassigner.

La selle de la variante exacte est exigée par défaut pour les montures. Le planeur ne nécessite pas de gants. Un Pal K.O. ne peut pas être invoqué. Si la monte automatique échoue, utilise F près du Pal. Les raccourcis sont bloqués dans les menus, le chat et la Palbox. En Arène, les utilitaires sont rappelés et les raccourcis bloqués par défaut.

## Progression et configuration

**Mode de test actif** — `config.debug_unlock_all = true` dans [config.lua](Scripts/config.lua) ouvre les quatre slots sans achat ni victoire de tour. Ce réglage conserve les exigences de selle et ne donne aucun objet. Les assignations restent réelles et sont sauvegardées. Avant de revenir à la progression normale, renvoie en Palbox les Pals des slots que tu n’as pas encore débloqués. Passe ensuite cette option à `false` et redémarre le jeu. `config.debug` contrôle uniquement les logs.

Le mode `auto` utilise le [compagnon PalSchema](PalSchema/SmartUtility/) si ses quatre objets existent dans le jeu. Le [Marchand de médailles](https://paldb.cc/en/Medal_Merchant) les vend uniquement en Dog Coins. Le pack [ajoute les offres au stock](https://okaetsu.github.io/PalSchema/docs/dev/types/arrayproperty) sans modifier les autres articles ni la monnaie. Sans compagnon, le nombre de boss de tour distincts vaincus débloque les slots dans cet ordre, quelles que soient les tours choisies.

| Slot | Objet clé | Dog Coins | Boss de tour |
| --- | --- | ---: | ---: |
| Terre | Harnais terrestre | 50 | 1 |
| Planeur | Étui planeur | 75 | 2 |
| Eau | Harnais aquatique | 100 | 3 |
| Air | Harnais aérien | 150 | 4 |

Dans [config.lua](Scripts/config.lua), décommente les réglages à modifier, puis redémarre le jeu. `progression` accepte `auto`, `milestones`, `palschema` et `free`. Le mode `free` ouvre tous les slots et conserve la règle des selles. `language` accepte `auto`, `fr` ou `en`. Les noms de touches sont ceux d’UE4SS. Chaque raccourci peut être désactivé avec `false`.

`allow_hybrid_mounts` autorise les rôles secondaires. À `false`, seul le rôle principal est autorisé. Les [profils de montures](https://paldb.cc/en/Mounts) peuvent être complétés avec `config.species`. Utilise le CharacterID interne du Pal, par exemple `config.species.MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }`. Le mod ne crée ni selle ni aptitude native.

## Sauvegarde et désinstallation

Les Pals restent dans la sauvegarde native. Le fichier `SmartUtility/state_store.json` mémorise uniquement les GUID d’assignation par monde et joueur. Il ne contient pas les données des Pals. Si le mod est toujours présent au prochain chargement, il tente de restaurer les Pals retrouvés dans la Palbox vers leurs slots vides et débloqués. Un miroir illisible ne sera pas écrasé.

Le menu d’équipe conserve les neuf cases dès qu’une case utilitaire est occupée ou illisible. Le mod vérifie que la liste correspond à l’équipe locale avant de séparer les Pals de combat et les Pals utilitaires à l’écran. Les cases sauvegardées restent intactes. Utilise la Palbox ou **Num 0** pour gérer tes Pals utilitaires.

1. Pour chaque monde concerné, range les outils et libère assez de places dans le sac ou les armes. Si les cases d’outils sont actives, retire-les avec **Ctrl+F5**. Sauvegarde, recharge et confirme les six cases natives avec **F6**. Libère une place en Palbox par Pal utilitaire occupé.
2. En monde ouvert, utilise **Ctrl + Alt + Num 0** ou le bouton d’évacuation du menu **Num 0**. Le mod revérifie les six cases natives, l’absence de journal d’outils, la Palbox et le rappel de la monture avant le premier échange. Attends la confirmation. En cas d’échec, garde le mod installé et contrôle l’équipe et la Palbox. Des Pals peuvent déjà avoir été rendus avant une erreur de réduction.
3. Vérifie chaque Pal rendu et les cinq Pals de combat, puis sauvegarde et quitte le jeu. Redémarre complètement Palworld entre deux mondes tant que le [passage par le titre](ROADMAP.md#essais-de-stabilisation-sur-copies) reste à valider. Ne rouvre pas un monde déjà évacué avec le mod actif.
4. Jeu fermé, retire `SmartUtility` de la liste des mods actifs. En mode jonction, détache les liens sans supprimer leurs cibles. Le compagnon peut rester installé pour conserver les objets achetés. Le retrait des objets personnalisés déjà possédés n’a pas été validé.

**Compatibilité** — BaseMonitor et PalDumper gardent leurs touches. PalWheel et InstantPalboxSearch restent indépendants. L’essai conjoint à quatre slots reste à faire. Avant de modifier `base_party_size` ou d’ajouter un mod de taille d’équipe comme More Pal Slots, fais un Safe-Shrink. Si la taille de combat détectée diffère de la configuration, les actions sont suspendues. Rétablis la configuration précédente, évacue, sauvegarde et quitte avant de changer de taille.

## Tests ciblés

```pwsh
python -m pip install pytest lupa
pytest -q tests
```

Le miroir utilise [json.lua v0.1.2](https://github.com/rxi/json.lua/tree/v0.1.2), distribué sous licence MIT avec le mod.

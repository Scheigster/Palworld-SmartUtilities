# Smart Utilities

Quatre emplacements dédiés dans l’équipe native de Palworld, en plus des Pals de combat. Les montures restent hors de la rotation de combat. Le planeur fonctionne avec le saut normal. Le mod ne simule aucun passif de poids ou de compagnon.

**Cible** — Palworld 1.1 sous Windows (Steam 27199634), UE4SS v4.0.0, solo ou joueur hôte en coop. Les clients distants et les serveurs dédiés ne sont pas pris en charge.

**État** — Sur une copie de sauvegarde en solo, les essais ont confirmé la création automatique des quatre cases d’outils, la restauration des quatre Pals utilitaires et l’évacuation des quatre Pals avec deux outils. Utilise une copie pour le premier essai.

**Dépendance obligatoire** — Installer [SLib](https://github.com/Scheigster/PalworldSLib) 1.6 ou ultérieure (1.x) à côté de Smart Utilities. Les essais sur Palworld 1.1 couvrent le solo. Le mode hôte reste à vérifier.

Smart Spheres affiche la touche de changement de sphère, l’icône recommandée et le taux de capture estimé sous la barre de vie du Pal sauvage. Pour un alpha, la suggestion rejoint la barre de boss en haut de l’écran. Si plusieurs jauges sont visibles, la priorité va au Pal éligible le plus proche du réticule. La suggestion disparaît quand tu équipes la sphère recommandée.

Smart Spheres fonctionne seul. Si [Sphere Pouch](https://github.com/Scheigster/PalworldSpherePouch) est actif, la suggestion inclut aussi le contenu de la sacoche équipée. Ne pas charger une sauvegarde de laboratoire sans ses modules et son build d’origine.

## Réglages en jeu

Installe [DarnMenu](https://www.nexusmods.com/palworld/mods/4245) et [DarnToasts and Panels](https://www.nexusmods.com/palworld/mods/4255) à côté de Smart Utilities dans les mods UE4SS. Ils sont recommandés. La page utilise les contrôles de DarnMenu 1.8.11. Ouvre **Échap → Darn Mod Options → Smart Utilities** puis valide avec **Apply**. Redémarre le jeu pour les touches, la progression et l’exclusion des bonus. Les autres réglages prennent effet en cours de partie, une fois le geste ou le transfert en cours terminé.

Les quatre cases d’outils sont disponibles dès le premier chargement. **Diagnostic** est facultatif. Active-le dans **Maintenance** et choisis un raccourci pour consigner la grille, la ressource visée et sa distance dans `UE4SS.log`. Pour afficher ce récapitulatif en jeu ainsi que les toasts de mise en main et de rangement des outils, règle `config.debug = true` dans [config.lua](Scripts/config.lua) avant de démarrer.

- Sans DarnMenu, le raccourci de diagnostic se règle avec `config.hotkeys.tool_report` dans [config.lua](Scripts/config.lua).
- Au premier démarrage avec DarnMenu, les réglages de jeu sont importés une fois dans `Mods/shared/SmartUtilities_user.lua`. Ce fichier reste prioritaire si tu retires DarnMenu. Jeu fermé, tu peux y mettre par exemple `mode_tool_report = "custom"` et `key_tool_report = { key = "D", modifiers = { "CONTROL", "SHIFT" } }`. Les paramètres techniques, dont la taille d’équipe et les profils d’espèces, restent dans `config.lua`.
- Hors debug, seule la demande de confirmation avant évacuation s’affiche en toast, même si DarnToasts est muet. Tous les toasts commencent par `[SmartUtilities]`. Les autres messages restent dans `UE4SS.log`. DarnToasts gère le style et la durée. Sans lui, Smart Utilities utilise son propre HUD. Les indications contextuelles restent près de la ressource.

### Pals utilitaires hors combat

Dans **Jeu**, quatre options sont activées par défaut, y compris sur un profil existant.

- **Bloquer les attaques en selle** désactive les trois attaques des montures utilitaires et masque leurs raccourcis à l’écran. Les commandes de vol et de descente restent visibles.
- **Imposer l’ordre pacifique** garde le Pal pacifique tant qu’il est sorti et bloque l’ordre d’attaque directe. Le dernier ordre choisi dans la roue est rétabli pour l’équipe au rappel.
- **Bloquer le travail des utilitaires** empêche les Pals des quatre cases utilitaires de prendre une tâche en base ou en exploration, même sur ordre direct. Active cette option et clique sur **Apply** pour interrompre une tâche en cours. Le Pal revient te suivre. Ses aptitudes restent intactes et les autres Pals peuvent toujours travailler.
- **Exclure les bonus utilitaires** filtre les passifs transmis au joueur et aux autres Pals, planeur compris. Les effets du Pal sur lui-même sont conservés. Redémarre après un changement de cette option.

Le déploiement inclut `Scripts/SmartUtilities/Combat.dll` pour la version Steam Windows 1.1 (build 27199634) vérifiée. Si la DLL manque, si l’exécutable diffère ou si les hooks échouent, une alerte apparaît. Seul l’ordre pacifique de la roue reste alors pris en charge. La validation en jeu couvre les attaques en selle et le changement d’ordre ; les effets des passifs restent à comparer.

## Outils dans l’inventaire

Le mod ajoute quatre cases vides après les six cases natives dès que l’inventaire est disponible. Les armes et les cases verrouillées restent en place. Tu peux y déposer tes outils immédiatement. Pour empêcher la création de nouvelles cases, règle `config.enable_tool_slots = false` dans [config.lua](Scripts/config.lua) avant de démarrer. Les cases déjà créées restent utilisables.

Dans le sac, fais un **clic droit** sur un outil pour le placer dans sa case dédiée. Si elle est occupée, l’ancien outil prend la place du nouveau dans le sac. Tu peux aussi glisser un outil du sac ou d’une case d’arme inactive vers la case correspondante. Un **clic gauche** sur un outil rangé le prend au curseur. Clique à nouveau sur sa case pour annuler.

Le **Plasma Multicutter** se range dans la case **Pioche** ou **Hache**. Un clic droit dans le sac remplace d’abord un Multicutter déjà rangé. Sinon, il choisit la première case libre, Pioche puis Hache. Si les deux sont occupées, il remplace la pioche. Le glisser-déposer permet de choisir la case et de ranger deux Multicutters.

Pour le retirer, glisse-le vers une case vide du sac ou une case d’arme vide, débloquée et inactive. Le clic droit sur la case dédiée choisit automatiquement une place, en priorité dans le sac.

| Alt gauche + chiffre | Outil | Ligne |
| --- | --- | --- |
| 1 | Grappin | Tête |
| 2 | Pioche | Corps |
| 3 | Hache | Bouclier |
| 4 | Canne à pêche | Planeur |

**Alt gauche + 2** commande toujours la case Pioche et **Alt gauche + 3** la case Hache. Si la case visée est vide, le raccourci ne sort aucun outil, même si un Multicutter occupe l’autre case.

Si **4** ouvre « Ordre au Pal », maintiens **Alt gauche** avant de presser **4** pour sortir ou ranger la canne. Le mod suspend la roue pendant l’appui sur Alt gauche. Dans l’inventaire, **R** masque les cases avec l’équipement tant que « Rangement Pratique Groupé » est ouvert.

Répète le raccourci pour reprendre l’objet précédent. **Changer d’arme**, par exemple à la molette, range automatiquement l’outil et conserve ta nouvelle sélection. Si la grille était pleine, l’objet déplacé retrouve sa case d’origine. Attends la fin du rangement avant de réorganiser la grille. Si tu as déjà remis l’outil dans le sac depuis une case prêtée vide, **Diagnostic** permet de vérifier où il se trouve.

Si la confirmation du rangement a été interrompue mais que l’outil est revenu dans sa case dédiée, réessaie le retrait par clic droit. Tu peux laisser le nouvel occupant de la case d’arme en place si elle était vide avant l’emprunt.

Le glisser-déposer depuis le sac et le retrait par clic droit ont été validés en jeu pour la pioche et la hache, ainsi qu’Alt gauche + 2 pour la pioche.

### Viser au grappin avec Alt

Place le grappin dans sa case dédiée. À pied ou en chute, maintiens **Alt gauche** pendant **350 ms** pour le sortir. Attends le réticule, puis fais un **clic gauche** pour lancer le grappin. Tu peux relâcher Alt dès le lancer. Le mod reprend l’objet précédent après la traction.

Relâche Alt sans cliquer pour annuler et ranger le grappin. **Alt gauche + 1** reste disponible pour le garder en main. Si tu le tenais déjà, le maintien contrôle uniquement la visée.

Règle **Maintien (ms)** ou désactive **Viser au maintien** dans DarnMenu.

### Sortir un outil en visant

À pied, approche-toi à moins de 5 m d’un arbre ou d’un gisement. Si l’outil est dans sa case dédiée, **[Alt] Sortir la hache** ou **[Alt] Sortir la pioche** apparaît près de la ressource. Tu peux bouger la caméra sans garder le réticule sur le tronc. Relâche **Alt gauche** pour équiper l’outil. Un nouvel appui sur la même ressource le garde en main.

Devant un arbre, une souche ou un gisement, **[Alt] Sortir le multicutter** est prioritaire sur la hache et la pioche, même à zéro de durabilité. Si tu en as rangé deux, le mod choisit celui de la case Pioche. Quand tu en tiens déjà un, le message disparaît et Alt le laisse en main.

Pour changer de cible, rapproche-toi de l’autre ressource et tourne ton personnage vers elle. **Approche-toi** indique que tu viens de dépasser les 5 m. Pour appeler ta monture, éloigne-toi ou tourne le dos à la ressource. **Diagnostic** affiche la distance, le nombre de ressources proches et la durée du suivi.

À pied ou en selle, vise un tonneau de récupération ou l’eau près d’une ombre de poisson. Le mod détecte ces cibles jusqu’à 25 m. Quand **[Alt] Sortir la canne** apparaît, un appui bref sur **Alt gauche** équipe la canne sans te faire descendre. Le lancer, la récupération à l’aimant et le mini-jeu restent manuels. La portée du lancer reste celle du jeu.

Pour désactiver à la fois la détection et l’affichage, désactive **Outils contextuels** dans DarnMenu. Les raccourcis manuels restent disponibles.

## Installation

Prévois Palworld **Steam Windows 1.1 (build 27199634)** avec **UE4SS v4.0.0** et Lua 5.4. Installe d’abord `Mods\SLib` sous UE4SS. Pour une installation manuelle, extrais le dossier `Mods` de l’archive principale dans `<Palworld>\Mods\NativeMods\UE4SS`. Vérifie la présence de `Mods\SmartUtilities\enabled.txt`, de `Scripts\main.lua` et de `Scripts\SmartUtilities\Combat.dll` dans le mod. L’archive facultative s’extrait au même endroit après installation de PalSchema.

### Depuis les sources

1. Ferme Palworld et copie le dossier `%LOCALAPPDATA%\Pal\Saved\SaveGames`.
2. Depuis la racine du dépôt, déploie SLib puis choisis une des trois commandes Smart Utilities sous PowerShell 7.

```pwsh
# Déployer la bibliothèque depuis le checkout voisin avant le mod
pwsh -NoProfile -File ..\PalworldSLib\Deploy-Mod.ps1

# Mod avec filtres natifs, progression par tours
pwsh -NoProfile -File .\Deploy-Mod.ps1 -PreserveConfig

# Mod avec le compagnon du Marchand de médailles, si PalSchema est installé
pwsh -NoProfile -File .\Deploy-Mod.ps1 -PalSchema -PreserveConfig

# Développement, avec jonctions NTFS vers les deux dossiers du dépôt
pwsh -NoProfile -File .\Deploy-Mod.ps1 -Link -PalSchema
```

Le déploiement, la compilation native et les tests utilisent le checkout voisin `PalworldSLib` ou le chemin `SLIB_ROOT`. Le script accepte `-PalworldDir` pour une installation personnalisée. Le dossier cible est `Mods\NativeMods\UE4SS\Mods\SmartUtilities`. Le compagnon va dans `Mods\NativeMods\UE4SS\Mods\PalSchema\mods\SmartUtilities`. Omettre `-PalSchema` laisse un compagnon existant en place.

En copie, `-PreserveConfig` conserve le fichier local. Les anciennes options du POC sont ignorées et les réglages absents prennent les valeurs par défaut. En mode `-Link`, la configuration active est celle du dépôt. Le script sauvegarde les anciennes copies dans un dossier `SmartUtilities-backup-*` à la racine du jeu.

### Mise à jour

Pour passer de Smart Utility à Smart Utilities, ferme Palworld et sauvegarde tes fichiers comme indiqué ci-dessous. Déplace ensuite l’ancien dossier `Mods/SmartUtility` hors de `Mods`. Installe la nouvelle version, puis migre les fichiers suivants avant de relancer le jeu.

- Dans `Mods/SmartUtilities`, recopie les fichiers `state_store.json*`, `tools-*.json*` et `pickaxe-*.json*` depuis l’ancien dossier, s’ils existent. Reprends tes réglages techniques dans le nouveau `Scripts/config.lua`.
- Dans `Mods/shared`, renomme `SmartUtility_user.lua*` et `SmartUtility_last.lua*` avec le préfixe `SmartUtilities`, y compris les sauvegardes. Si les deux versions d’un fichier existent, conserve celle qui contient tes réglages actifs.
- Avec DarnMenu, archive les anciens fichiers `DarnMenu_schema_SmartUtility.lua*` hors de `shared`. Retire uniquement l’entrée `SmartUtility` de `DarnMenu_schema_index.lua` et de `DarnToasts_consumers.lua` si elle existe. Pour garder les sections repliées, remplace le préfixe `Smart Utility|` par `Smart Utilities|` dans `DarnMenu_folds.lua`. Le nouveau schéma se crée au chargement du monde.
- Si tu utilises `mods.txt` ou `mods.json` pour activer le mod, remplace l’entrée `SmartUtility` par `SmartUtilities`. Si tu mets aussi à jour le compagnon PalSchema, déplace son ancien dossier `Mods/PalSchema/mods/SmartUtility` hors de `PalSchema/mods` avant d’installer le nouveau. Les identifiants des quatre objets restent identiques pour les sauvegardes existantes.

1. Ferme complètement Palworld. Sauvegarde `%LOCALAPPDATA%\Pal\Saved\SaveGames`, le dossier `Mods\SmartUtilities` et les fichiers `Mods\shared\SmartUtilities_*.lua*` de UE4SS. En mode jonction, copie aussi la configuration depuis sa cible.
2. Mets à jour ensemble les scripts et la DLL. Conserve les fichiers `state_store.json*`, `tools-*.json*` et les éventuels `pickaxe-*.json*` à côté de `Scripts`. Compare ton ancien `config.lua` aux valeurs par défaut. N’utilise pas le hot-reload UE4SS.
3. Avant de charger un monde existant, vérifie dans `UE4SS.log` le message `Loaded 4 utility slots` et l’absence d’erreur de configuration ou de taille d’équipe. Vérifie aussi `Native combat filters ready` pour les protections natives. Si le mod est désactivé ou si la taille est indisponible, corrige l’installation avant de charger. Essaie d’abord une copie du monde et contrôle les occupants après rechargement.

## Utilisation

### Dans le menu d’équipe

Ouvre **Pals dans l’équipe** avec **P** par défaut. Sous **Relâcher le Pal**, survole un portrait de la section **Pals utilitaires** pour voir le modèle 3D et la compétence partenaire. Clique pour ouvrir la fiche en lecture seule. Pour changer les affectations, ouvre la Palbox.

Dans les deux menus, le cadenas de favori apparaît en haut à droite du portrait. Une selle rouge en bas à gauche indique qu’il manque la selle de cette variante. Survole la selle pour afficher **Selle manquante**.

La barre verte indique les PV et le trait orange la satiété. Un portrait teinté de rouge avec une barre de PV vide signale un Pal K.O. L’anneau cyan indique la monture sortie. Le sac de nourriture alimente aussi les quatre Pals utilitaires, même quand ils sont rangés.

### Dans la Palbox

Sous **Préréglage d’équipe**, survole un Pal utilitaire pour afficher sa fiche à droite. Comme pour un Pal de l’équipe, la Palbox affiche ses raccourcis en bas à droite pour voir les compétences actives, déplacer le Pal, consulter les détails et changer son statut de favori.

Les cases **Terre**, **Eau**, **Air** et **Planeur** acceptent les gestes suivants.

- **Glisser-déposer** entre une case utilitaire et la Palbox ou les Pals de l’équipe, dans les deux sens. Les coins de la case utilitaire passent au vert si le dépôt est autorisé, au rouge s’il est refusé. Dépose le Pal sur une case vide pour le déplacer ou sur un autre Pal pour échanger leurs places, même si la Palbox est pleine. Chaque Pal qui rejoint une case utilitaire doit être compatible avec son rôle.
- **Clic gauche** sur une case débloquée pour afficher les Pals compatibles de toutes les pages. Survole une ligne pour voir la fiche du Pal à droite, puis clique pour le choisir. Recherche par nom, espèce ou identifiant interne sans perdre le classement. En cas d’alerte de récupération sous les portraits, vérifie les occupants et renvoie les Pals concernés avant de les réassigner. La croix rouge ou un second clic sur la case ferme le sélecteur et laisse la Palbox ouverte.
- **Déplacer** (clic droit par défaut) renvoie le Pal utilitaire en Palbox. Le renvoi reste possible si le rôle a été reverrouillé. Si la Palbox est pleine, le Pal reste en place.

Un portrait barré avec une grotte orange en bas à droite indique un Pal en expédition. Tu peux consulter sa fiche. Cliquer sur sa ligne laisse le sélecteur ouvert et conserve la recherche et la page.

Le sélecteur classe les montures par vitesse de sprint, ou de nage rapide pour **Eau**, puis par endurance. Il additionne les pourcentages des passifs de déplacement et d’endurance du Pal. En **Eau**, les passifs de nage s’y ajoutent. Par exemple, **Roi des vagues** seul fait passer une nage rapide de 900 à 1 350. Ces estimations excluent les effets temporaires et les compétences partenaires. Pour **Planeur**, le tri utilise la vitesse de vol plané au rang actuel, puis le rang de la compétence sur cinq.

Chaque jauge a une échelle fixe, commune à toutes les Palbox. Son maximum théorique combine le [meilleur score de base du rôle dans Palworld 1.1](https://paldb.cc/en/Mounts) et les meilleurs passifs compatibles avec cette statistique, jusqu’à quatre. Un tiret indique une valeur indisponible.

Si le tri change la case visée pendant un glissement, recommence le geste. Fermer la Palbox annule un échange encore en attente du rappel.

### Raccourcis hors de la Palbox

| Touche par défaut | Action |
| --- | --- |
| Alt gauche bref | Si une action d’outil est affichée, elle reste prioritaire. Sinon, rappeler la monture sortie, même après en être descendu. Sans monture sortie, appeler Eau en nage ou Terre au sol et dans les airs. |
| Alt gauche maintenu | Viser avec le grappin assigné ou déjà en main. Clic gauche pour lancer, relâchement sans clic pour annuler. |
| Alt gauche deux fois | Sans monture sortie, appeler Air au sol, dans les airs ou en nage. Commencer le second appui dans les 300 ms suivant le premier relâchement. |
| Alt gauche + 5, 6, 7 | Terre, Eau, Air. Répéter pour rappeler ou choisir une autre monture pour changer. |
| Ctrl + Maj + E, deux fois | Évacuer les outils et les Pals utilitaires avant désinstallation (Safe-Shrink) |

À droite du sélecteur de combat, les portraits des montures forment une colonne. Une touche indique Terre ou Eau quand tu nages. Deux touches identiques indiquent Air. Chaque portrait affiche les PV et prend un fond rouge si le Pal est K.O. Les badges restent dans la Palbox et le menu d’équipe. Les cases vides sont masquées. Si Terre ou Eau est vide, seul le double appui appelle Air.

Dès qu’une monture est sortie, son portrait entouré de cyan et la touche de rappel restent visibles en selle et après la descente. En selle, un appui bref hors cible de pêche te fait descendre et rappelle la monture. Pour changer directement de monture, utilise **Alt + 5**, **Alt + 6** ou **Alt + 7**.

**Smart Mount** se déclenche au relâchement d’**Alt gauche**. Maintenir la touche ne répète pas l’action. AltGr reste disponible. Dans DarnMenu, choisis Alt, Ctrl ou Maj gauche, ou **Autre** pour capturer une lettre, un chiffre ou une touche de fonction. Avec **Principale + touche**, les raccourcis suivent ce choix. Par exemple, si tu remplaces Alt par Ctrl, **Alt + 4** devient **Ctrl + 4**. En mode **Personnalisé**, choisis le raccourci complet, par exemple **Maj + R** ou **R** seul. Il reste identique si tu changes la touche principale. **Désactivé** supprime le raccourci direct.

Après avoir appliqué tes réglages, ferme puis rouvre **Darn Mod Options**. La mention **Conflit** apparaît uniquement dans le menu, une fois par raccourci concerné. Si la touche est utilisée par Palworld, le menu indique l’action correspondante et te laisse le choix. Si deux actions Smart Utilities ont le même raccourci, change l’une des deux puis applique à nouveau. Les derniers réglages valides restent actifs jusqu’à la correction.

La migration remplace les anciennes touches par défaut du pavé numérique et retire Alt + F. Les autres choix personnalisés ou désactivés sont conservés. Les affectations se font exclusivement dans la Palbox.

La selle de la variante exacte est exigée par défaut pour les montures. Le planeur ne nécessite pas de gants. Un Pal K.O. ne peut pas être invoqué. Si la monte automatique échoue, utilise F près du Pal. Les raccourcis sont bloqués dans les menus, le chat et la Palbox. En Arène, les utilitaires sont rappelés et les raccourcis bloqués par défaut.

## Progression et configuration

Une nouvelle installation utilise **Auto**. Si ton ancienne configuration forçait le déblocage, elle est importée en **Libre**. Avant de revenir à une progression qui reverrouille des cases, renvoie leurs Pals en Palbox. Le mode Libre conserve les règles de selle.

Le mode `auto` utilise le [compagnon PalSchema](PalSchema/SmartUtilities/) si ses quatre objets existent dans le jeu. Le [Marchand de médailles](https://paldb.cc/en/Medal_Merchant) les vend uniquement en Dog Coins. Le pack [ajoute les offres au stock](https://okaetsu.github.io/PalSchema/docs/dev/types/arrayproperty) sans modifier les autres articles ni la monnaie. Sans compagnon, le nombre de boss de tour distincts vaincus débloque les slots dans cet ordre, quelles que soient les tours choisies.

| Slot | Objet clé | Dog Coins | Boss de tour |
| --- | --- | ---: | ---: |
| Terre | Harnais terrestre | 50 | 1 |
| Planeur | Étui planeur | 75 | 2 |
| Eau | Harnais aquatique | 100 | 3 |
| Air | Harnais aérien | 150 | 4 |

Sans fichier utilisateur DarnMenu, modifie [config.lua](Scripts/config.lua) puis redémarre le jeu. `progression` accepte `auto`, `milestones`, `palschema` et `free`. Le mode `free` ouvre tous les slots et conserve la règle des selles. `language` accepte `auto`, `fr` ou `en`. Les noms de touches sont ceux d’UE4SS. Chaque raccourci peut être désactivé avec `false`.

`allow_hybrid_mounts` autorise les rôles secondaires. Par exemple, une monture volante capable de marcher peut aussi occuper la case Terre. À `false`, seul le rôle principal est autorisé. Les [profils de montures](https://paldb.cc/en/Mounts) peuvent être complétés avec `config.species`. Utilise le CharacterID interne du Pal, par exemple `config.species.MyPal = { primary = "flying_mount", walk = true, saddle = "SkillUnlock_MyPal" }`. Le mod ne crée ni selle ni aptitude native.

Conserve `base_party_size = 5` pour la cible standard. La limite technique de 1 à 251 empêche de dépasser 255 emplacements après extension. Elle ne garantit aucune compatibilité avec les autres tailles. Une valeur invalide désactive le mod au démarrage. Les traces détaillées sont désactivées par défaut. Pour reproduire un problème, active temporairement `config.debug = true` et redémarre le jeu.

## Sauvegarde et désinstallation

Les Pals restent dans la sauvegarde native. Le fichier `SmartUtilities/state_store.json` mémorise les identifiants des Pals et l’état de l’évacuation par monde et joueur. Au chargement, le mod peut restaurer les Pals depuis la Palbox vers leurs cases vides et débloquées. Après une évacuation réussie, le marqueur `evacuated` empêche la restauration et la création de nouvelles cases. Un miroir illisible reste intact.

Les journaux JSON sont limités à 1 Mio chacun. Si un fichier est illisible ou trop volumineux, conserve-le avec sa copie `.bak` et `UE4SS.log`, puis interromps les transferts. En cas de restauration incomplète de l’inventaire, quitte sans sauvegarder si possible et repars d’une copie intacte.

Le menu d’équipe conserve les neuf cases dès qu’une case utilitaire est occupée ou illisible. Le mod vérifie que la liste correspond à l’équipe locale avant de séparer les Pals de combat et les Pals utilitaires à l’écran. Les cases sauvegardées restent intactes. Utilise la Palbox pour gérer tes Pals utilitaires.

1. Pour chaque monde et personnage concerné, libère une place par outil dans le sac ou les cases d’arme débloquées et inactives, et une place en Palbox par Pal utilitaire. Descends de ta monture si tu as des outils à rendre.
2. Hors menu, appuie sur **Ctrl + Maj + E**. À la demande de confirmation, relâche puis répète dans les **5 secondes**. Un menu ou un changement de session annule la demande. Le mod vérifie la place disponible, range l’outil en main, rend les outils et rétablit les six cases natives. Il revérifie ensuite la Palbox, rappelle la monture, rend les Pals et ramène l’équipe à cinq. Vérifie le résultat dans `UE4SS.log`.
3. Vérifie les outils, chaque Pal rendu et les cinq Pals de combat. En cas d’échec, certains retours peuvent avoir abouti. Garde le mod installé, vérifie les inventaires et corrige le problème avant de répéter la commande. Après confirmation, sauvegarde et quitte le jeu. Si le miroir est indisponible, le mod ne peut pas mémoriser l’évacuation au prochain lancement. Redémarre complètement Palworld entre deux mondes tant que le passage par le titre reste à valider.
4. Jeu fermé, retire `SmartUtilities` de la liste des mods actifs. En mode jonction, détache les liens sans supprimer leurs cibles. Le compagnon peut rester installé pour conserver les objets achetés. Le retrait des objets personnalisés déjà possédés n’a pas été validé.

**Compatibilité** — BaseMonitor et PalDumper gardent leurs touches. PalWheel et InstantPalboxSearch restent indépendants. L’essai conjoint à quatre slots reste à faire. Avant de modifier `base_party_size` ou d’ajouter un mod de taille d’équipe comme More Pal Slots, fais un Safe-Shrink. Si la taille de combat détectée diffère de la configuration, les actions sont suspendues. Rétablis la configuration précédente, évacue, sauvegarde et quitte avant de changer de taille.

## Publication

Titre des pages Nexus Mods et Steam Workshop **Smart Utilities - Mounts, Tools & Capture**.

## Tests ciblés

```pwsh
python -m pip install pytest lupa
pytest -q tests
```

Les numéros de Palworld et d’UE4SS désignent les prérequis. Identifie une version de test de Smart Utilities par son commit Git.

Le miroir utilise [json.lua v0.1.2](https://github.com/rxi/json.lua/tree/v0.1.2), distribué sous licence MIT avec le mod.

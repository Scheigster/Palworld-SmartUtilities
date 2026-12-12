local strings = {
    title = { "Slots utilitaires", "Utility slots" },
    ground_mount = { "Terre", "Ground" },
    water_mount = { "Eau", "Water" },
    flying_mount = { "Air", "Air" },
    glider = { "Planeur", "Glider" },
    towers = { "Boss de tour vaincus  %d / %d", "Tower bosses defeated  %d / %d" },
    coins = { "Marchand de médailles  ·  %d Dog Coins", "Medal Merchant  ·  %d Dog Coins" },
    unlocked = { "Slot débloqué  ·  %s", "Slot unlocked  ·  %s" },
    empty = { "Aucun Pal assigné", "No Pal assigned" },
    locked = { "Slot verrouillé", "Locked slot" },
    saddle = { "Selle manquante", "Missing saddle" },
    gear = { "Selle disponible", "Saddle available" },
    ko = { "Pal K.O.", "Pal knocked out" },
    level = { "Niv. %d", "Lv. %d" },
    arena = { "Indisponible en Arène", "Unavailable in the Arena" },
    incompatible = { "Rôle incompatible", "Incompatible role" },
    duplicate = { "Ce Pal est déjà dans l’équipe.", "This Pal is already in your party." },
    invalid = { "Données indisponibles. Réessaie dans un instant.", "Data unavailable. Try again shortly." },
    failed = { "Échange non confirmé. Vérifie l’équipe et la Palbox.", "Swap unconfirmed. Check your party and Palbox." },
    full = { "Libère %d place(s) dans la Palbox.", "Free %d slot(s) in your Palbox." },
    conflict = { "Taille d’équipe incompatible. Vérifie base_party_size et More Pal Slots.", "Party size conflict. Check base_party_size and More Pal Slots." },
    recovery = { "Slots non reconnus. Vérifie les Pals ou évacue-les avant de quitter.", "Unrecognized slots. Review or evacuate these Pals before quitting." },
    mirror = { "Miroir JSON indisponible. Restauration automatique suspendue.", "JSON mirror unavailable. Auto-restore suspended." },
    restored = { "Assignations restaurées depuis la Palbox.", "Assignments restored from the Palbox." },
    updated = { "Assignation mise à jour.", "Assignment updated." },
    shrink = { "Évacuer tous les slots utilitaires vers la Palbox", "Move all utility Pals to the Palbox" },
    safe = { "Évacuation terminée. Sauvegarde et quitte avant de désinstaller.", "Evacuation complete. Save and quit before uninstalling." },
    safe_no_mirror = { "Évacuation terminée sans miroir JSON. Sauvegarde et quitte.", "Evacuated without a JSON mirror. Save and quit." },
    paused = { "Slots évacués jusqu’au prochain chargement.", "Slots evacuated until the next load." },
    assign = { "Assigner", "Assign" },
    replace = { "Remplacer", "Replace" },
    return_pal = { "Renvoyer", "Return" },
    close = { "Fermer", "Close" },
    search = { "Recherche par nom ou espèce", "Search by name or species" },
    choose = { "Choisis un slot à gauche.", "Choose a slot on the left." },
    box_title = { "Pals utilitaires", "Utility Pals" },
    box_pick = { "Clique sur le + d’un Pal", "Click a Pal’s + button" },
    box_none = { "Aucun Pal compatible ici", "No matches here" },
    box_wait = { "Échange en cours…", "Swapping…" },
    none = { "Aucun Pal compatible trouvé.", "No matching Pals found." },
    select = { "Choisir", "Select" },
    box = { "Palbox", "Palbox" },
    no_progress = { "Progression des tours indisponible", "Tower records unavailable" },
    summon_failed = { "Invocation refusée.", "Summon refused." },
}

local i18n = {}
function i18n.t(lang, key, ...)
    local row = strings[key]
    if not row then return key end
    return string.format(row[lang == "fr" and 1 or 2], ...)
end

return i18n

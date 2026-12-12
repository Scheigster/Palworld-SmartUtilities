-- UE4SS v4.0.0 runtime adapter for PalworldUtilitySlots PoC (Palworld 1.0.5).
-- Isolates all Unreal Engine reflection, hooks, and container calls behind defensive pcall + IsValid guards.

local logic = require("UtilitySlots.poc_logic")

local adapter = {}

local stashed_utility_slots = nil
local stashed_owner_class = nil

local function safe(fn)
    local ok, res = pcall(fn)
    if ok then
        return res
    end
    return nil
end

local function safe_call(fn)
    local ok, res = pcall(fn)
    return ok, res
end

local function is_valid(obj)
    if not obj then
        return false
    end
    local ok, valid = pcall(function()
        return obj:IsValid()
    end)
    return ok and valid == true
end

local function unwrap(value)
    if value == nil then
        return nil
    end
    local ok, inner = pcall(function()
        return value:get()
    end)
    if ok and inner ~= nil then
        return inner
    end
    return value
end

local function to_text(value)
    if value == nil then
        return ""
    end
    if type(value) == "string" then
        return value
    end
    local ok, s = pcall(function()
        return value:ToString()
    end)
    if ok and type(s) == "string" then
        return s
    end
    return tostring(value)
end

local function guid_to_string(guid)
    if not guid then
        return nil
    end
    local target = guid
    local nested = safe(function() return guid.ID end)
    if nested ~= nil then
        target = nested
    end
    local a = safe(function() return target.A end)
    local b = safe(function() return target.B end)
    local c = safe(function() return target.C end)
    local d = safe(function() return target.D end)
    if a == nil or b == nil or c == nil or d == nil then
        return nil
    end
    return string.format("%s-%s-%s-%s", tostring(a), tostring(b), tostring(c), tostring(d))
end

local function class_name_of(obj)
    if not is_valid(obj) then
        return "<invalid>"
    end
    local cls = safe(function() return obj:GetClass() end)
    if is_valid(cls) then
        return to_text(safe(function() return cls:GetFName() end))
    end
    return "<unknown>"
end

local function prop_type_name(prop)
    local cls = safe(function() return prop:GetClass() end)
    if is_valid(cls) then
        local cname = to_text(safe(function() return cls:GetFName() end))
        if cname ~= "" then
            return cname
        end
    end
    return tostring(safe(function() return prop:type() end) or "?")
end

local function format_function_signature(u_func)
    local fname = to_text(safe(function() return u_func:GetFName() end))
    local params = {}
    pcall(function()
        u_func:ForEachProperty(function(prop)
            local pname = to_text(safe(function() return prop:GetFName() end))
            params[#params + 1] = string.format("%s:%s", pname, prop_type_name(prop))
        end)
    end)
    return string.format("%s(%s)", fname, table.concat(params, ", "))
end

local STOP_SUPER_CLASSES = {
    Object = true,
    Actor = true,
    ActorComponent = true,
    SceneComponent = true,
    Controller = true,
    PlayerController = true,
    PlayerState = true,
    Pawn = true,
    Character = true,
}

local function inspect_uclass(uclass, filter_pattern)
    local lines = {}
    if not is_valid(uclass) then
        lines[#lines + 1] = "<class not found>"
        return lines
    end

    local cur = uclass
    local depth = 0
    while is_valid(cur) and depth < 8 do
        local cname = to_text(safe(function() return cur:GetFName() end))
        if STOP_SUPER_CLASSES[cname] then
            lines[#lines + 1] = string.format("[stopped at base class: %s]", cname)
            break
        end

        local props = {}
        pcall(function()
            cur:ForEachProperty(function(prop)
                local pname = to_text(safe(function() return prop:GetFName() end))
                if not filter_pattern or pname:lower():find(filter_pattern, 1, true) then
                    props[#props + 1] = string.format("  prop %s : %s", pname, prop_type_name(prop))
                end
            end)
        end)
        table.sort(props)

        local funcs = {}
        pcall(function()
            cur:ForEachFunction(function(fn)
                local fname = to_text(safe(function() return fn:GetFName() end))
                if not filter_pattern or fname:lower():find(filter_pattern, 1, true) then
                    funcs[#funcs + 1] = "  fn   " .. format_function_signature(fn)
                end
            end)
        end)
        table.sort(funcs)

        lines[#lines + 1] = string.format("-- Layer %d: %s (%d props, %d funcs) --", depth, cname, #props, #funcs)
        for _, p in ipairs(props) do
            lines[#lines + 1] = p
        end
        for _, f in ipairs(funcs) do
            lines[#lines + 1] = f
        end

        cur = safe(function() return cur:GetSuperStruct() end)
        depth = depth + 1
    end

    return lines
end

function adapter.get_context()
    local pc = safe(function() return FindFirstOf("PalPlayerController") end)
    if not is_valid(pc) then
        return nil, "PalPlayerController introuvable (monde non chargé ?)"
    end

    local player_state = safe(function() return pc.PlayerState end)
    if not is_valid(player_state) then
        return nil, "PlayerState introuvable"
    end

    local pawn = safe(function() return pc.Pawn end)
        or safe(function() return pc:K2_GetPawn() end)

    local holder = safe(function() return pc.BP_OtomoPalHolderComponent end)
        or safe(function() return player_state:GetOtomoHolderComponent() end)
        or safe(function() return pc:GetOtomoHolderComponent() end)
        or safe(function() return player_state.OtomoHolderComponent end)
    if not is_valid(holder) and is_valid(pawn) then
        local hcls = safe(function() return StaticFindObject("/Script/Pal.PalOtomoHolderComponentBase") end)
        if is_valid(hcls) then
            holder = safe(function() return pawn:GetComponentByClass(hcls) end)
        end
    end
    if not is_valid(holder) then
        holder = safe(function() return FindFirstOf("BP_OtomoPalHolderComponent_C") end)
            or safe(function() return FindFirstOf("PalOtomoHolderComponentBase") end)
    end

    local otomo_container = nil
    if is_valid(holder) then
        otomo_container = safe(function() return holder:GetCharacterContainer() end)
            or safe(function() return holder.CharacterContainer end)
            or safe(function() return holder.TargetContainer end)
    end

    local storage = safe(function() return player_state:GetPalStorage() end)
        or safe(function() return player_state.PalStorage end)
    local palbox_container = is_valid(storage) and (
        safe(function() return storage.TargetContainer end)
        or safe(function() return storage:GetCharacterContainer() end)
    ) or nil

    local inv_data = safe(function() return player_state:GetInventoryData() end)
        or safe(function() return player_state.InventoryData end)
        or safe(function() return FindFirstOf("PalPlayerInventoryData") end)

    local glider_comp = nil
    local rider_comp = nil
    if is_valid(pawn) then
        local gcls = safe(function() return StaticFindObject("/Script/Pal.PalGliderComponent") end)
        if is_valid(gcls) then
            glider_comp = safe(function() return pawn:GetComponentByClass(gcls) end)
        end
        local rcls = safe(function() return StaticFindObject("/Script/Pal.PalRiderComponent") end)
        if is_valid(rcls) then
            rider_comp = safe(function() return pawn:GetComponentByClass(rcls) end)
        end
    end
    if not is_valid(glider_comp) then
        glider_comp = safe(function() return FindFirstOf("PalGliderComponent") end)
    end
    if not is_valid(rider_comp) then
        rider_comp = safe(function() return FindFirstOf("PalRiderComponent") end)
    end

    local net_container = safe(function() return pc:GetTransmitter():GetCharacterContainer() end)
        or safe(function() return FindFirstOf("PalNetworkCharacterContainerComponent") end)
    local container_mgr = safe(function() return FindFirstOf("PalCharacterContainerManager") end)
    local game_setting = safe(function() return FindFirstOf("PalGameSetting") end)

    return {
        pc = pc,
        player_state = player_state,
        pawn = pawn,
        holder = holder,
        otomo_container = otomo_container,
        storage = storage,
        palbox_container = palbox_container,
        inv_data = inv_data,
        glider_comp = glider_comp,
        rider_comp = rider_comp,
        net_container = net_container,
        container_mgr = container_mgr,
        game_setting = game_setting,
    }
end

function adapter.is_in_arena()
    local arena_sub = safe(function() return FindFirstOf("BP_PalArenaWorldSubsystem_C") end)
        or safe(function() return FindFirstOf("PalArenaWorldSubsystem") end)
    if not is_valid(arena_sub) then
        return false
    end
    local seq = safe(function() return arena_sub:GetLocalPlayerSequencer() end)
    if not is_valid(seq) then
        return false
    end
    local cur = safe(function() return seq:GetCurrentSequence() end)
        or safe(function() return seq.CurrentSequence end)
    if not is_valid(cur) then
        return false
    end
    local full = safe(function() return cur:GetFullName() end) or ""
    return full:find("BP_ArenaSequence_InBattle_C", 1, true) ~= nil
end

local function read_slot_entry(slot, idx)
    if not is_valid(slot) then
        return nil
    end
    if safe(function() return slot:IsEmpty() == true end) then
        return nil
    end
    local handle = safe(function() return slot:GetHandle() end)
    if not is_valid(handle) then
        return nil
    end
    local param = safe(function() return handle:TryGetIndividualParameter() end)
    if not is_valid(param) then
        return nil
    end
    local save_param = safe(function() return param.SaveParameter end)
    local species_id = save_param and to_text(safe(function() return save_param.CharacterID end)) or ""
    local nickname = save_param and to_text(safe(function() return save_param.NickName end)) or ""
    local level = (save_param and tonumber(safe(function() return save_param.Level end)))
        or tonumber(safe(function() return param:GetLevel() end))
        or 0
    local id_struct = safe(function() return handle:GetIndividualID() end)
        or safe(function() return param.IndividualId end)
    local stable_id = guid_to_string(id_struct and (safe(function() return id_struct.InstanceId end) or id_struct) or nil)
    local display_name = (nickname ~= "" and nickname) or species_id

    return {
        slot_index = idx,
        slot = slot,
        handle = handle,
        species_id = species_id,
        display_name = display_name,
        level = level,
        role = logic.classify_species(species_id),
        stable_id = stable_id or "",
    }
end

function adapter.read_container_entries(container)
    local entries = {}
    local occupied = {}
    if not is_valid(container) then
        return entries, occupied, 0
    end
    local count = tonumber(safe(function() return container:Num() end)) or 0
    for idx = 0, count - 1 do
        local slot = safe(function() return container:Get(idx) end)
        local entry = read_slot_entry(slot, idx)
        if entry then
            entries[#entries + 1] = entry
            occupied[idx] = true
        end
    end
    return entries, occupied, count
end

function adapter.read_max_weight(ctx)
    if not ctx or not is_valid(ctx.inv_data) then
        return nil, nil
    end
    local max_w = tonumber(safe(function() return ctx.inv_data:GetMaxItemWeight() end))
        or tonumber(safe(function() return ctx.inv_data.MaxInventoryWeight end))
    local passive_buff = tonumber(safe(function() return ctx.inv_data.PassiveBuffedMaxWeight end))
    return max_w, passive_buff
end

function adapter.read_glider_state(ctx)
    if not ctx or not is_valid(ctx.glider_comp) then
        return {
            has_glider_pal = nil,
            current_glider_pal_id = "<none>",
            all_glider_pal_names = {},
        }
    end
    local has_pal = safe(function() return ctx.glider_comp:HasGliderPal() == true end)
    local cur_id = to_text(safe(function() return ctx.glider_comp.CurrentGliderPalID end))
    local names = {}
    local raw_names = safe(function() return ctx.glider_comp:GetAllGliderPalNames() end)
    if raw_names then
        pcall(function()
            raw_names:ForEach(function(_, elem)
                local v = to_text(unwrap(elem))
                if v ~= "" and v ~= "None" then
                    names[#names + 1] = v
                end
            end)
        end)
    end
    local handle_species = "<none>"
    local g_handle = safe(function() return ctx.glider_comp:TryGetGliderIndividualHandleFromOtomoHolder() end)
    if is_valid(g_handle) then
        local g_param = safe(function() return g_handle:TryGetIndividualParameter() end)
        local g_save = is_valid(g_param) and safe(function() return g_param.SaveParameter end) or nil
        local sid = g_save and to_text(safe(function() return g_save.CharacterID end)) or ""
        handle_species = (sid ~= "" and sid) or "<valid-handle>"
    end
    return {
        has_glider_pal = has_pal,
        current_glider_pal_id = (cur_id ~= "" and cur_id) or "<none>",
        holder_glider_species = handle_species,
        all_glider_pal_names = names,
    }
end

function adapter.run_probe(cfg)
    local ctx, err = adapter.get_context()
    if not ctx then
        return nil, err
    end

    local sections = {}

    local otomo_entries, _, otomo_num = adapter.read_container_entries(ctx.otomo_container)
    local palbox_entries, _, palbox_num = adapter.read_container_entries(ctx.palbox_container)
    local max_otomo_num = is_valid(ctx.holder) and safe(function() return ctx.holder:GetMaxOtomoNum() end) or nil
    local selected_id = is_valid(ctx.holder) and safe(function() return ctx.holder:GetSelectedOtomoID() end) or nil
    local max_weight, passive_weight_buff = adapter.read_max_weight(ctx)
    local glider_state = adapter.read_glider_state(ctx)

    local otomo_cid = is_valid(ctx.otomo_container) and guid_to_string(
        safe(function() return ctx.otomo_container:GetId() end)
        or safe(function() return ctx.otomo_container.ID end)
    ) or "<none>"
    local palbox_cid = is_valid(ctx.palbox_container) and guid_to_string(
        safe(function() return ctx.palbox_container:GetId() end)
        or safe(function() return ctx.palbox_container.ID end)
    ) or "<none>"
    local gs_otomo_slot_num = is_valid(ctx.game_setting) and safe(function() return ctx.game_setting.OtomoSlotNum end) or nil

    local runtime_lines = {
        "PlayerController     : " .. class_name_of(ctx.pc),
        "Pawn                 : " .. class_name_of(ctx.pawn),
        "OtomoHolder          : " .. class_name_of(ctx.holder),
        "Otomo GetMaxOtomoNum : " .. tostring(max_otomo_num),
        "GameSetting.OtomoSlotNum : " .. tostring(gs_otomo_slot_num),
        "Otomo Container:Num(): " .. tostring(otomo_num) .. " (occupied=" .. tostring(#otomo_entries) .. ")",
        "Otomo Container ID   : " .. tostring(otomo_cid),
        "SelectedOtomoID      : " .. tostring(selected_id),
        "PalStorage           : " .. class_name_of(ctx.storage),
        "Palbox Container:Num : " .. tostring(palbox_num) .. " (occupied=" .. tostring(#palbox_entries) .. ")",
        "Palbox Container ID  : " .. tostring(palbox_cid),
        "Inventory MaxWeight  : " .. tostring(max_weight) .. " (PassiveBuff=" .. tostring(passive_weight_buff) .. ")",
        "GliderComponent      : " .. class_name_of(ctx.glider_comp)
            .. " | HasGliderPal=" .. tostring(glider_state.has_glider_pal)
            .. " | Current=" .. tostring(glider_state.current_glider_pal_id)
            .. " | All=[" .. table.concat(glider_state.all_glider_pal_names, ", ") .. "]",
        "RiderComponent       : " .. class_name_of(ctx.rider_comp),
        "NetContainerComp     : " .. class_name_of(ctx.net_container),
        "ContainerManager     : " .. class_name_of(ctx.container_mgr),
        "GameSetting          : " .. class_name_of(ctx.game_setting),
    }
    sections[#sections + 1] = { title = "RUNTIME SNAPSHOT", lines = runtime_lines }

    local party_lines = {}
    for _, e in ipairs(otomo_entries) do
        party_lines[#party_lines + 1] = string.format(
            "  [%d] %s (%s, lv.%d, role=%s, id=%s)",
            e.slot_index, e.display_name, e.species_id, e.level, e.role, e.stable_id
        )
    end
    if #party_lines == 0 then
        party_lines[1] = "  <empty>"
    end
    sections[#sections + 1] = { title = "CURRENT OTOMO SLOTS", lines = party_lines }

    local mount_cand, passive_cand = logic.pick_poc_candidates(palbox_entries, {
        preferred_mount = cfg and cfg.preferred_mount_species or nil,
        preferred_passive = cfg and cfg.preferred_passive_species or nil,
        prefer_carry_weight = cfg and cfg.poc_prefer_carry_weight == true,
        prefer_follower = cfg and cfg.poc_prefer_follower == true,
    })
    local _, carry_cand = logic.pick_poc_candidates(palbox_entries, {
        preferred_mount = cfg and cfg.preferred_mount_species or nil,
        prefer_carry_weight = true,
    })
    local _, follower_cand = logic.pick_poc_candidates(palbox_entries, {
        preferred_mount = cfg and cfg.preferred_mount_species or nil,
        prefer_follower = true,
    })
    local cand_lines = {
        mount_cand and string.format(
            "  Slot 5 (mount)        <- Palbox[%d] %s (%s, lv.%d, role=%s)",
            mount_cand.slot_index, mount_cand.display_name, mount_cand.species_id, mount_cand.level, mount_cand.role
        ) or "  Slot 5 (mount)        <- <aucun Pal trouvé en Palbox>",
        passive_cand and string.format(
            "  Slot 6 (passive)      <- Palbox[%d] %s (%s, lv.%d, role=%s)",
            passive_cand.slot_index, passive_cand.display_name, passive_cand.species_id, passive_cand.level, passive_cand.role
        ) or "  Slot 6 (passive)      <- <aucun second Pal trouvé en Palbox>",
        carry_cand and string.format(
            "  Best carry_weight     <- Palbox[%d] %s (%s, lv.%d, role=%s)",
            carry_cand.slot_index, carry_cand.display_name, carry_cand.species_id, carry_cand.level, carry_cand.role
        ) or "  Best carry_weight     <- <aucun Pal carry_weight en Palbox>",
        follower_cand and string.format(
            "  Best follower         <- Palbox[%d] %s (%s, lv.%d, role=%s)",
            follower_cand.slot_index, follower_cand.display_name, follower_cand.species_id, follower_cand.level, follower_cand.role
        ) or "  Best follower         <- <aucun compagnon à collier en Palbox>",
    }
    sections[#sections + 1] = { title = "AUTO-SELECTED POC CANDIDATES FROM PALBOX", lines = cand_lines }

    -- Diagnostic snapshot of SlotArray and every Otomo slot (including actor & validity)
    local diag_lines = {}
    local slot_array = is_valid(ctx.otomo_container) and safe(function() return ctx.otomo_container.SlotArray end) or nil
    if slot_array then
        local arr_num = safe(function() return slot_array:GetArrayNum() end)
        local arr_max = safe(function() return slot_array:GetArrayMax() end)
        local has_remove = safe(function() return type(slot_array.Remove) == "function" end)
        local has_pop = safe(function() return type(slot_array.Pop) == "function" end)
        local has_setnum = safe(function() return type(slot_array.SetNum) == "function" end)
        diag_lines[#diag_lines + 1] = string.format(
            "SlotArray: Num=%s Max=%s | methods: Remove=%s Pop=%s SetNum=%s",
            tostring(arr_num), tostring(arr_max), tostring(has_remove), tostring(has_pop), tostring(has_setnum)
        )
    else
        diag_lines[#diag_lines + 1] = "SlotArray: <unavailable>"
    end
    local spawned_id = is_valid(ctx.holder) and safe(function() return ctx.holder:GetSpawnedOtomoID() end) or nil
    local otomo_count = is_valid(ctx.holder) and safe(function() return ctx.holder:GetOtomoCount() end) or nil
    local is_all_empty = is_valid(ctx.holder) and safe(function() return ctx.holder:IsALLEmpty() end) or nil
    diag_lines[#diag_lines + 1] = string.format(
        "Holder: GetOtomoCount=%s IsALLEmpty=%s GetSpawnedOtomoID=%s IsRiding=%s",
        tostring(otomo_count), tostring(is_all_empty), tostring(spawned_id),
        tostring(is_valid(ctx.rider_comp) and safe(function() return ctx.rider_comp:IsRiding() end) or nil)
    )
    for idx = 0, otomo_num - 1 do
        local s = safe(function() return ctx.otomo_container:Get(idx) end)
        local s_valid = is_valid(s)
        local s_idx = s_valid and safe(function() return s:GetSlotIndex() end) or nil
        local s_empty = s_valid and safe(function() return s:IsEmpty() end) or nil
        local entry = s_valid and read_slot_entry(s, idx) or nil
        local actor = is_valid(ctx.holder) and safe(function() return ctx.holder:TryGetOtomoActorBySlotIndex(idx) end) or nil
        diag_lines[#diag_lines + 1] = string.format(
            "  Slot[%d]: valid=%s slotIdx=%s empty=%s pal=%s actor=%s",
            idx, tostring(s_valid), tostring(s_idx), tostring(s_empty),
            entry and entry.species_id or "<none>",
            is_valid(actor) and class_name_of(actor) or "<none>"
        )
    end
    sections[#sections + 1] = { title = "OTOMO SLOT DIAGNOSTICS", lines = diag_lines }

    -- Inspect relevant UClasses (exact Palworld 1.0.5 signatures for resize, swap, glider, ride)
    local sample_slot = is_valid(ctx.otomo_container) and safe(function() return ctx.otomo_container:Get(0) end) or nil
    local party_list_widget = nil
    local matched_ui_classes = {}
    local seen_ui = {}
    local all_widgets = safe(function() return FindAllOf("PalUserWidget") end)
    if all_widgets then
        for _, w in ipairs(all_widgets) do
            if is_valid(w) then
                local cname = class_name_of(w)
                local lower = cname:lower()
                if not seen_ui[cname] and (
                    lower:find("pallist", 1, true)
                    or lower:find("otomo", 1, true)
                    or lower:find("mainmenu", 1, true)
                    or lower:find("ingamemenu_pal", 1, true)
                    or lower:find("storage", 1, true)
                    or lower:find("palbox", 1, true)
                ) then
                    seen_ui[cname] = true
                    matched_ui_classes[#matched_ui_classes + 1] = cname
                    if not party_list_widget and (lower:find("pallist", 1, true) or lower:find("ingamemenu_pal", 1, true)) then
                        party_list_widget = w
                    end
                end
            end
        end
    end
    table.sort(matched_ui_classes)
    sections[#sections + 1] = {
        title = "LOADED PARTY / OTOMO UI WIDGETS",
        lines = (#matched_ui_classes > 0) and matched_ui_classes or { "<none found — open Tab -> Party once before Num1>" },
    }

    local inspect_targets = {
        { label = "OtomoHolder", obj = ctx.holder, filter = nil },
        { label = "PalIndividualCharacterContainer", obj = ctx.otomo_container, filter = nil },
        { label = "PalIndividualCharacterSlot", obj = sample_slot, filter = nil },
        { label = "PalNetworkCharacterContainerComponent", obj = ctx.net_container, filter = nil },
        { label = "PalCharacterContainerManager", obj = ctx.container_mgr, filter = nil },
        { label = "PalGliderComponent", obj = ctx.glider_comp, filter = nil },
        { label = "PalRiderComponent", obj = ctx.rider_comp, filter = nil },
        { label = "PartyListWidget (if loaded)", obj = party_list_widget, filter = nil },
        { label = "PalPlayerInventoryData (weight)", obj = ctx.inv_data, filter = "weight" },
        { label = "PalGameSetting (otomo)", obj = ctx.game_setting, filter = "otomo" },
        { label = "PalGameSetting (slot)", obj = ctx.game_setting, filter = "slot" },
    }
    for _, t in ipairs(inspect_targets) do
        local ucls = is_valid(t.obj) and safe(function() return t.obj:GetClass() end) or nil
        sections[#sections + 1] = {
            title = "REFLECTION: " .. t.label,
            lines = inspect_uclass(ucls, t.filter),
        }
    end

    -- Also inspect PalGameSetting for "slot" and "glider"
    if is_valid(ctx.game_setting) then
        local gs_cls = safe(function() return ctx.game_setting:GetClass() end)
        sections[#sections + 1] = {
            title = "REFLECTION: PalGameSetting (glider)",
            lines = inspect_uclass(gs_cls, "glider"),
        }
    end

    local summary = string.format(
        "Otomo=%s/%s | Palbox=%d/%d | MaxWeight=%s | Mount=%s | Passive=%s",
        tostring(otomo_num),
        tostring(max_otomo_num),
        #palbox_entries,
        palbox_num,
        tostring(max_weight),
        mount_cand and mount_cand.display_name or "none",
        passive_cand and passive_cand.display_name or "none"
    )
    return { sections = sections, summary = summary }
end

local function try_resize_otomo(ctx, target_size, trace)
    local before_num = tonumber(safe(function() return ctx.otomo_container:Num() end)) or 0
    local before_max = tonumber(safe(function() return ctx.holder:GetMaxOtomoNum() end)) or before_num
    trace[#trace + 1] = string.format(
        "Resize request: %d (before: Num=%d, GetMaxOtomoNum=%d)",
        target_size, before_num, before_max
    )

    local all_gs = safe(function() return FindAllOf("PalGameSetting") end)
    if all_gs then
        local gs_count = 0
        for _, gs in ipairs(all_gs) do
            if is_valid(gs) then
                local ok_gs = safe_call(function() gs.OtomoSlotNum = target_size end)
                if ok_gs then
                    gs_count = gs_count + 1
                end
            end
        end
        trace[#trace + 1] = string.format("  set PalGameSetting.OtomoSlotNum=%d on %d instance(s)", target_size, gs_count)
    elseif is_valid(ctx.game_setting) then
        local ok_gs, err_gs = safe_call(function()
            ctx.game_setting.OtomoSlotNum = target_size
        end)
        trace[#trace + 1] = string.format(
            "  set GameSetting.OtomoSlotNum=%d -> ok=%s%s",
            target_size, tostring(ok_gs), (not ok_gs and err_gs) and (" err=" .. tostring(err_gs)) or ""
        )
    end

    if before_num == target_size then
        local after_max = tonumber(safe(function() return ctx.holder:GetMaxOtomoNum() end)) or before_num
        trace[#trace + 1] = string.format("Container already at target size %d (GetMaxOtomoNum=%d).", target_size, after_max)
        return true, "already_at_target"
    end

    local slot_array = safe(function() return ctx.otomo_container.SlotArray end)
    if not slot_array then
        trace[#trace + 1] = "  ERROR: otomo_container.SlotArray unavailable."
        return false, "no_slot_array"
    end

    if target_size > before_num then
        local slot_class = safe(function() return StaticFindObject("/Script/Pal.PalIndividualCharacterSlot") end)
        local container_id = safe(function() return ctx.otomo_container:GetId() end)
            or safe(function() return ctx.otomo_container.ID end)
        if not is_valid(slot_class) or not container_id then
            trace[#trace + 1] = string.format(
                "  ERROR: slot_class=%s container_id=%s",
                tostring(is_valid(slot_class)), tostring(container_id ~= nil)
            )
            return false, "missing_slot_class_or_container_id"
        end

        local template_slot = safe(function() return ctx.otomo_container:Get(0) end)
        local template_rep = is_valid(template_slot) and safe(function() return template_slot.bIsReplicateCharacterParameter end) or nil

        for idx = before_num, target_size - 1 do
            local ok_add, add_err = safe_call(function()
                local new_slot = StaticConstructObject(slot_class, ctx.otomo_container)
                if not is_valid(new_slot) then
                    error("StaticConstructObject returned invalid slot")
                end
                new_slot:Setup(idx, container_id)
                if template_rep ~= nil then
                    pcall(function() new_slot.bIsReplicateCharacterParameter = template_rep end)
                end
                slot_array[idx + 1] = new_slot
            end)
            trace[#trace + 1] = string.format(
                "  construct + append Slot[%d] -> ok=%s%s",
                idx, tostring(ok_add), (not ok_add and add_err) and (" err=" .. tostring(add_err)) or ""
            )
            if not ok_add then
                break
            end
        end
    else
        -- Shrink SlotArray back to target_size and verify slots 0..target_size-1 survive intact
        local method_used = "SlotArray:Empty+Reassign"
        local ok_shrink, shrink_err = safe_call(function()
            local keep = {}
            for i = 1, target_size do
                keep[i] = ctx.otomo_container:Get(i - 1)
                if not is_valid(keep[i]) then
                    error("Slot[" .. tostring(i - 1) .. "] invalid before shrink")
                end
            end
            slot_array:Empty()
            for i = 1, target_size do
                slot_array[i] = keep[i]
            end
        end)
        trace[#trace + 1] = string.format(
            "  shrink SlotArray to %d (%s) -> ok=%s%s",
            target_size, method_used, tostring(ok_shrink), (not ok_shrink and shrink_err) and (" err=" .. tostring(shrink_err)) or ""
        )
        for idx = 0, target_size - 1 do
            local s = safe(function() return ctx.otomo_container:Get(idx) end)
            local entry = is_valid(s) and read_slot_entry(s, idx) or nil
            trace[#trace + 1] = string.format(
                "    post-shrink Slot[%d]: valid=%s empty=%s pal=%s",
                idx,
                tostring(is_valid(s)),
                tostring(is_valid(s) and safe(function() return s:IsEmpty() end) or nil),
                entry and entry.species_id or "<none>"
            )
        end
    end

    local after_num = tonumber(safe(function() return ctx.otomo_container:Num() end)) or 0
    local after_max = tonumber(safe(function() return ctx.holder:GetMaxOtomoNum() end)) or after_num
    trace[#trace + 1] = string.format("After SlotArray edit: Num=%d, GetMaxOtomoNum=%d", after_num, after_max)

    if after_num == target_size then
        return true, (target_size > before_num) and "StaticConstructObject+SlotArray" or "SlotArray:Empty+Reassign"
    end
    return false, "slot_array_resize_did_not_reach_target"
end

local function try_swap_slots(ctx, src_container, src_idx, dst_container, dst_idx, trace)
    local src_slot = safe(function() return src_container:Get(src_idx) end)
    local dst_slot = safe(function() return dst_container:Get(dst_idx) end)
    if not is_valid(src_slot) or not is_valid(dst_slot) then
        trace[#trace + 1] = string.format(
            "  swap failed: invalid slot (src[%d]=%s, dst[%d]=%s)",
            src_idx, tostring(is_valid(src_slot)), dst_idx, tostring(is_valid(dst_slot))
        )
        return false, "invalid_slot"
    end

    local src_slot_id = safe(function() return src_slot:GetSlotId() end)
    local dst_slot_id = safe(function() return dst_slot:GetSlotId() end)
    if not src_slot_id or not dst_slot_id then
        trace[#trace + 1] = string.format(
            "  swap failed: missing GetSlotId (src=%s, dst=%s)",
            tostring(src_slot_id ~= nil), tostring(dst_slot_id ~= nil)
        )
        return false, "missing_slot_id"
    end

    if not is_valid(ctx.net_container) then
        trace[#trace + 1] = "  swap failed: PalNetworkCharacterContainerComponent invalid"
        return false, "missing_net_container"
    end

    local dst_was_empty = safe(function() return dst_slot:IsEmpty() == true end)
    local ok, call_err = safe_call(function()
        ctx.net_container:RequestSwap_ToServer_Rep(src_slot_id, dst_slot_id)
    end)
    local dst_now_empty = safe(function() return dst_slot:IsEmpty() == true end)
    local changed = (dst_was_empty ~= dst_now_empty)
    trace[#trace + 1] = string.format(
        "  RequestSwap_ToServer_Rep(src[%d], dst[%d]) -> ok=%s changed_sync=%s%s",
        src_idx, dst_idx, tostring(ok), tostring(changed),
        (not ok and call_err) and (" err=" .. tostring(call_err)) or ""
    )
    if ok then
        return true, "RequestSwap_ToServer_Rep"
    end
    return false, tostring(call_err or "swap_failed")
end

function adapter.run_expand_and_populate(cfg)
    local ctx, err = adapter.get_context()
    if not ctx then
        return nil, err
    end
    if not is_valid(ctx.otomo_container) or not is_valid(ctx.palbox_container) then
        return nil, "Conteneurs Otomo ou Palbox introuvables"
    end

    local base = (cfg and cfg.base_party_size) or 5
    local extra = (cfg and cfg.poc_extra_slots) or 2
    local target_size = base + extra
    local trace = {}

    if stashed_utility_slots then
        adapter.restore_utility_slots_after_ui(base)
    end

    local weight_before, buff_before = adapter.read_max_weight(ctx)
    local glider_before = adapter.read_glider_state(ctx)
    trace[#trace + 1] = string.format(
        "Before: MaxWeight=%s (PassiveBuff=%s) | Glider HasPal=%s Cur=%s All=[%s]",
        tostring(weight_before), tostring(buff_before),
        tostring(glider_before.has_glider_pal), tostring(glider_before.current_glider_pal_id),
        table.concat(glider_before.all_glider_pal_names, ", ")
    )

    local resized, resize_method = try_resize_otomo(ctx, target_size, trace)
    if not resized then
        return {
            ok = false,
            summary = "Échec resize Otomo (voir poc_report.log après Num1)",
            sections = { { title = "EXPAND & POPULATE TRACE", lines = trace } },
        }
    end

    local existing_otomo = adapter.read_container_entries(ctx.otomo_container)
    local party_has_glider = false
    for _, e in ipairs(existing_otomo) do
        if e.slot_index < base and e.role == "glider" then
            party_has_glider = true
            break
        end
    end

    local palbox_entries = adapter.read_container_entries(ctx.palbox_container)
    local prefer_follower = (cfg and cfg.poc_prefer_follower == true)
    local prefer_carry = (not prefer_follower) and ((cfg and cfg.poc_prefer_carry_weight == true) or party_has_glider)
    local mount_cand, passive_cand = logic.pick_poc_candidates(palbox_entries, {
        preferred_mount = cfg and cfg.preferred_mount_species or nil,
        preferred_passive = cfg and cfg.preferred_passive_species or nil,
        prefer_carry_weight = prefer_carry,
        prefer_follower = prefer_follower,
    })
    trace[#trace + 1] = string.format(
        "Party 0..%d has glider=%s | prefer_follower=%s | prefer_carry_weight=%s",
        base - 1, tostring(party_has_glider), tostring(prefer_follower), tostring(prefer_carry)
    )

    local moved = {}
    local targets = {
        { otomo_idx = base, label = "mount", cand = mount_cand },
        { otomo_idx = base + 1, label = "passive", cand = passive_cand },
    }

    for _, item in ipairs(targets) do
        if item.cand then
            local slot_obj = safe(function() return ctx.otomo_container:Get(item.otomo_idx) end)
            local already_filled = is_valid(slot_obj) and not safe(function() return slot_obj:IsEmpty() == true end)
            if already_filled then
                trace[#trace + 1] = string.format("Otomo[%d] already occupied; skipping move.", item.otomo_idx)
            else
                trace[#trace + 1] = string.format(
                    "Moving %s candidate Palbox[%d] %s (%s) -> Otomo[%d]",
                    item.label, item.cand.slot_index, item.cand.display_name, item.cand.species_id, item.otomo_idx
                )
                local ok_swap, method = try_swap_slots(
                    ctx, ctx.palbox_container, item.cand.slot_index, ctx.otomo_container, item.otomo_idx, trace
                )
                if ok_swap then
                    moved[#moved + 1] = string.format("[%d]=%s (%s)", item.otomo_idx, item.cand.display_name, method)
                    -- Notify OtomoHolder & GliderComponent about newly populated utility slot
                    local ok_ou, err_ou = safe_call(function() ctx.holder:OnUpdateSlot(slot_obj, nil) end)
                    local ok_us, err_us = safe_call(function() ctx.holder:UpdateSlotInServer(item.otomo_idx, nil) end)
                    local ok_ul, err_ul = safe_call(function() ctx.holder:UpdateSlot(item.otomo_idx, nil) end)
                    local actor_now = safe(function() return ctx.holder:TryGetOtomoActorBySlotIndex(item.otomo_idx) end)
                    trace[#trace + 1] = string.format(
                        "  notify slot[%d]: OnUpdateSlot=%s%s | UpdateSlotInServer=%s%s | UpdateSlot=%s%s | actor=%s",
                        item.otomo_idx,
                        tostring(ok_ou), (not ok_ou and err_ou) and ("(" .. tostring(err_ou) .. ")") or "",
                        tostring(ok_us), (not ok_us and err_us) and ("(" .. tostring(err_us) .. ")") or "",
                        tostring(ok_ul), (not ok_ul and err_ul) and ("(" .. tostring(err_ul) .. ")") or "",
                        is_valid(actor_now) and class_name_of(actor_now) or "<none>"
                    )
                    if not is_valid(actor_now) then
                        local ok_sp, err_sp = safe_call(function() ctx.holder:SpawnOtomo(item.otomo_idx) end)
                        trace[#trace + 1] = string.format(
                            "  fallback holder:SpawnOtomo(%d) -> ok=%s%s",
                            item.otomo_idx, tostring(ok_sp), (not ok_sp and err_sp) and (" err=" .. tostring(err_sp)) or ""
                        )
                    end
                    if is_valid(ctx.glider_comp) then
                        safe_call(function() ctx.glider_comp:OnUpdateOtomoHolderSlot(item.otomo_idx, nil) end)
                    end
                end
            end
        else
            trace[#trace + 1] = string.format("No Palbox candidate available for Otomo[%d] (%s).", item.otomo_idx, item.label)
        end
    end

    if is_valid(ctx.glider_comp) then
        safe_call(function() ctx.glider_comp:RequestCheckAndUpdateCurrentGlider_ToAll() end)
    end

    local weight_after, buff_after = adapter.read_max_weight(ctx)
    local glider_after = adapter.read_glider_state(ctx)
    trace[#trace + 1] = string.format(
        "After (sync): MaxWeight=%s (PassiveBuff=%s, delta=%s) | Glider HasPal=%s Cur=%s All=[%s]",
        tostring(weight_after), tostring(buff_after),
        (weight_before and weight_after) and tostring(weight_after - weight_before) or "n/a",
        tostring(glider_after.has_glider_pal), tostring(glider_after.current_glider_pal_id),
        table.concat(glider_after.all_glider_pal_names, ", ")
    )

    local otomo_entries, _, otomo_num = adapter.read_container_entries(ctx.otomo_container)
    trace[#trace + 1] = string.format("Otomo final Num=%d, occupied=%d (resize via %s)", otomo_num, #otomo_entries, tostring(resize_method))
    for _, e in ipairs(otomo_entries) do
        if e.slot_index >= base then
            trace[#trace + 1] = string.format("  Utility slot [%d]: %s (%s, role=%s)", e.slot_index, e.display_name, e.species_id, e.role)
        end
    end

    return {
        ok = true,
        weight_before = weight_before,
        weight_after = weight_after,
        moved = moved,
        summary = string.format(
            "Otomo=%d | Gliders=[%s] | MaxW: %s->%s",
            otomo_num,
            table.concat(glider_after.all_glider_pal_names, ","),
            tostring(weight_before),
            tostring(weight_after)
        ),
        sections = { { title = "EXPAND & POPULATE TRACE", lines = trace } },
    }
end

function adapter.verify_expand_post_delay(cfg, weight_before)
    local ctx = adapter.get_context()
    if not ctx or not is_valid(ctx.otomo_container) then
        return { "Post-delay verify skipped: context lost" }
    end
    if is_valid(ctx.glider_comp) then
        safe_call(function() ctx.glider_comp:RequestCheckAndUpdateCurrentGlider_ToAll() end)
    end
    local base = (cfg and cfg.base_party_size) or 5
    local otomo_entries, _, otomo_num = adapter.read_container_entries(ctx.otomo_container)
    local max_otomo = is_valid(ctx.holder) and safe(function() return ctx.holder:GetMaxOtomoNum() end) or nil
    local weight_after, buff_after = adapter.read_max_weight(ctx)
    local glider_after = adapter.read_glider_state(ctx)
    local lines = {
        string.format("Otomo Num=%d, GetMaxOtomoNum=%s, occupied=%d", otomo_num, tostring(max_otomo), #otomo_entries),
        string.format("MaxWeight=%s (PassiveBuff=%s, delta=%s)",
            tostring(weight_after), tostring(buff_after),
            (weight_before and weight_after) and tostring(weight_after - weight_before) or "n/a"),
        string.format("Glider: HasGliderPal=%s | Current=%s | HolderHandle=%s",
            tostring(glider_after.has_glider_pal),
            tostring(glider_after.current_glider_pal_id),
            tostring(glider_after.holder_glider_species)),
    }
    for _, e in ipairs(otomo_entries) do
        if e.slot_index >= base then
            lines[#lines + 1] = string.format("  Utility slot [%d]: %s (%s, lv.%d, role=%s)",
                e.slot_index, e.display_name, e.species_id, e.level, e.role)
        end
    end
    return lines
end

function adapter.summon_utility_slot(slot_index, cfg, try_mount)
    local ctx, err = adapter.get_context()
    if not ctx then
        return nil, err
    end
    if adapter.is_in_arena() then
        return { ok = false, summary = "Bloqué en Arène", sections = {} }
    end
    if not is_valid(ctx.holder) or not is_valid(ctx.otomo_container) then
        return nil, "OtomoHolder introuvable"
    end

    local trace = {}
    local otomo_num = tonumber(safe(function() return ctx.otomo_container:Num() end)) or 0
    if slot_index < 0 or slot_index >= otomo_num then
        return {
            ok = false,
            summary = string.format("Slot %d indisponible (Otomo Num=%d). Lance Num2 d'abord.", slot_index, otomo_num),
            sections = {},
        }
    end

    local slot_obj = safe(function() return ctx.otomo_container:Get(slot_index) end)
    local entry = read_slot_entry(slot_obj, slot_index)
    if not entry then
        return {
            ok = false,
            summary = string.format("Slot %d vide.", slot_index),
            sections = {},
        }
    end

    local prev_slot = tonumber(safe(function() return ctx.holder:GetSelectedOtomoID() end)) or 0
    local base = (cfg and cfg.base_party_size) or 5
    trace[#trace + 1] = string.format(
        "Summon slot %d (%s / %s), prev_selected=%d",
        slot_index, entry.display_name, entry.species_id, prev_slot
    )

    local actor_before = safe(function() return ctx.holder:TryGetOtomoActorBySlotIndex(slot_index) end)
    trace[#trace + 1] = "Actor before summon: " .. (is_valid(actor_before) and class_name_of(actor_before) or "<none>")
    if not is_valid(actor_before) then
        local ok_sp, err_sp = safe_call(function() ctx.holder:SpawnOtomo(slot_index) end)
        trace[#trace + 1] = string.format("Pre-summon holder:SpawnOtomo(%d) -> ok=%s%s", slot_index, tostring(ok_sp),
            (not ok_sp and err_sp) and (" err=" .. tostring(err_sp)) or "")
    end

    local ok_sel, sel_err = safe_call(function() ctx.pc:SetOtomoSlot(slot_index) end)
    trace[#trace + 1] = string.format("pc:SetOtomoSlot(%d) -> ok=%s%s", slot_index, tostring(ok_sel),
        (not ok_sel and sel_err) and (" err=" .. tostring(sel_err)) or "")

    local selected_now = tonumber(safe(function() return ctx.holder:GetSelectedOtomoID() end))
    trace[#trace + 1] = "GetSelectedOtomoID() after SetOtomoSlot = " .. tostring(selected_now)

    local ok_act, act_err = safe_call(function() ctx.pc:ActivateCurrentOtomoNearThePlayer() end)
    trace[#trace + 1] = string.format("pc:ActivateCurrentOtomoNearThePlayer() -> ok=%s%s", tostring(ok_act),
        (not ok_act and act_err) and (" err=" .. tostring(act_err)) or "")

    local spawned_id = tonumber(safe(function() return ctx.holder:GetSpawnedOtomoID() end))
    trace[#trace + 1] = "GetSpawnedOtomoID() after ActivateCurrentOtomoNearThePlayer = " .. tostring(spawned_id)

    -- Fallback: try ActivatePalByHandle directly if standard activation did not spawn slot_index
    if spawned_id ~= slot_index and is_valid(entry.handle) and is_valid(ctx.pawn) then
        local loc = safe(function() return ctx.pawn:K2_GetActorLocation() end)
        local rot = safe(function() return ctx.pawn:K2_GetActorRotation() end)
        if loc and rot then
            local ok_abh, err_abh = safe_call(function()
                ctx.holder:ActivatePalByHandle(entry.handle, loc, rot, false)
            end)
            trace[#trace + 1] = string.format("fallback holder:ActivatePalByHandle -> ok=%s%s", tostring(ok_abh),
                (not ok_abh and err_abh) and (" err=" .. tostring(err_abh)) or "")
        end
    end

    local restore_slot = (prev_slot >= 0 and prev_slot < base) and prev_slot or 0

    return {
        ok = ok_act == true,
        entry = entry,
        slot_index = slot_index,
        restore_slot = restore_slot,
        try_mount = try_mount == true,
        summary = string.format("Invocation slot %d : %s (ok=%s)", slot_index, entry.display_name, tostring(ok_act)),
        sections = { { title = "SUMMON TRACE", lines = trace } },
    }
end

function adapter.post_summon_followup(slot_index, restore_slot, do_auto_mount, do_restore)
    local ctx = adapter.get_context()
    if not ctx then
        return { "Follow-up skipped: context lost" }
    end
    local trace = {}

    local actor = is_valid(ctx.holder) and safe(function() return ctx.holder:TryGetOtomoActorBySlotIndex(slot_index) end) or nil
    if not is_valid(actor) and is_valid(ctx.holder) then
        actor = safe(function() return ctx.holder:TryGetSpawnedOtomo() end)
    end
    if is_valid(actor) and is_valid(ctx.pawn) and safe(function() return actor:GetFullName() == ctx.pawn:GetFullName() end) then
        actor = nil
    end
    local spawned_id = is_valid(ctx.holder) and safe(function() return ctx.holder:GetSpawnedOtomoID() end) or nil
    trace[#trace + 1] = string.format(
        "Spawned actor for slot %d: %s (GetSpawnedOtomoID=%s)",
        slot_index, is_valid(actor) and class_name_of(actor) or "<none>", tostring(spawned_id)
    )

    if do_auto_mount and is_valid(actor) and is_valid(ctx.rider_comp) then
        local already_riding = safe(function() return ctx.pc:IsRiding() == true end)
            or safe(function() return ctx.rider_comp:IsRiding() == true end)
        if not already_riding then
            local marker_cls = safe(function() return StaticFindObject("/Script/Pal.PalRideMarkerComponent") end)
            local marker = is_valid(marker_cls) and safe(function() return actor:GetComponentByClass(marker_cls) end) or nil
            trace[#trace + 1] = "  PalRideMarkerComponent on actor: " .. (is_valid(marker) and class_name_of(marker) or "<none>")
            if is_valid(marker) then
                local ok, rerr = safe_call(function()
                    ctx.rider_comp:Ride(marker, false)
                end)
                local riding_now = safe(function() return ctx.rider_comp:IsRiding() == true end)
                trace[#trace + 1] = string.format(
                    "  auto-mount rider_comp:Ride(marker, false) -> ok=%s riding=%s%s",
                    tostring(ok), tostring(riding_now),
                    (not ok and rerr) and (" err=" .. tostring(rerr)) or ""
                )
            end
        else
            trace[#trace + 1] = "  auto-mount skipped: already riding"
        end
    end

    if do_restore and restore_slot ~= nil then
        local ok_r, r_err = safe_call(function() ctx.pc:SetOtomoSlot(restore_slot) end)
        trace[#trace + 1] = string.format("Restore combat slot %d -> ok=%s%s", restore_slot, tostring(ok_r),
            (not ok_r and r_err) and (" err=" .. tostring(r_err)) or "")
    end

    return trace
end

local function is_player_riding(ctx)
    if not ctx then
        return false
    end
    if is_valid(ctx.rider_comp) and safe(function() return ctx.rider_comp:IsRiding() == true end) then
        return true
    end
    if is_valid(ctx.pc) and safe(function() return ctx.pc:IsRiding() == true end) then
        return true
    end
    return false
end

function adapter.execute_safe_shrink_evacuate(cfg, prior_trace)
    local ctx, err = adapter.get_context()
    if not ctx then
        return nil, err
    end
    if not is_valid(ctx.otomo_container) or not is_valid(ctx.palbox_container) then
        return nil, "Conteneurs Otomo ou Palbox introuvables"
    end

    local base = (cfg and cfg.base_party_size) or 5
    local trace = prior_trace or {}

    if is_player_riding(ctx) then
        trace[#trace + 1] = "ABORT evacuate: player is still riding after dismount!"
        return {
            ok = false,
            summary = "Échec Safe-Shrink : toujours en selle (descente manuelle requise).",
            sections = { { title = "SAFE-SHRINK EVACUATE TRACE", lines = trace } },
        }
    end

    local otomo_entries, _, otomo_num = adapter.read_container_entries(ctx.otomo_container)
    local _, palbox_occupied, palbox_cap = adapter.read_container_entries(ctx.palbox_container)
    local plan, missing = logic.build_evacuation_plan(otomo_entries, palbox_occupied, palbox_cap, base)

    trace[#trace + 1] = string.format(
        "Evacuation plan: %d utility Pal(s) to move, missing free Palbox slots=%d (Otomo Num=%d)",
        #plan, missing, otomo_num
    )

    if missing > 0 then
        return {
            ok = false,
            summary = string.format("Palbox pleine : manque %d emplacement(s) libre(s) pour évacuer !", missing),
            sections = { { title = "SAFE-SHRINK TRACE", lines = trace } },
        }
    end

    local evacuated = 0
    for _, step in ipairs(plan) do
        local src_slot = safe(function() return ctx.otomo_container:Get(step.from_otomo_slot) end)
        local old_handle = is_valid(src_slot) and safe(function() return src_slot:GetHandle() end) or nil
        trace[#trace + 1] = string.format(
            "Evacuating Otomo[%d] %s -> Palbox[%d]",
            step.from_otomo_slot, step.display_name, step.to_palbox_slot
        )
        local ok_swap = try_swap_slots(
            ctx, ctx.otomo_container, step.from_otomo_slot, ctx.palbox_container, step.to_palbox_slot, trace
        )
        if ok_swap then
            evacuated = evacuated + 1
            if is_valid(ctx.holder) then
                local ok_ou, err_ou = safe_call(function() ctx.holder:OnUpdateSlot(src_slot, old_handle) end)
                local ok_us, err_us = safe_call(function() ctx.holder:UpdateSlotInServer(step.from_otomo_slot, old_handle) end)
                local ok_ul, err_ul = safe_call(function() ctx.holder:UpdateSlot(step.from_otomo_slot, old_handle) end)
                trace[#trace + 1] = string.format(
                    "  notify evacuated slot[%d]: OnUpdateSlot=%s%s | UpdateSlotInServer=%s%s | UpdateSlot=%s%s",
                    step.from_otomo_slot,
                    tostring(ok_ou), (not ok_ou and err_ou) and ("(" .. tostring(err_ou) .. ")") or "",
                    tostring(ok_us), (not ok_us and err_us) and ("(" .. tostring(err_us) .. ")") or "",
                    tostring(ok_ul), (not ok_ul and err_ul) and ("(" .. tostring(err_ul) .. ")") or ""
                )
            end
        end
    end

    if is_valid(ctx.glider_comp) then
        safe_call(function() ctx.glider_comp:RequestCheckAndUpdateCurrentGlider_ToAll() end)
    end

    local remaining_after = {}
    local after_entries = adapter.read_container_entries(ctx.otomo_container)
    for _, e in ipairs(after_entries) do
        if e.slot_index >= base then
            remaining_after[#remaining_after + 1] = e
        end
    end

    local shrunk = false
    local shrink_method = "deferred_check"
    if #remaining_after == 0 then
        shrunk, shrink_method = try_resize_otomo(ctx, base, trace)
    else
        trace[#trace + 1] = string.format("Deferring shrink: %d Pal(s) still present sync in slots >= %d (waiting for RPC)...", #remaining_after, base)
    end

    local final_num = tonumber(safe(function() return ctx.otomo_container:Num() end)) or 0
    return {
        ok = (#remaining_after == 0) and (shrunk or final_num == base),
        needs_delayed_shrink = (#remaining_after > 0) or (final_num > base),
        summary = string.format(
            "Safe-Shrink: évacués=%d/%d | restants>=%d: %d | Otomo Num=%d (%s)",
            evacuated, #plan, base, #remaining_after, final_num, tostring(shrink_method)
        ),
        sections = { { title = "SAFE-SHRINK TRACE", lines = trace } },
    }
end

function adapter.run_safe_shrink(cfg)
    local ctx, err = adapter.get_context()
    if not ctx then
        return nil, err
    end
    if not is_valid(ctx.otomo_container) or not is_valid(ctx.palbox_container) then
        return nil, "Conteneurs Otomo ou Palbox introuvables"
    end

    local base = (cfg and cfg.base_party_size) or 5
    local trace = {}

    if stashed_utility_slots then
        adapter.restore_utility_slots_after_ui(base)
        trace[#trace + 1] = "Restored stashed utility slots before safe-shrink."
    end

    local otomo_entries = adapter.read_container_entries(ctx.otomo_container)
    local enriched = {}
    for _, e in ipairs(otomo_entries) do
        local actor = is_valid(ctx.holder) and safe(function() return ctx.holder:TryGetOtomoActorBySlotIndex(e.slot_index) end) or nil
        if not is_valid(actor) and is_valid(e.handle) then
            actor = safe(function() return e.handle:TryGetIndividualActor() end)
        end
        enriched[#enriched + 1] = {
            slot_index = e.slot_index,
            species_id = e.species_id,
            display_name = e.display_name,
            handle = e.handle,
            has_actor = is_valid(actor),
        }
    end

    local sel = tonumber(safe(function() return ctx.holder:GetSelectedOtomoID() end)) or 0
    local spawned = tonumber(safe(function() return ctx.holder:GetSpawnedOtomoID() end)) or -1
    local riding = is_player_riding(ctx)
    local recall_plan = logic.plan_utility_recall(enriched, base, sel, spawned, riding)

    trace[#trace + 1] = string.format(
        "Pre-shrink state: selected=%d spawned=%d riding=%s | slots_to_inactivate=%d needs_delay=%s",
        sel, spawned, tostring(riding), #recall_plan.slots_to_inactivate, tostring(recall_plan.needs_delay)
    )

    if recall_plan.should_dismount and is_valid(ctx.rider_comp) then
        local ok_off, err_off = safe_call(function() ctx.rider_comp:GetOff(true, false) end)
        local still_riding = is_player_riding(ctx)
        trace[#trace + 1] = string.format(
            "  dismount rider_comp:GetOff(true, false) -> ok=%s still_riding=%s%s",
            tostring(ok_off), tostring(still_riding),
            (not ok_off and err_off) and (" err=" .. tostring(err_off)) or ""
        )
        if still_riding then
            local ok_det, err_det = safe_call(function() ctx.rider_comp:DettachRiderNoAnimation() end)
            trace[#trace + 1] = string.format(
                "  fallback rider_comp:DettachRiderNoAnimation() -> ok=%s still_riding=%s%s",
                tostring(ok_det), tostring(is_player_riding(ctx)),
                (not ok_det and err_det) and (" err=" .. tostring(err_det)) or ""
            )
        end
    end

    for _, slot_idx in ipairs(recall_plan.slots_to_inactivate) do
        local slot_obj = safe(function() return ctx.otomo_container:Get(slot_idx) end)
        local handle = is_valid(slot_obj) and safe(function() return slot_obj:GetHandle() end) or nil
        local actor = is_valid(ctx.holder) and safe(function() return ctx.holder:TryGetOtomoActorBySlotIndex(slot_idx) end) or nil
        if not is_valid(actor) and is_valid(handle) then
            actor = safe(function() return handle:TryGetIndividualActor() end)
        end

        local ok_inact = false
        local err_inact = nil
        local out_inact = {}
        if is_valid(ctx.holder) and is_valid(handle) then
            ok_inact, err_inact = safe_call(function()
                return ctx.holder["Inactivate Otomo By Handle"](ctx.holder, handle, false, out_inact)
            end)
        end
        trace[#trace + 1] = string.format(
            "  inactivate utility slot[%d] via 'Inactivate Otomo By Handle' -> ok=%s%s",
            slot_idx, tostring(ok_inact),
            (not ok_inact and err_inact) and (" err=" .. tostring(err_inact)) or ""
        )
        if is_valid(ctx.holder) and is_valid(actor) then
            local out_ia = {}
            local ok_ia, err_ia = safe_call(function()
                return ctx.holder:InactiveActor(actor, false, out_ia)
            end)
            trace[#trace + 1] = string.format(
                "  ensure inactive actor slot[%d] via InactiveActor(actor, false, {}) -> ok=%s%s",
                slot_idx, tostring(ok_ia),
                (not ok_ia and err_ia) and (" err=" .. tostring(err_ia)) or ""
            )
        end
    end

    if spawned >= base and is_valid(ctx.holder) then
        local ok_sid, err_sid = safe_call(function() ctx.holder:SetActivateOtomoID_ToALL(-1) end)
        trace[#trace + 1] = string.format(
            "  reset activated otomo ID -> -1: ok=%s%s",
            tostring(ok_sid), (not ok_sid and err_sid) and (" err=" .. tostring(err_sid)) or ""
        )
    end

    if recall_plan.reset_selected_slot then
        safe_call(function() ctx.pc:SetOtomoSlot(0) end)
        trace[#trace + 1] = "  reset selected slot to 0."
    end

    if recall_plan.needs_delay then
        trace[#trace + 1] = "Deferring evacuation + shrink by 400ms to let engine finish dismount/inactivation."
        return {
            ok = true,
            needs_delayed_evacuate = true,
            summary = "Rappel/descente en cours — évacuation & shrink dans 400 ms...",
            sections = { { title = "SAFE-SHRINK PHASE 1 (DISMOUNT & RECALL)", lines = trace } },
        }
    end

    return adapter.execute_safe_shrink_evacuate(cfg, trace)
end

function adapter.finalize_delayed_shrink(cfg)
    local ctx = adapter.get_context()
    if not ctx or not is_valid(ctx.otomo_container) then
        return false, { "Delayed shrink skipped: context lost" }
    end
    local base = (cfg and cfg.base_party_size) or 5
    local trace = {}

    if stashed_utility_slots then
        adapter.restore_utility_slots_after_ui(base)
        trace[#trace + 1] = "Restored stashed utility slots before safe-shrink."
    end
    local remaining = 0
    local after_entries = adapter.read_container_entries(ctx.otomo_container)
    for _, e in ipairs(after_entries) do
        if e.slot_index >= base then
            remaining = remaining + 1
            trace[#trace + 1] = string.format("  STILL OCCUPIED Otomo[%d]: %s", e.slot_index, e.display_name)
        end
    end
    if remaining > 0 then
        trace[#trace + 1] = string.format("ABORT delayed shrink: %d Pal(s) remain in slots >= %d!", remaining, base)
        return false, trace
    end
    local shrunk, method = try_resize_otomo(ctx, base, trace)
    if is_valid(ctx.glider_comp) then
        safe_call(function() ctx.glider_comp:RequestCheckAndUpdateCurrentGlider_ToAll() end)
    end
    local final_num = tonumber(safe(function() return ctx.otomo_container:Num() end)) or 0
    trace[#trace + 1] = string.format("Delayed shrink result: ok=%s, Otomo Num=%d (%s)", tostring(shrunk), final_num, tostring(method))
    return (shrunk or final_num == base), trace
end

function adapter.stash_utility_slots_for_ui(base_party_size, owner_class, log_fn)
    if stashed_utility_slots ~= nil then
        return false
    end
    local base = tonumber(base_party_size) or 5
    local ctx = adapter.get_context()
    if not ctx or not is_valid(ctx.otomo_container) then
        return false
    end
    local cur_num = tonumber(safe(function() return ctx.otomo_container:Num() end)) or 0
    if cur_num <= base then
        return false
    end
    local slot_array = safe(function() return ctx.otomo_container.SlotArray end)
    if not slot_array then
        return false
    end

    local ok, err = safe_call(function()
        local keep = {}
        local stashed = {}
        for i = 1, base do
            keep[i] = ctx.otomo_container:Get(i - 1)
            if not is_valid(keep[i]) then
                error("Base slot " .. tostring(i - 1) .. " invalid during UI stash")
            end
        end
        for idx = base, cur_num - 1 do
            stashed[#stashed + 1] = {
                idx = idx,
                slot = ctx.otomo_container:Get(idx),
            }
        end
        slot_array:Empty()
        for i = 1, base do
            slot_array[i] = keep[i]
        end
        stashed_utility_slots = stashed
        stashed_owner_class = owner_class or "UI"
    end)

    if ok and stashed_utility_slots then
        if log_fn then
            log_fn("Menu guard [%s]: stashed %d utility slot(s) (Otomo Num -> %d)",
                tostring(owner_class), #stashed_utility_slots, base)
        end
        return true
    end
    if log_fn then
        log_fn("Menu guard stash error: %s", tostring(err))
    end
    return false
end

function adapter.restore_utility_slots_after_ui(base_party_size, log_fn)
    if not stashed_utility_slots then
        return false
    end
    local stashed = stashed_utility_slots
    local owner = stashed_owner_class
    stashed_utility_slots = nil
    stashed_owner_class = nil

    local base = tonumber(base_party_size) or 5
    local ctx = adapter.get_context()
    if not ctx or not is_valid(ctx.otomo_container) then
        return false
    end
    local slot_array = safe(function() return ctx.otomo_container.SlotArray end)
    if not slot_array then
        return false
    end

    local restored = 0
    local ok, err = safe_call(function()
        local cur_num = tonumber(safe(function() return ctx.otomo_container:Num() end)) or 0
        if cur_num ~= base then
            return
        end
        for i, item in ipairs(stashed) do
            if is_valid(item.slot) then
                slot_array[base + i] = item.slot
                restored = restored + 1
            end
        end
    end)

    if ok and restored > 0 and is_valid(ctx.glider_comp) then
        safe_call(function() ctx.glider_comp:RequestCheckAndUpdateCurrentGlider_ToAll() end)
    end

    if log_fn then
        if ok then
            log_fn("Menu guard [%s]: restored %d utility slot(s) (Otomo Num -> %d)",
                tostring(owner), restored, tonumber(safe(function() return ctx.otomo_container:Num() end)) or 0)
        else
            log_fn("Menu guard restore error: %s", tostring(err))
        end
    end
    return ok and restored > 0
end

local PARTY_MENU_CLASSES = {
    WBP_InGameMainMenu_C = true,
    WBP_MainMenu_Pal_00_C = true,
    WBP_Menu_PalList_C = true,
}

local hooked_bp_widget_classes = {}

function adapter.install_party_menu_guard(cfg, log_fn)
    local base = (cfg and cfg.base_party_size) or 5

    local function on_widget_open(widget_param)
        local w = unwrap(widget_param)
        if not is_valid(w) then
            return
        end
        local cname = class_name_of(w)
        if PARTY_MENU_CLASSES[cname] then
            adapter.stash_utility_slots_for_ui(base, cname, log_fn)
        end
    end

    local function on_widget_close(widget_param)
        local w = unwrap(widget_param)
        if not is_valid(w) then
            return
        end
        local cname = class_name_of(w)
        if stashed_utility_slots and (cname == stashed_owner_class or cname == "WBP_InGameMainMenu_C") then
            adapter.restore_utility_slots_after_ui(base, log_fn)
        end
    end

    local function hook_bp_class_if_needed(w, cname)
        if hooked_bp_widget_classes[cname] or not is_valid(w) then
            return
        end
        local cls = safe(function() return w:GetClass() end)
        local full = is_valid(cls) and safe(function() return cls:GetFullName() end) or nil
        if not full then
            return
        end
        -- "WidgetBlueprintGeneratedClass /Game/.../WBP_Foo.WBP_Foo_C" -> "/Game/.../WBP_Foo.WBP_Foo_C"
        local cls_path = full:match("^%S+%s+(.+)$") or full
        hooked_bp_widget_classes[cname] = true

        local ok_s = safe_call(function() RegisterHook(cls_path .. ":OnSetup", on_widget_open) end)
        local ok_c = safe_call(function() RegisterHook(cls_path .. ":Construct", on_widget_open) end)
        local ok_cl = safe_call(function() RegisterHook(cls_path .. ":OnClosed", on_widget_close) end)
        local ok_d = safe_call(function() RegisterHook(cls_path .. ":Destruct", on_widget_close) end)
        if log_fn then
            log_fn("Menu guard bound BP hooks for %s (OnSetup=%s Construct=%s OnClosed=%s Destruct=%s)",
                cname, tostring(ok_s), tostring(ok_c), tostring(ok_cl), tostring(ok_d))
        end
    end

    -- 1) Native C++ lifecycle hooks (not shadowed by Blueprint overrides)
    local ok_act = safe_call(function()
        RegisterHook("/Script/CommonUI.CommonActivatableWidget:ActivateWidget", on_widget_open)
    end)
    local ok_deact = safe_call(function()
        RegisterHook("/Script/CommonUI.CommonActivatableWidget:DeactivateWidget", on_widget_close)
    end)
    local ok_close = safe_call(function()
        RegisterHook("/Script/Pal.PalUserWidgetStackableUI:Close", on_widget_close)
    end)

    -- 2) Native NotifyOnNewObject fires BEFORE Blueprint Construct/OnSetup
    local ok_notify = safe_call(function()
        if type(NotifyOnNewObject) == "function" then
            NotifyOnNewObject("/Script/Pal.PalUserWidget", function(obj)
                if not is_valid(obj) then
                    return
                end
                local cname = class_name_of(obj)
                if PARTY_MENU_CLASSES[cname] then
                    hook_bp_class_if_needed(obj, cname)
                    adapter.stash_utility_slots_for_ui(base, cname, log_fn)
                end
            end)
        end
    end)

    -- 3) Also bind immediately if any of the widgets are already loaded in memory
    for cname in pairs(PARTY_MENU_CLASSES) do
        local existing = safe(function() return FindFirstOf(cname) end)
        if is_valid(existing) then
            hook_bp_class_if_needed(existing, cname)
        end
    end

    if log_fn then
        log_fn("Menu guard native hooks: Activate=%s Deactivate=%s Close=%s NotifyNew=%s",
            tostring(ok_act), tostring(ok_deact), tostring(ok_close), tostring(ok_notify))
    end
    return ok_act or ok_deact or ok_close or ok_notify
end

function adapter.install_startup_otomo_size_hook(cfg, log_fn)
    local base = (cfg and cfg.base_party_size) or 5
    local extra = (cfg and cfg.poc_extra_slots) or 2
    local target_size = base + extra

    local function apply_to_setting(gs)
        if not is_valid(gs) then
            return false
        end
        local ok = safe_call(function() gs.OtomoSlotNum = target_size end)
        return ok == true
    end

    local applied = 0
    local all_gs = safe(function() return FindAllOf("PalGameSetting") end)
    if all_gs then
        for _, gs in ipairs(all_gs) do
            if apply_to_setting(gs) then
                applied = applied + 1
            end
        end
    end

    local ok_notify = safe_call(function()
        if type(NotifyOnNewObject) == "function" then
            NotifyOnNewObject("/Script/Pal.PalGameSetting", function(obj)
                if apply_to_setting(obj) and log_fn then
                    log_fn("Startup hook: set PalGameSetting.OtomoSlotNum=%d on new instance", target_size)
                end
            end)
        end
    end)

    if log_fn then
        log_fn("Startup OtomoSlotNum=%d hook: applied=%d NotifyNew=%s",
            target_size, applied, tostring(ok_notify))
    end
    return applied > 0 or ok_notify
end

function adapter.install_combat_cycle_guard(cfg, log_fn)
    local base = (cfg and cfg.base_party_size) or 5
    local hooked = false
    local function clamp_if_needed(direction)
        local ctx = adapter.get_context()
        if not ctx or not is_valid(ctx.holder) then
            return
        end
        local cur = tonumber(safe(function() return ctx.holder:GetSelectedOtomoID() end))
        if cur ~= nil and cur >= base then
            local clamped = logic.next_combat_slot(cur, direction, base)
            safe_call(function() ctx.pc:SetOtomoSlot(clamped) end)
            if log_fn then
                log_fn("Combat cycle clamped slot %d -> %d", cur, clamped)
            end
        end
    end

    local function bind_post_cycle_hook(fn_path, direction)
        return safe_call(function()
            RegisterHook(fn_path, function()
                return function()
                    clamp_if_needed(direction)
                end
            end)
        end)
    end

    local ok_pc_inc = bind_post_cycle_hook("/Script/Pal.PalPlayerController:OnOtomoChangeIncrement", 1)
    local ok_pc_dec = bind_post_cycle_hook("/Script/Pal.PalPlayerController:OnOtomoChangeDecrement", -1)
    local ok_h_inc = bind_post_cycle_hook("/Script/Pal.PalOtomoHolderComponentBase:IncrementSelectOtomoID", 1)
    local ok_h_dec = bind_post_cycle_hook("/Script/Pal.PalOtomoHolderComponentBase:DecrementSelectOtomoID", -1)
    if log_fn then
        log_fn("Combat cycle guard hooks: PC(inc=%s dec=%s) Holder(inc=%s dec=%s)",
            tostring(ok_pc_inc), tostring(ok_pc_dec), tostring(ok_h_inc), tostring(ok_h_dec))
    end
    hooked = ok_pc_inc or ok_pc_dec or ok_h_inc or ok_h_dec
    return hooked
end

return adapter

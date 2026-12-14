from test_session import setup_host


def test_sphere_selector_picks_cheapest_above_target_and_blocks_waste(lua):
    lua.execute("""
        local spheres = require("SmartUtility.sphere_selector")
        local owned = { PalSphere = 20, PalSphere_Giga = 15, PalSphere_Master = 10, PalSphere_Exotic = 5 }

        -- Low-level weakened Pal: cheapest sphere reaches threshold.
        local low = { id = "p1", level = 4, hp_ratio = 0.2 }
        local pick = assert(spheres.choose(low, owned, "PalSphere_Master", { target_rate = 65, min_rate = 15, bonuses = { lifmunk_level = 4 } }))
        assert(pick.id == "PalSphere" and not pick.below_target and not pick.already_selected)

        -- Mid-level weakened Pal: jumps straight to Giga/Master, not Exotic.
        local mid = { id = "p2", level = 32, hp_ratio = 0.15 }
        local mid_pick = assert(spheres.choose(mid, owned, "PalSphere", { target_rate = 65, min_rate = 15 }))
        assert(mid_pick.id == "PalSphere_Master" and not mid_pick.below_target)

        -- High-level Alpha at full HP: even Exotic is below anti-waste floor (15%).
        local boss_full = { id = "p3", level = 58, hp_ratio = 1.0, boss = true }
        local none, reason, strongest = spheres.choose(boss_full, owned, "PalSphere", { target_rate = 65, min_rate = 15 })
        assert(not none and reason == "rate_too_low" and strongest and strongest.id == "PalSphere_Exotic")

        -- Same Alpha weakened: Exotic is above floor (below target -> flagged below_target, or >= target).
        local boss_low = { id = "p3", level = 58, hp_ratio = 0.05, boss = true }
        local boss_pick = assert(spheres.choose(boss_low, owned, "PalSphere", { target_rate = 65, min_rate = 15 }))
        assert(boss_pick.id == "PalSphere_Exotic" and boss_pick.rate >= 0.15)
    """)


def test_sphere_selector_prefers_native_rates_and_marks_already_selected(lua):
    lua.execute("""
        local spheres = require("SmartUtility.sphere_selector")
        local owned = { PalSphere = 10, PalSphere_Mega = 8, PalSphere_Legend = 4 }
        local pal = {
            id = "p1", level = 50, hp_ratio = 1.0,
            native_rates = { PalSphere = 0.10, PalSphere_Mega = 0.72, PalSphere_Legend = 0.99 },
        }
        local pick = assert(spheres.choose(pal, owned, "PalSphere_Mega", { target_rate = 65, min_rate = 15 }))
        assert(pick.id == "PalSphere_Mega" and pick.exact and pick.already_selected and pick.rate == 0.72)

        -- Fewer than two sphere types owned -> no recommendation.
        local only_one, reason = spheres.choose(pal, { PalSphere_Mega = 8 }, "PalSphere_Mega", {})
        assert(not only_one and reason == "few_spheres")
    """)


def test_sphere_selector_plans_shortest_cycle_direction(lua):
    lua.execute("""
        local spheres = require("SmartUtility.sphere_selector")
        local owned = { "PalSphere", "PalSphere_Mega", "PalSphere_Giga", "PalSphere_Master", "PalSphere_Exotic" }
        local dir, steps = spheres.plan_cycle(owned, "PalSphere", "PalSphere_Exotic")
        assert(dir == "previous" and steps == 1)

        dir, steps = spheres.plan_cycle(owned, "PalSphere", "PalSphere_Giga")
        assert(dir == "next" and steps == 2)

        dir, steps = spheres.plan_cycle(owned, "PalSphere_Giga", "PalSphere_Giga")
        assert(dir == nil and steps == 0)

        assert(spheres.key_caption("Two") == "2")
        assert(spheres.key_caption("E_AccentAigu") == "2")
        assert(spheres.key_caption("V") == "V")
        assert(spheres.key_caption(nil) == "2")
    """)


def test_sphere_tracker_hysteresis_and_manual_override_suppression(lua):
    lua.execute("""
        local tracker = require("SmartUtility.sphere_tracker").new()
        local a = { id = "pal_a", level = 20, hp_ratio = 0.3, point = { X = 0, Y = 0, Z = 100 } }
        local b = { id = "pal_b", level = 40, hp_ratio = 0.3, point = { X = 10, Y = 0, Z = 100 } }

        -- Initial acquisition and grace window on brief ray miss.
        local cur = assert(tracker:update(1.0, a))
        assert(cur.id == "pal_a" and cur.since == 1.0)
        assert(tracker:update(1.2, nil).id == "pal_a")
        assert(not tracker:update(1.3, nil))

        -- Suppress manual override for pal_a expires after duration and clears on target switch.
        tracker:update(2.0, a)
        tracker:suppress("pal_a", 2.0, 4.0)
        assert(tracker:is_suppressed("pal_a", 3.5))
        assert(not tracker:is_suppressed("pal_a", 6.1))

        tracker:suppress("pal_a", 7.0, 4.0)
        tracker:update(7.2, b)
        assert(not tracker:is_suppressed("pal_b", 7.2))
        assert(not tracker:is_suppressed("pal_a", 7.2))
    """)


def test_sphere_prompt_and_direct_jump_on_native_switch(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.globals().main = (scripts / "main.lua").as_posix()
    lua.execute("""
        local spheres = require("SmartUtility.sphere_selector")
        -- Configure host with LoadoutSelectorComponent and 4 owned spheres.
        local owned_order = { "PalSphere", "PalSphere_Mega", "PalSphere_Giga", "PalSphere_Master" }
        local owned_counts = { PalSphere = 20, PalSphere_Mega = 12, PalSphere_Giga = 9, PalSphere_Master = 6 }
        local eq_idx = 1
        local next_hooks = {}
        local orig_register = RegisterHook
        function RegisterHook(path, pre, post)
            if path == "/Script/Pal.PalLoadoutSelectorComponent:ChangeNextBallLoadout" then
                next_hooks[#next_hooks + 1] = { pre = pre, post = post }
                return
            end
            return orig_register(path, pre, post)
        end
        local loadout = obj({
            NowEquipBallItemID = owned_order[eq_idx],
            ChangeNextBallLoadout = function(self)
                eq_idx = (eq_idx % #owned_order) + 1
                self.NowEquipBallItemID = owned_order[eq_idx]
                for _, h in ipairs(next_hooks) do
                    if h.post then h.post(self) elseif h.pre then h.pre(self) end
                end
            end,
            ChangePrevBallLoadout = function(self)
                eq_idx = ((eq_idx - 2) % #owned_order) + 1
                self.NowEquipBallItemID = owned_order[eq_idx]
            end,
        })
        pc.Pawn.LoadoutSelectorComponent = loadout
        pc.PlayerState.GetInventoryData = function()
            return obj({
                CountItemNum = function(_, name)
                    return owned_counts[tostring(name)] or 0
                end,
            })
        end
        -- Verify shortest-path direct jump via adapter helper.
        local adapter = require("SmartUtility.ue4ss_adapter")
        local ctx = assert(adapter.get_context())
        local inv = assert(adapter.sphere_inventory(ctx))
        assert(inv.current == "PalSphere" and inv.counts.PalSphere_Master == 6)

        local player_calls = 0
        assert(adapter.install_sphere_change_hook(function() player_calls = player_calls + 1 end, function() end))

        -- Programmatic step via adapter must not trigger player_calls.
        assert(adapter.step_sphere(inv.loadout, "previous"))
        assert(inv.loadout.NowEquipBallItemID == "PalSphere_Master" and player_calls == 0)

        -- Player-initiated native switch triggers callback once.
        inv.loadout:ChangeNextBallLoadout()
        assert(inv.loadout.NowEquipBallItemID == "PalSphere" and player_calls == 1)
    """)


def test_smart_spheres_settings_and_menu_schema(lua):
    lua.execute("""
        local settings = require("SmartUtility.settings")
        local schema = require("SmartUtility.menu_schema")
        local cfg = assert(settings.resolve({}))
        assert(cfg.smart_spheres == true and cfg.sphere_target_rate == 65 and cfg.sphere_min_rate == 15)
        assert(not settings.resolve({ smart_spheres = "yes" }))
        assert(not settings.resolve({ sphere_target_rate = 10 }))
        assert(not settings.resolve({ sphere_min_rate = 99 }))

        for _, lang in ipairs({ "fr", "en" }) do
            local fields = {}
            for _, section in ipairs(schema.build(lang).sections) do
                for _, opt in ipairs(section.options) do fields[opt.path] = opt end
            end
            assert(fields.smart_spheres and fields.smart_spheres.live)
            assert(fields.sphere_target_rate and fields.sphere_target_rate.dependsOn == "smart_spheres"
                and fields.sphere_target_rate.step == 5)
            assert(fields.sphere_min_rate and fields.sphere_min_rate.dependsOn == "smart_spheres"
                and fields.sphere_min_rate.step == 5)
        end
    """)


def test_main_loop_shows_3d_prompt_jumps_directly_and_respects_manual_cycle(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.globals().main = (scripts / "main.lua").as_posix()
    lua.execute("""
        local owned_order = { "PalSphere", "PalSphere_Mega", "PalSphere_Giga", "PalSphere_Master", "PalSphere_Exotic" }
        local owned_counts = { PalSphere = 25, PalSphere_Mega = 15, PalSphere_Giga = 10, PalSphere_Master = 8, PalSphere_Exotic = 3 }
        local eq_idx = 1
        local next_hooks = {}
        local orig_register = RegisterHook
        function RegisterHook(path, pre, post)
            if path == "/Script/Pal.PalLoadoutSelectorComponent:ChangeNextBallLoadout" then
                next_hooks[#next_hooks + 1] = { pre = pre, post = post }
                return
            end
            return orig_register(path, pre, post)
        end

        local loadout = obj({
            NowEquipBallItemID = owned_order[eq_idx],
            ChangeNextBallLoadout = function(self)
                eq_idx = (eq_idx % #owned_order) + 1
                self.NowEquipBallItemID = owned_order[eq_idx]
                for _, h in ipairs(next_hooks) do
                    if h.post then h.post(self) elseif h.pre then h.pre(self) end
                end
            end,
            ChangePrevBallLoadout = function(self)
                eq_idx = ((eq_idx - 2) % #owned_order) + 1
                self.NowEquipBallItemID = owned_order[eq_idx]
            end,
        })
        pc.Pawn.LoadoutSelectorComponent = loadout
        pc.Pawn.K2_GetActorLocation = function() return { X = 0, Y = 0, Z = 0 } end
        pc.PlayerCameraManager = obj({
            GetCameraLocation = function() return { X = 0, Y = 0, Z = 100 } end,
            GetCameraRotation = function() return { Pitch = 0, Yaw = 0, Roll = 0 } end,
        })
        pc.PlayerState.GetInventoryData = function()
            return obj({
                CountItemNum = function(_, name)
                    return owned_counts[tostring(name)] or 0
                end,
            })
        end

        -- Wild level 32 Pal at 15% HP -> recommends PalSphere_Master (Ultra).
        local wild_pal = obj({
            IsPlayerControlled = function() return false end,
            K2_GetActorLocation = function() return { X = 800, Y = 0, Z = 0 } end,
            GetActorBounds = function(_, _, _, extent) extent.Z = 120 end,
            GetCharacterParameterComponent = function()
                return obj({
                    IsDead = function() return false end,
                    IsOtomo = function() return false end,
                    IsBaseCampPal = function() return false end,
                    GetIndividualParameter = function()
                        return obj({
                            IsDead = function() return false end,
                            GetHP = function() return { Value = 150 } end,
                            GetMaxHP = function() return { Value = 1000 } end,
                            SaveParameter = {
                                CharacterID = "Anubis", Level = 32,
                                OwnerPlayerUId = { A = 0, B = 0, C = 0, D = 0 },
                                BaseCampId = { A = 0, B = 0, C = 0, D = 0 },
                                IsRarePal = false, IsPlayer = false,
                            },
                        })
                    end,
                })
            end,
        })

        local kismet = obj({
            LineTraceSingle = function(_, _, _, _, _, _, _, _, hit)
                hit.ImpactPoint = { X = 800, Y = 0, Z = 100 }
                hit.HitObjectHandle = { Actor = wild_pal }
                return true
            end,
        })
        local layout = obj({
            GetViewportSize = function() return { X = 1920, Y = 1080 } end,
            GetViewportScale = function() return 1 end,
            ProjectWorldLocationToWidgetPosition = function(_, _, _, pos)
                pos.ScreenPosition = { X = 960, Y = 540 }
                return true
            end,
        })
        local prompt_visible, prompt_texts = false, {}
        local orig_find = StaticFindObject
        function StaticFindObject(path)
            if path == "/Script/Engine.Default__KismetSystemLibrary" then return kismet end
            if path == "/Script/UMG.Default__WidgetLayoutLibrary" then return layout end
            if path == "/Script/UMG.Default__WidgetBlueprintLibrary" then
                return obj({
                    Create = function()
                        local root = obj({
                            WidgetTree = obj({}),
                            SetVisibility = function(_, v) prompt_visible = (v == 3) end,
                            AddToViewport = function() end,
                            RemoveFromParent = function() prompt_visible = false end,
                        })
                        return root
                    end,
                })
            end
            return orig_find(path)
        end
        local orig_construct = StaticConstructObject
        function StaticConstructObject(class, outer, name, flags)
            local w = orig_construct(class, outer, name, flags)
            local add = function() return obj({ SetPosition = function() end, SetSize = function() end, SetZOrder = function() end }) end
            w.AddChild = add
            w.AddChildToCanvas = add
            w.SetBrushColor = function() end
            w.SetVisibility = function() end
            w.SetText = function(_, txt) prompt_texts[#prompt_texts + 1] = tostring(txt) end
            w.SetColorAndOpacity = function() end
            w.SetFont = function() end
            w.SetJustification = function() end
            w.SetShadowOffset = function() end
            w.SetBlurStrength = function() end
            return w
        end

        local sample_fn
        function LoopInGameThreadWithDelay(ms, fn)
            if ms == 16 then sample_fn = fn end
        end

        dofile(main)
        assert(sample_fn, "16ms sample loop not registered")
        -- Run initial poll tick to establish session.
        timers[900]()
        -- Run sample tick to raycast wild Pal and show 3D prompt.
        sample_fn()
        assert(prompt_visible, "Expected 3D sphere prompt to be visible on wild Pal")
        local joined = table.concat(prompt_texts, " | ")
        assert(joined:find("Ultra"), "Expected Ultra recommendation in prompt, got: " .. joined)

        -- Player presses native SphereChange (2): native steps PalSphere -> Mega,
        -- then mod jumps directly along shortest path to Master (Ultra).
        loadout:ChangeNextBallLoadout()
        for _ = 1, 5 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Master",
            "Expected direct jump to PalSphere_Master, got " .. tostring(loadout.NowEquipBallItemID))
        -- Prompt hides once recommended sphere is equipped.
        for _ = 1, 10 do sample_fn() end
        assert(not prompt_visible, "Expected prompt to hide once recommended sphere is equipped")

        -- Player presses 2 again manually to step away from recommendation (Master -> Exotic).
        loadout:ChangeNextBallLoadout()
        for _ = 1, 12 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Exotic",
            "Manual press when already on recommended sphere must cycle freely")
        assert(not prompt_visible, "Manual override should suppress re-prompting on the same Pal")
    """)


def test_reticle_scan_finds_wild_pal_when_ray_passes_through_to_cliff(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter = require("SmartUtility.ue4ss_adapter")
        local cliff = obj({ GetClass = function() return obj({ GetFName = function() return "StaticMeshActor" end }) end })
        local function make_wild(x, species)
            return obj({
                bHidden = false,
                IsActorBeingDestroyed = function() return false end,
                IsPlayerControlled = function() return false end,
                K2_GetActorLocation = function() return { X = x, Y = 0, Z = 0 } end,
                GetActorBounds = function(_, _, _, extent) extent.Z = 100 end,
                GetCharacterParameterComponent = function()
                    return obj({
                        IsDead = function() return false end,
                        IsOtomo = function() return false end,
                        IsBaseCampPal = function() return false end,
                        GetIndividualParameter = function()
                            return obj({
                                IsDead = function() return false end,
                                GetHP = function() return { Value = 300 } end,
                                GetMaxHP = function() return { Value = 1000 } end,
                                SaveParameter = {
                                    CharacterID = species, Level = 28,
                                    OwnerPlayerUId = { A = 0, B = 0, C = 0, D = 0 },
                                    BaseCampId = { A = 0, B = 0, C = 0, D = 0 },
                                    IsRarePal = false, IsPlayer = false,
                                },
                            })
                        end,
                    })
                end,
            })
        end

        local front_pal = make_wild(900, "Kitsunebi")
        local behind_cliff_pal = make_wild(2400, "Anubis")
        local all_pals = { front_pal }

        local orig_find_all = FindAllOf
        function FindAllOf(name)
            if name == "PalCharacter" then return all_pals end
            return orig_find_all(name)
        end

        local cliff_x = 1800
        local kismet = obj({
            LineTraceSingle = function(_, _, start, finish, _, _, _, _, hit)
                if finish.X > cliff_x then
                    hit.ImpactPoint = { X = cliff_x, Y = 0, Z = 50 }
                    hit.HitObjectHandle = { Actor = cliff }
                    return true
                end
                return false
            end,
        })
        local layout = obj({
            GetViewportSize = function() return { X = 1920, Y = 1080 } end,
            GetViewportScale = function() return 1 end,
            ProjectWorldLocationToWidgetPosition = function(_, _, _, pos)
                pos.ScreenPosition = { X = 975, Y = 545 }
                return true
            end,
        })
        local orig_find = StaticFindObject
        function StaticFindObject(path)
            if path == "/Script/Engine.Default__KismetSystemLibrary" then return kismet end
            if path == "/Script/UMG.Default__WidgetLayoutLibrary" then return layout end
            return orig_find(path)
        end
        pc.Pawn.K2_GetActorLocation = function() return { X = 0, Y = 0, Z = 0 } end
        pc.PlayerCameraManager = obj({
            GetCameraLocation = function() return { X = 0, Y = 0, Z = 100 } end,
            GetCameraRotation = function() return { Pitch = 0, Yaw = 0, Roll = 0 } end,
        })

        local ctx = assert(adapter.get_context())
        -- 1) Camera ray hits cliff at 18m behind the 9m Pal -> reticle scan finds front_pal.
        local hit = assert(adapter.sphere_target(ctx))
        assert(hit.species_id == "Kitsunebi")

        -- 2) Pal located behind the 18m cliff at 24m is rejected as occluded.
        adapter.clear_resource_cache()
        all_pals = { behind_cliff_pal }
        assert(adapter.sphere_target(ctx) == nil)
    """)


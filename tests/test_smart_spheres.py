from test_session import setup_host


def test_sphere_selector_picks_cheapest_above_target_and_blocks_waste(lua):
    lua.execute("""
        local spheres = require("SmartUtility.sphere_selector")
        local owned = { PalSphere = 20, PalSphere_Giga = 15, PalSphere_Master = 10, PalSphere_Exotic = 5 }

        local low = { id = "p1", level = 4, hp_ratio = 0.2 }
        local pick = assert(spheres.choose(low, owned, "PalSphere_Master",
            { target_rate = 65, min_rate = 15, bonuses = { lifmunk_level = 4 } }))
        assert(pick.id == "PalSphere" and not pick.below_target and not pick.already_selected)

        local mid = { id = "p2", level = 32, hp_ratio = 0.15 }
        local mid_pick = assert(spheres.choose(mid, owned, "PalSphere", { target_rate = 65, min_rate = 15 }))
        assert(mid_pick.id == "PalSphere_Master" and not mid_pick.below_target)

        local boss_full = { id = "p3", level = 58, hp_ratio = 1.0, boss = true }
        local none, reason, strongest = spheres.choose(boss_full, owned, "PalSphere", { target_rate = 65, min_rate = 15 })
        assert(not none and reason == "rate_too_low" and strongest and strongest.id == "PalSphere_Exotic")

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
        assert(spheres.key_caption("A") == "A")
        assert(spheres.key_caption(nil) == "2")
    """)


def test_sphere_tracker_hysteresis_and_manual_override_suppression(lua):
    lua.execute("""
        local tracker = require("SmartUtility.sphere_tracker").new()
        local a = { id = "pal_a", level = 20, hp_ratio = 0.3, point = { X = 0, Y = 0, Z = 100 } }
        local b = { id = "pal_b", level = 40, hp_ratio = 0.3, point = { X = 10, Y = 0, Z = 100 } }

        local cur = assert(tracker:update(1.0, a))
        assert(cur.id == "pal_a" and cur.since == 1.0)
        assert(tracker:update(1.2, nil).id == "pal_a")
        assert(not tracker:update(1.3, nil))

        tracker:update(2.0, a)
        tracker:suppress("pal_a", 2.0, 4.0)
        assert(tracker:is_suppressed("pal_a", 3.5))
        assert(not tracker:is_suppressed("pal_a", 6.1))

        tracker:suppress("pal_a", 7.0, 4.0)
        tracker:update(7.2, b)
        assert(not tracker:is_suppressed("pal_b", 7.2))
        assert(not tracker:is_suppressed("pal_a", 7.2))
    """)


def test_adapter_reads_inventory_and_steps_spheres(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local owned_order = { "PalSphere", "PalSphere_Mega", "PalSphere_Giga", "PalSphere_Master" }
        local owned_counts = { PalSphere = 20, PalSphere_Mega = 12, PalSphere_Giga = 9, PalSphere_Master = 6 }
        local eq_idx = 1
        local loadout = obj({
            NowEquipBallItemID = owned_order[eq_idx],
            ChangeNextBallLoadout = function(self)
                eq_idx = (eq_idx % #owned_order) + 1
                self.NowEquipBallItemID = owned_order[eq_idx]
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
        local adapter = require("SmartUtility.ue4ss_adapter")
        local ctx = assert(adapter.get_context())
        local inv = assert(adapter.sphere_inventory(ctx, true))
        assert(inv.current == "PalSphere" and inv.counts.PalSphere_Master == 6)
        assert(adapter.current_sphere(ctx) == "PalSphere")
        assert(adapter.step_sphere(inv.loadout, "previous"))
        assert(adapter.current_sphere(ctx) == "PalSphere_Master")
        owned_counts.PalSphere_Master = 0
        adapter.invalidate_sphere_stock()
        assert(not adapter.sphere_inventory(ctx).counts.PalSphere_Master)
        local quantity = 3
        local shared = {}
        ModRef = {GetSharedVariable=function(_, k) return shared[k] end,
                  SetSharedVariable=function(_, k, v) shared[k]=v end}
        local stock = require("SLib.sphere_stock")
        stock.publish("Example.stock", ctx)
        package.loaded["Example.stock"] = function(owner)
            assert(owner == ctx)
            return { PalSphere_Master = quantity, PalSphere = 23 }
        end
        local combined = assert(adapter.sphere_inventory(ctx))
        assert(combined.counts.PalSphere == 23 and combined.counts.PalSphere_Master == 3)
        assert(#combined.owned == 2 and combined.owned[1] == "PalSphere")
        quantity = 0
        assert(not adapter.sphere_inventory(ctx).counts.PalSphere_Master)
        stock.publish("Example.stock", nil)
        assert(adapter.sphere_inventory(ctx).counts.PalSphere == 20)
        stock.publish("Example.stock", ctx)
        package.loaded["Example.stock"] = function() error("unknown owner") end
        assert(adapter.sphere_inventory(ctx) == nil)
        stock.publish("Example.stock", nil)
        assert(adapter.sphere_inventory(ctx).counts.PalSphere == 20)
        ctx.inv_data.CountItemNum = function() error("unreadable inventory") end
        assert(adapter.sphere_inventory(ctx, true) == nil)
        assert(adapter.sphere_inventory(ctx) == nil)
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


def test_main_loop_detects_cpp_sphere_switch_without_hooks_or_findallof(lua, tmp_path):
    scripts = setup_host(lua, tmp_path)
    lua.globals().main = (scripts / "main.lua").as_posix()
    lua.execute("""
        local owned_order = { "PalSphere", "PalSphere_Mega", "PalSphere_Giga", "PalSphere_Master", "PalSphere_Exotic" }
        local owned_counts = { PalSphere = 25, PalSphere_Mega = 15, PalSphere_Giga = 10, PalSphere_Master = 8, PalSphere_Exotic = 3 }
        local eq_idx = 1

        -- Simulate native C++ sphere cycling that never enters UE4SS ProcessEvent hooks.
        local loadout = obj({
            NowEquipBallItemID = owned_order[eq_idx],
            ChangeNextBallLoadout = function(self)
                eq_idx = (eq_idx % #owned_order) + 1
                self.NowEquipBallItemID = owned_order[eq_idx]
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

        local orig_find_all = FindAllOf
        function FindAllOf(name)
            assert(name ~= "PalCharacter", "Gameplay scan must never call FindAllOf('PalCharacter')")
            return orig_find_all(name)
        end

        local wild_pal = obj({
            bHidden = false,
            IsActorBeingDestroyed = function() return false end,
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
            SphereTraceMultiForObjects = function(_, _, _, _, _, _, _, _, _, hits)
                hits[1] = { ImpactPoint = { X = 800, Y = 0, Z = 100 }, HitObjectHandle = { Actor = wild_pal } }
                return true
            end,
            LineTraceSingle = function() return false end,
        })
        local layout = obj({
            GetViewportSize = function() return { X = 1920, Y = 1080 } end,
            GetViewportScale = function() return 1 end,
            ProjectWorldLocationToWidgetPosition = function(_, _, _, pos)
                pos.ScreenPosition = { X = 960, Y = 540 }
                return true
            end,
        })
        local prompt_visible, prompt_texts, prompt_pos, loaded_icon = false, {}, nil, nil
        local orig_find_first = FindFirstOf
        function FindFirstOf(name)
            if name == "PalItemIDManager" then
                return obj({
                    GetStaticItemData = function(_, id)
                        return obj({ IconTexture = "Tex:" .. tostring(id) })
                    end,
                })
            end
            return orig_find_first(name)
        end
        local orig_find = StaticFindObject
        function StaticFindObject(path)
            if path == "/Script/Engine.Default__KismetSystemLibrary" then return kismet end
            if path == "/Script/UMG.Default__WidgetLayoutLibrary" then return layout end
            if path == "/Script/UMG.Default__WidgetBlueprintLibrary" then
                return obj({
                    Create = function()
                        return obj({
                            WidgetTree = obj({}),
                            SetVisibility = function(_, v) prompt_visible = (v == 3) end,
                            AddToViewport = function() end,
                            RemoveFromParent = function() prompt_visible = false end,
                        })
                    end,
                })
            end
            return orig_find(path)
        end
        local slot_count = 0
        local orig_construct = StaticConstructObject
        function StaticConstructObject(class, outer, name, flags)
            local w = orig_construct(class, outer, name, flags)
            local add = function(_, _, _)
                slot_count = slot_count + 1
                local is_row = slot_count == 1
                return obj({
                    SetPosition = function(_, p) if is_row then prompt_pos = p end end,
                    SetSize = function() end,
                    SetZOrder = function() end,
                })
            end
            w.AddChild = add
            w.AddChildToCanvas = add
            w.SetBrushColor = function() end
            w.SetBrushFromSoftTexture = function(_, tex) loaded_icon = tostring(tex) end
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
        timers[900]()
        sample_fn()
        assert(prompt_visible, "Expected 3D sphere prompt to be visible on wild Pal")
        assert(loaded_icon == "Tex:PalSphere_Master", "Expected native sphere icon, got: " .. tostring(loaded_icon))
        local joined = table.concat(prompt_texts, " | ")
        assert(joined:find("%%"), "Expected capture rate percentage in prompt, got: " .. joined)
        assert(not joined:find("Ultra") and not joined:find("×"),
            "Expected icon-only prompt without name or stock count, got: " .. joined)
        assert(prompt_pos and prompt_pos.Y >= 546, "Expected prompt positioned below Pal feet")

        owned_counts.PalSphere = 0
        loadout:ChangeNextBallLoadout()
        for _ = 1, 12 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Mega", "Exhaustion must not trigger another jump")
        owned_counts.PalSphere = 25
        require("SmartUtility.ue4ss_adapter").invalidate_sphere_stock()
        loadout:ChangePrevBallLoadout()
        for _ = 1, 5 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Master")
        -- Reacquire from the first type after the native change.
        eq_idx = 1
        loadout.NowEquipBallItemID = owned_order[1]
        for _ = 1, 12 do sample_fn() end
        require("SmartUtility.smart_spheres").reset()
        timers[900]()
        sample_fn()
        -- C++ advances PalSphere -> PalSphere_Mega without firing a Lua hook.
        loadout:ChangeNextBallLoadout()
        for _ = 1, 5 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Master",
            "Expected direct jump to PalSphere_Master, got " .. tostring(loadout.NowEquipBallItemID))
        for _ = 1, 12 do sample_fn() end
        assert(not prompt_visible, "Expected prompt to hide once recommended sphere is equipped")

        -- Player presses A again manually to step away from recommendation (Master -> Exotic).
        loadout:ChangeNextBallLoadout()
        for _ = 1, 14 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Exotic",
            "Manual press when already on recommended sphere must cycle freely")
        assert(not prompt_visible, "Manual override should suppress re-prompting on the same Pal")
    """)


def test_sweep_and_overlap_detect_pal_in_front_of_cliff_and_reject_occluded(lua, tmp_path):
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
        local far_pal = make_wild(9000, "JetDragon")
        local behind_cliff_pal = make_wild(2400, "Anubis")
        local sweep_actors = { front_pal }
        local sweep_enabled = true
        local cliff_x = 1800

        local kismet = obj({
            SphereTraceMultiForObjects = function(_, _, _, _, _, _, _, _, _, hits)
                if not sweep_enabled then error("unavailable") end
                if #sweep_actors == 0 then return false end
                for i, a in ipairs(sweep_actors) do
                    local loc = a:K2_GetActorLocation()
                    hits[i] = { ImpactPoint = loc, HitObjectHandle = { Actor = a } }
                end
                return true
            end,
            SphereOverlapActors = function(_, _, _, _, _, _, _, out)
                for i, a in ipairs(sweep_actors) do out[i] = a end
                return #sweep_actors > 0
            end,
            LineTraceSingle = function(_, _, _, finish, _, _, _, _, hit)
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
        -- 1) Sweep finds front_pal in front of the 18m cliff, anchored below center.
        local found = assert(adapter.sphere_target(ctx))
        assert(found.species_id == "Kitsunebi" and found.point.Z < 0)
        -- 2) Sweep detects distant Pals up to 120m when clear of obstacles.
        cliff_x = 15000
        sweep_actors = { far_pal }
        assert(assert(adapter.sphere_target(ctx)).species_id == "JetDragon")
        cliff_x = 1800
        -- 3) Sweep rejects pal hidden behind the 18m cliff.
        sweep_actors = { behind_cliff_pal }
        assert(adapter.sphere_target(ctx) == nil)
        -- 3) Overlap fallback also finds front_pal and rejects occluded pal without FindAllOf.
        sweep_enabled = false
        sweep_actors = { front_pal }
        assert(assert(adapter.sphere_target(ctx)).species_id == "Kitsunebi")
        sweep_actors = { behind_cliff_pal }
        assert(adapter.sphere_target(ctx) == nil)
    """)


def test_palworld_11_spheres_use_localized_names_and_capture_levels(lua):
    lua.execute("""
        local spheres=require("SmartUtility.sphere_selector")
        local t=require("SmartUtility.i18n").t
        for _,entry in ipairs({
            {"PalSphere_Tera", "Hyper", "Hyper", 27},
            {"PalSphere_Ancient_1", "Astrale", "Sol", 58},
            {"PalSphere_Ancient_2", "Antique", "Ancient", 64},
        }) do
            local sphere=assert(spheres.find(entry[1]))
            assert(t("fr",sphere.key)==entry[2] and t("en",sphere.key)==entry[3])
            assert(sphere.power==entry[4])
        end
    """)

import pytest

from fake_engine import setup_host


def test_sphere_selector_picks_cheapest_above_target_or_strongest_in_stock(lua):
    lua.execute("""
        local spheres = require("SmartUtilities.sphere_selector")
        local owned = { PalSphere = 20, PalSphere_Giga = 15, PalSphere_Master = 10, PalSphere_Exotic = 5 }

        local low = { id = "p1", level = 4, hp_ratio = 0.2 }
        local estimate, calls = spheres.estimate_rate, 0
        spheres.estimate_rate = function(...)
            calls = calls + 1
            return estimate(...)
        end
        local pick = assert(spheres.choose(low, owned, "PalSphere_Master",
            { target_rate = 65, bonuses = { lifmunk_level = 4 } }))
        assert(pick.id == "PalSphere" and not pick.below_target and not pick.already_selected)
        assert(calls == 1 and #pick.owned == 4 and pick.owned[4] == "PalSphere_Exotic")

        local mid = { id = "p2", level = 32, hp_ratio = 0.15 }
        local mid_pick = assert(spheres.choose(mid, owned, "PalSphere", { target_rate = 65 }))
        assert(mid_pick.id == "PalSphere_Master" and not mid_pick.below_target)

        local boss_full = { id = "p3", level = 58, hp_ratio = 1.0, boss = true }
        local strongest = spheres.choose(boss_full, owned, "PalSphere", { target_rate = 65 })
        assert(strongest.below_target and strongest.rate < 0.15 and strongest.id == "PalSphere_Exotic")

        local boss_low = { id = "p3", level = 58, hp_ratio = 0.05, boss = true }
        local boss_pick = assert(spheres.choose(boss_low, owned, "PalSphere", { target_rate = 65 }))
        assert(boss_pick.id == "PalSphere_Exotic" and boss_pick.rate >= 0.15)
    """)


def test_sphere_selector_prefers_native_rates_and_marks_already_selected(lua):
    lua.execute("""
        local spheres = require("SmartUtilities.sphere_selector")
        local owned = { PalSphere = 10, PalSphere_Mega = 8, PalSphere_Legend = 4 }
        local pal = {
            id = "p1", level = 50, hp_ratio = 1.0,
            native_rates = { PalSphere = 0.10, PalSphere_Mega = 0.72, PalSphere_Legend = 0.99 },
        }
        local pick = assert(spheres.choose(pal, owned, "PalSphere_Mega", { target_rate = 65 }))
        assert(pick.id == "PalSphere_Mega" and pick.exact and pick.already_selected and pick.rate == 0.72)

        local only_one = spheres.choose(pal, { PalSphere_Mega = 8 }, "PalSphere_Mega", {})
        assert(only_one.already_selected and only_one.rate == 0.72)
        assert(not spheres.choose(pal, {}, "PalSphere", {}))
        local tiny = spheres.estimate_rate({ level = 70, boss = true }, spheres.find("PalSphere"))
        assert(tiny > 0 and tiny < 0.01)
    """)


def test_sphere_selector_plans_shortest_cycle_direction(lua):
    lua.execute("""
        local spheres = require("SmartUtilities.sphere_selector")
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


def test_sphere_tracker_respects_manual_override_until_a_different_target(lua):
    lua.execute("""
        local tracker = require("SLib.targets").new()
        local a = { id = "pal_a", level = 20, hp_ratio = 0.3, point = { X = 0, Y = 0, Z = 100 } }
        local b = { id = "pal_b", level = 40, hp_ratio = 0.3, point = { X = 10, Y = 0, Z = 100 } }

        local cur = assert(tracker:update(1.0, a))
        assert(cur.id == "pal_a" and cur.since == 1.0)
        assert(not tracker:update(1.2, nil))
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


def test_current_sphere_only_resolves_the_rider_on_controller_fallback(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter = require("SmartUtilities.ue4ss_adapter")
        local ctx = assert(adapter.get_context())
        local controller = obj({NowEquipBallItemID="PalSphere"})
        local rider = obj({LoadoutSelectorComponent=obj({NowEquipBallItemID="PalSphere_Mega"})})
        ctx.pawn.LoadoutSelectorComponent = obj({NowEquipBallItemID="PalSphere_Giga"})
        pc.Pawn = obj({LoadoutSelectorComponent=controller})
        local reads = 0
        function pc:GetDefaultPlayerCharacter() reads = reads + 1 return rider end
        function pc:GetLoadoutSelectorComponent() return controller end
        local function check(expected, count)
            local id, selector, address = adapter.current_sphere(ctx)
            assert(id == expected.NowEquipBallItemID and selector == expected)
            assert(address == expected:GetAddress() and reads == count)
        end
        check(controller, 0)
        function pc:GetLoadoutSelectorComponent() return {IsValid=function() return false end} end
        check(rider.LoadoutSelectorComponent, 1)
        rider = nil
        check(ctx.pawn.LoadoutSelectorComponent, 2)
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
        local adapter = require("SmartUtilities.ue4ss_adapter")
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
        local settings = require("SmartUtilities.settings")
        local schema = require("SmartUtilities.menu_schema")
        local cfg = assert(settings.resolve({}))
        assert(cfg.smart_spheres == true and cfg.sphere_target_rate == 65 and cfg.sphere_min_rate == nil)
        assert(not settings.resolve({ smart_spheres = "yes" }))
        assert(not settings.resolve({ sphere_target_rate = 10 }))
        assert(settings.resolve({ sphere_min_rate = 99 }).sphere_min_rate == nil)

        for _, lang in ipairs({ "fr", "en" }) do
            local fields = {}
            for _, section in ipairs(schema.build(lang).sections) do
                for _, opt in ipairs(section.options) do fields[opt.path] = opt end
            end
            assert(fields.smart_spheres and fields.smart_spheres.live)
            assert(fields.sphere_target_rate and fields.sphere_target_rate.dependsOn == "smart_spheres"
                and fields.sphere_target_rate.step == 5)
            assert(fields.sphere_min_rate == nil)
        end
    """)


@pytest.mark.parametrize("rate", [0.30, 0.01, 0.009, 0])
def test_smart_spheres_shows_strongest_in_prompt_and_diagnostic(lua, rate):
    lua.globals().best_rate = rate
    lua.execute("""
        local settings = require("SmartUtilities.settings")
        local cfg = assert(settings.resolve({ sphere_target_rate = 65 }))
        local target = { id = "pal", native_rates = { PalSphere = 0.005, PalSphere_Mega = best_rate } }
        local inventory = {
            current = "PalSphere", owned = { "PalSphere", "PalSphere_Mega" },
            counts = { PalSphere = 10, PalSphere_Mega = 10 },
        }
        package.loaded["SmartUtilities.ue4ss_adapter"] = {
            sphere_target = function() return target end,
            sphere_inventory = function() return inventory end,
            cursor_menu_open = function() return false end,
        }
        local displayed
        package.loaded["SmartUtilities.sphere_prompt"] = {
            show = function(_, choice)
                displayed = choice
                return true
            end,
            hide = function() displayed = nil end,
        }
        local last_log
        function print(message) last_log = message end

        local smart = require("SmartUtilities.smart_spheres")
        local ctx = {}
        smart.sample(ctx, cfg, "en", function() return false end)
        smart.report(ctx, cfg)
        assert(displayed and displayed.id == "PalSphere_Mega" and displayed.below_target)
        assert(displayed.rate == best_rate and displayed.exact)
        assert(last_log:find("recommended=PalSphere_Mega", 1, true))
    """)


@pytest.mark.parametrize("binding", ["-", "TWO", "R"])
def test_native_gauge_prompt_tracks_visibility_and_cpp_sphere_switches(lua, tmp_path, binding):
    scripts = setup_host(lua, tmp_path)
    lua.globals().main = (scripts / "main.lua").as_posix()
    lua.globals().binding = binding
    lua.execute("""
        local config=require("config")
        config.mode_sphere, config.key_sphere = "custom", binding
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

        local kismet = obj({ LineTraceSingle = function() return false end })
        local visible, row, prompt_pos = false, nil, nil
        local panel = obj({ AddChildToCanvas = function(_, child)
            row = child
            return obj({
                SetAnchors = function() end, SetAlignment = function() end,
                SetPosition = function(_, p) prompt_pos = p end,
                SetSize = function() end, SetZOrder = function() end,
            })
        end })
        local gauge = obj({
            GetOwningPlayer = function() return pc end,
            IsVisible = function() return true end,
            WidgetTree = obj({ RootWidget = panel }),
            BPPalTextBlock_HP = obj({ Font = {} }),
            Image_Base = obj({ Brush = {}, ColorAndOpacity = {} }), Image_Frame = obj({ Brush = {}, ColorAndOpacity = {} }),
        })
        local plate = obj({ IsVisible = function() return visible end, WBP_EnemyGauge = gauge })
        local canvas = obj({
            GetOwningPlayer = function() return pc end, IsVisible = function() return true end,
            DisplayedPalGaugeMap = { ForEach = function(_, visit) visit(wild_pal, plate) end },
        })
        local find = FindAllOf
        function FindAllOf(class)
            if class == "WBP_PalNPCHPGaugeCanvas_C" then return { canvas } end
            return find(class)
        end
        local layout = obj({
            GetViewportSize = function() return { X = 1920, Y = 1080 } end,
            GetViewportScale = function() return 1 end,
            ProjectWorldLocationToWidgetPosition = function(_, _, _, pos)
                pos.ScreenPosition = { X = 960, Y = 540 }
                return true
            end,
        })
        local prompt_texts, loaded_icon, check, key_widget = {}, nil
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
            if path:find("T_prt_mission_check", 1, true) then return obj({}) end
            if path == "/Script/Engine.Default__KismetSystemLibrary" then return kismet end
            if path == "/Script/UMG.Default__WidgetLayoutLibrary" then return layout end
            return orig_find(path)
        end
        local orig_construct = StaticConstructObject
        function StaticConstructObject(class, outer, name, flags)
            local w = orig_construct(class, outer, name, flags)
            w.ForceLayoutPrepass = function() end
            w.GetDesiredSize = function() return { X = 24 } end
            w.SetRenderScale = function() end
            w.AddChildToCanvas = function(_, child)
                child.Slot = obj({ SetAutoSize = function() end, SetAnchors = function() end, SetAlignment = function() end,
                    SetPosition = function() end, SetSize = function() end, SetZOrder = function() end })
                return child.Slot
            end
            w.SetBrushFromTexture = function(self) check = self end
            w.SetBrush = function() end
            w.RemoveFromParent = function(self) self.visible = false end
            w.SetBrushColor = function() end
            w.SetBrushFromSoftTexture = function(_, tex) loaded_icon = tostring(tex) end
            w.SetVisibility = function(self, v) self.visible = v == 3 end
            w.SetText = function(self, txt)
                prompt_texts[#prompt_texts + 1] = tostring(txt)
                if tostring(txt) == "R" or tostring(txt) == "2" then key_widget = self end
            end
            w.SetColorAndOpacity = function() end
            w.SetFont = function(self, font) self.Font = font end
            w.SetRenderOpacity = function() end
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
        assert(not row, "No detached prompt before the nameplate appears")
        visible = true
        local sync = hooks["/Game/Pal/Blueprint/UI/NPCHPGauge/WBP_PalNPCHPGaugeCanvas."
            .. "WBP_PalNPCHPGaugeCanvas_C:Update Visibility Pal HPGauges"]
        assert(sync, "Missing native gauge update hook")
        sync(canvas)
        assert(row and row.visible, "The native update must not wait for the next input sample")
        visible = false
        sample_fn()
        assert(not row.visible, "No grace period after the native gauge closes")
        visible = true
        sample_fn()
        assert(row.visible, "Reopen immediately even during the inventory cooldown")
        assert(loaded_icon == "Tex:PalSphere_Master", "Expected native sphere icon, got: " .. tostring(loaded_icon))
        local joined = table.concat(prompt_texts, " | ")
        assert(joined:find("≈ 86%%"), "Expected capture rate percentage in prompt, got: " .. joined)
        assert(not joined:find("Ultra") and not joined:find("×"),
            "Expected icon-only prompt without name or stock count, got: " .. joined)
        assert(prompt_pos and prompt_pos.Y > 30, "Place the row below the native HP bar")

        if binding == "R" then
            assert(joined:find("R"), joined)
            loadout:ChangeNextBallLoadout()
            for _=1,14 do sample_fn() end
            assert(row.visible and eq_idx==2)
            keys.R,keys.LeftAlt=true,true
            sample_fn()
            keys.LeftAlt=false
            sample_fn()
            assert(eq_idx==2 and row.visible)
            keys.R=false
            sample_fn()
            keys.R=true
            sync(canvas)
            assert(eq_idx==2)
            for _=1,5 do sample_fn() end
            assert(eq_idx==4 and row.visible and check.visible and not key_widget.visible)
            keys.R=false
            loadout:ChangeNextBallLoadout()
            for _=1,14 do sample_fn() end
            assert(eq_idx==5 and row.visible and not check.visible and key_widget.visible)
            return
        end
        owned_counts.PalSphere = 0
        loadout:ChangeNextBallLoadout()
        for _ = 1, 12 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Mega", "Exhaustion must not trigger another jump")
        owned_counts.PalSphere = 25
        require("SmartUtilities.ue4ss_adapter").invalidate_sphere_stock()
        loadout:ChangePrevBallLoadout()
        for _ = 1, 5 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Master")
        -- Reacquire from the first type after the native change.
        eq_idx = 1
        loadout.NowEquipBallItemID = owned_order[1]
        for _ = 1, 12 do sample_fn() end
        require("SmartUtilities.smart_spheres").reset()
        timers[900]()
        sample_fn()
        -- C++ advances PalSphere -> PalSphere_Mega without firing a Lua hook.
        loadout:ChangeNextBallLoadout()
        for _ = 1, 5 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Master",
            "Expected direct jump to PalSphere_Master, got " .. tostring(loadout.NowEquipBallItemID))
        for _ = 1, 12 do sample_fn() end
        assert(row.visible and check.visible and not key_widget.visible, "Show check instead of key")

        -- Player presses A again manually to step away from recommendation (Master -> Exotic).
        loadout:ChangeNextBallLoadout()
        for _ = 1, 14 do sample_fn() end
        assert(loadout.NowEquipBallItemID == "PalSphere_Exotic",
            "Manual press when already on recommended sphere must cycle freely")
        assert(row.visible and not check.visible and not key_widget.visible, "Show only the icon and rate during manual cycling")
        loadout:ChangeNextBallLoadout()
        for _ = 1, 14 do sample_fn() end
        assert(row.visible and eq_idx == 1, "The next press must still cycle freely")
        for _,id in ipairs(owned_order) do owned_counts[id] = 0 end
        owned_counts.PalSphere = 3
        require("SmartUtilities.ue4ss_adapter").invalidate_sphere_stock()
        for _ = 1, 14 do sample_fn() end
        assert(row.visible and check.visible and loaded_icon == "Tex:PalSphere")
    """)


def test_sphere_target_follows_visible_local_gauges_and_rejects_occluded_pals(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local adapter = require("SmartUtilities.ue4ss_adapter")
        local cliff = obj({ GetClass = function() return obj({ GetFName = function() return "StaticMeshActor" end }) end })
        local hp = 695000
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
                                GetHP = function() return { Value = hp } end,
                                GetMaxHP = function() return 695 end,
                                GetMaxHP_withBuff = function() return { Value = 695000 } end,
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
        local cliff_x = 1800
        local function gauge(visible)
            return obj({ IsVisible = function() return visible end, WBP_EnemyGauge = obj({ IsVisible = function() return true end }) })
        end
        -- Steam 27199634, level 4 Lifmunk and a basic Pal Sphere.
        local observed = { [695000] = 64.268538, [347500] = 88.116623, [69500] = 93.779166 }
        local prism = obj({
            GetOwner = function() return pc.Pawn end,
        })
        local balls = { PalSphere = prism }
        pc.Pawn.LoadoutSelectorComponent = obj({
            GetPalSphereActorMap = function() return balls end,
        })
        local reticle = obj({
            GetOwningPlayer = function() return pc end,
            GetAimingDisplayPercent = function(_, ball, pal, out)
                if ball == prism and pal == front_pal then out.Rate = observed[hp] end
            end,
        })
        local near, far = gauge(true), gauge(false)
        local entries = { [front_pal] = near, [far_pal] = far }
        local canvas = obj({
            GetOwningPlayer = function() return pc end,
            IsVisible = function() return true end,
            DisplayedPalGaugeMap = { ForEach = function(_, visit)
                for actor, widget in pairs(entries) do visit(actor, widget) end
            end },
        })
        local find = FindAllOf
        function FindAllOf(class)
            if class == "WBP_PalNPCHPGaugeCanvas_C" then
                return { obj({ GetOwningPlayer = function() return nil end }), canvas }
            end
            if class == "WBP_CaptureReticle_C" then return { reticle } end
            assert(class ~= "BP_CapturePrism_C", "Use the local loadout")
            return find(class)
        end
        local kismet = obj({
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
            ProjectWorldLocationToWidgetPosition = function(_, _, point, pos)
                pos.ScreenPosition = { X = point.X == 9000 and 960 or 975, Y = 545 }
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
        local sorts, sort = 0, table.sort
        function table.sort(...)
            sorts = sorts + 1
            return sort(...)
        end
        local found = assert(adapter.sphere_target(ctx))
        assert(found.species_id == "Kitsunebi" and found.gauge == near.WBP_EnemyGauge)
        assert(sorts == 0)
        local spheres = require("SmartUtilities.sphere_selector")
        local format = require("SmartUtilities.sphere_prompt").rate_text
        for _, sample in ipairs({ {695000, 1, 64}, {347500, 0.5, 88}, {69500, 0.1, 94} }) do
            hp = sample[1]
            local pal = assert(adapter.sphere_target(ctx))
            assert(pal.hp_ratio == sample[2], tostring(pal.hp_ratio))
            local pick = spheres.choose(pal, { PalSphere = 1 }, "PalSphere")
            assert(pick.exact and format("en", pick.rate, pick.exact) == sample[3] .. "%")
        end
        balls = {}
        assert(not spheres.choose(adapter.sphere_target(ctx), { PalSphere = 1 }, "PalSphere").exact)
        balls = { PalSphere = prism }
        assert(spheres.choose(adapter.sphere_target(ctx), { PalSphere = 1 }, "PalSphere").exact)
        prism.GetOwner = function() return front_pal end
        local fallback = spheres.choose(adapter.sphere_target(ctx), { PalSphere = 1 }, "PalSphere")
        assert(not fallback.exact, "A foreign prism cannot supply the rate")
        hp = 695000
        local full = spheres.choose(adapter.sphere_target(ctx), { PalSphere = 1 }, "PalSphere")
        assert(not full.exact and full.rate < fallback.rate, "The estimate must respond to HP loss")
        entries[front_pal] = gauge(false)
        assert(not adapter.sphere_target(ctx), "Hidden nameplates cannot offer a switch")
        cliff_x = 15000
        entries[far_pal] = gauge(true)
        assert(assert(adapter.sphere_target(ctx)).species_id == "JetDragon")
        entries[front_pal] = near
        sorts = 0
        local centered = adapter.sphere_target(ctx, nil, found)
        assert(centered.species_id == "JetDragon" and sorts == 1)
        for i=1,100 do assert(adapter.sphere_target(ctx, nil, centered) == centered) end
        assert(sorts == 1)
        local project = layout.ProjectWorldLocationToWidgetPosition
        function layout:ProjectWorldLocationToWidgetPosition(_, _, pos)
            pos.ScreenPosition = { X = 975, Y = 545 }
            return true
        end
        local tied = assert(adapter.sphere_target(ctx))
        assert(adapter.sphere_target(ctx, nil, tied) == tied and sorts == 3)
        layout.ProjectWorldLocationToWidgetPosition = project
        entries[far_pal] = gauge(true)
        local replaced = assert(adapter.sphere_target(ctx, nil, centered))
        assert(replaced ~= centered and replaced.gauge == entries[far_pal].WBP_EnemyGauge and sorts == 4)
        cliff_x = 1800
        assert(adapter.sphere_target(ctx, nil, found).species_id == "Kitsunebi" and sorts == 5)
        table.sort = sort
        entries = { [behind_cliff_pal] = near }
        assert(not adapter.sphere_target(ctx), "A lingering gauge behind a cliff is not a target")
        entries = {}
        local boss = obj({ IsVisible = function() return true end })
        local boss_plate = obj({ IsVisible = function() return true end, WBP_IngameBossHP = boss })
        canvas.DisplayedBossUGaugeMap = { ForEach = function(_, visit) visit(front_pal, boss_plate) end }
        assert(assert(adapter.sphere_target(ctx)).gauge == boss, "Alpha Pals use the separate boss bar")
        entries = { [front_pal] = near }
        canvas.GetOwningPlayer = function() return obj({}) end
        assert(not adapter.sphere_target(ctx), "Do not reuse another player's HUD")
    """)


def test_palworld_11_spheres_use_localized_names_and_capture_levels(lua):
    lua.execute("""
        local spheres=require("SmartUtilities.sphere_selector")
        local t=require("SmartUtilities.i18n").t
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


def test_capture_percentage_distinguishes_low_estimated_and_exact_rates(lua):
    lua.execute("""
        local format = require("SmartUtilities.sphere_prompt").rate_text
        assert(format("en", 0, true) == "0%")
        assert(format("fr", 0.0099, true) == "< 1 %")
        assert(format("en", 0.0001, false) == "≈ < 1%")
        assert(format("fr", 0.01, true) == "1 %")
        assert(format("fr", 0.85550238, false) == "≈ 86 %")
        assert(format("en", 0.64268538, true) == "64%")
        assert(format("en", 1, true) == "100%")
    """)

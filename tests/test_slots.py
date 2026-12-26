from conftest import require_mod


def test_tower_progression_ignores_old_items_and_keeps_free_mode(lua):
    policy = require_mod(lua, "SmartUtilities.unlock_policy")
    roles = require_mod(lua, "SmartUtilities.slot_definitions").list
    cfg = require_mod(lua, "config")
    assert cfg.progression == "milestones"
    state = lua.table(pack=True, owned=lua.table(SmartUtility_Glider=True))
    thresholds = {"ground_mount": 1, "glider": 2, "water_mount": 3, "flying_mount": 4}
    for role in roles.values():
        threshold = thresholds[role.key]
        assert policy.unlocked(role, "free", lua.table())
        state.towers = None
        assert not policy.unlocked(role, cfg.progression, state)
        state.towers = threshold - 1
        assert not policy.unlocked(role, cfg.progression, state)
        state.towers = threshold
        assert policy.unlocked(role, cfg.progression, state)


def test_hybrid_and_variant_gear_use_native_profile(lua):
    classify = require_mod(lua, "SmartUtilities.pal_classifier")
    cfg = require_mod(lua, "config")
    profile = classify.mount("FlyAndLanding", 1800, 540, "SkillUnlock_IceHorse_Dark")
    pal = lua.table(species_id="BOSS_IceHorse_Dark", profile=profile)
    assert classify.accepts(pal, "ground_mount", cfg)
    assert not classify.saddled(pal, lua.table(SkillUnlock_IceHorse=True), cfg)
    assert classify.saddled(pal, lua.table(SkillUnlock_IceHorse_Dark=True), cfg)
    cfg.allow_hybrid_mounts = False
    assert not classify.accepts(pal, "ground_mount", cfg)
    assert classify.accepts(pal, "flying_mount", cfg)
    assert not classify.accepts(lua.table(species_id="GYM_Eagle"), "glider", cfg)
    assert not classify.accepts(lua.table(species_id="PinkCat"), "ground_mount", cfg)
    assert not classify.accepts(lua.table(species_id="Unknown", ride_marker=True, fly=True), "flying_mount", cfg)


def test_assignment_and_summon_revalidate_against_current_party(lua):
    m = require_mod(lua, "SmartUtilities.slot_manager")
    cfg = require_mod(lua, "config")
    cfg.progression = "free"
    state = lua.table(owned=lua.table())
    cfg.species.Garm = lua.table(primary="ground_mount", saddle="SkillUnlock_Garm")
    pal = lua.table(species_id="Garm", stable_id="id", slot_index=12, dead=True)

    def check():
        return m.validate("ground_mount", pal, cfg, state, False)

    assert check() is None
    assert m.validate("ground_mount", pal, cfg, state, True) == "ko"
    pal.dead = False
    assert m.validate("ground_mount", pal, cfg, state, True) == "saddle"
    cfg.require_saddle = False
    assert m.validate("ground_mount", pal, cfg, state, True) is None
    state.party = lua.table_from([pal])
    assert check() == "duplicate"
    state.arena = True
    assert check() == "arena"
    cfg.block_in_arena = False
    cfg.progression = "milestones"
    assert check() == "locked"


def test_restore_never_overwrites_or_uses_old_box_indices(lua):
    m = require_mod(lua, "SmartUtilities.slot_manager")
    cfg = require_mod(lua, "config")
    cfg.progression = "free"
    cfg.species.Eagle = lua.table(primary="glider")
    gale = lua.table(slot_index=119, stable_id="ga", species_id="Eagle")
    wolf = lua.table(slot_index=5, stable_id="wo", species_id="Garm")
    state = lua.table(owned=lua.table(), party=lua.table_from([wolf]), box=lua.table_from([gale]))
    saved = lua.table(ground_mount="old", glider="ga", flying_mount="ga")
    assert m.recovery_needed(cfg, state, saved)
    plan = m.restore(cfg, state, saved)
    assert len(plan) == 1
    assert (plan[1].box, plan[1].party, plan[1].incoming) == (119, 8, "ga")
    assert m.assignments(cfg, state.party).ground_mount == "wo"
    state.party[2] = lua.table(slot_index=8, stable_id="other", species_id="Eagle")
    assert len(m.restore(cfg, state, saved)) == 0


def test_duplicate_identity_refused_by_assignment_and_restore(lua):
    lua.execute("""
        local manager=require("SmartUtilities.slot_manager")
        local cfg={base_party_size=5,progression="free",require_saddle=false}
        local state={party={},box={{slot_index=0,stable_id="x",species_id="Garm"},
            {slot_index=1,stable_id="x",species_id="Garm"}}}
        local step,reason=manager.assignment(cfg,state,"ground_mount",state.box[1])
        assert(not step and reason=="duplicate")
        local plan=manager.restore(cfg,state,{ground_mount="x"})
        assert(#plan==0)
    """)


def test_smart_mount_priority_and_double_tap(lua):
    smart = require_mod(lua, "SmartUtilities.slot_manager").smart
    assert smart(lua.table(riding=True, swimming=True), False, 5) == "recall"
    for index in (7, 8):
        for riding in (False, True):
            assert smart(lua.table(spawned=index, riding=riding), True, 7) == "flying_mount"
    assert smart(lua.table(spawned=9), True, 7) == "recall"
    assert smart(lua.table(spawned=2, riding=True), True, 7) == "recall"
    assert smart(lua.table(spawned=9), False, 7) == "recall"
    assert smart(lua.table(swimming=True, falling=True), False, 5) == "water_mount"
    assert smart(lua.table(falling=True), False, 5) == "ground_mount"
    assert smart(lua.table(spawned=2), False, 5) == "ground_mount"
    for movement in ({}, {"falling": True}, {"swimming": True}):
        assert smart(lua.table(**movement), True, 5) == "flying_mount"


def test_mirror_is_scoped_and_corruption_is_preserved(lua, tmp_path):
    import json

    store = require_mod(lua, "SmartUtilities.state_store")
    path = tmp_path / "state_store.json"
    assert store.save(str(path), "w1", "player", 5, lua.table(glider="ga"))
    assert store.save(str(path), "w2", "player", 6, lua.table(glider="other"))
    assert store.load(str(path), "w1", "player").slots.glider == "ga"
    assert store.load(str(path), "w1", "host").slots.glider is None
    assert json.loads(path.read_text())["w2"]["player"]["base"] == 6
    path.write_text("{bad")
    assert not store.save(str(path), "w2", "player", 5, lua.table())
    assert path.read_text() == "{bad"


def test_invalid_mirror_records_never_overwrite_another_world(lua, tmp_path):
    import json

    store = require_mod(lua, "SmartUtilities.state_store")
    path = tmp_path / "state_store.json"
    for fields in ({"base": "5"}, {"slots": {"glider": ""}}, {"slots": {"glider": "x", "ground_mount": "x"}}):
        data = json.dumps({"world": {"player": {"base": 5, "slots": {}, **fields}}})
        path.write_text(data)
        assert store.load(str(path), "world", "player") is None
        assert not store.save(str(path), "other", "player", 5, lua.table())
        assert path.read_text() == data


def test_ui_displays_tower_progress_and_filters_by_localized_name(lua):
    cfg = require_mod(lua, "config")
    ui = require_mod(lua, "SmartUtilities.view_model")
    state = lua.table(
        owned=lua.table(),
        party=lua.table(),
        box=lua.table_from(
            [
                lua.table(species_id="Eagle", species_name="Galeclaw", display_name="Cloud", stable_id="a"),
                lua.table(species_id="Garm", display_name="Cloud", stable_id="b"),
            ]
        ),
    )
    assert "? / 2" in ui.rows(cfg, state, "en")[4].detail
    state.towers = 1
    assert "1 / 2" in ui.rows(cfg, state, "fr")[4].detail
    assert ui.rows(cfg, state, "fr")[1].unlocked
    choices = lua.table_from([lua.table(pal=state.box[1])])
    assert len(ui.search(choices, "CLOUD")) == 1
    assert ui.search(choices, "gale")[1].pal.stable_id == "a"
    assert len(ui.search(choices, "%")) == 0


def test_base_change_requires_recovery_only_while_old_slots_are_in_use(lua):
    m = require_mod(lua, "SmartUtilities.slot_manager")
    saved = lua.table(base=6, slots=lua.table(glider="ga"))
    assert m.layout_conflict(5, 6, 9, saved)
    assert m.layout_conflict(5, 5, 10, saved)
    assert m.layout_conflict(5, 5, 9, saved)
    saved.slots = lua.table()
    assert not m.layout_conflict(5, 5, 9, saved)
    assert m.layout_conflict(5, 5, 10, saved)


def test_palbox_assignment_uses_unique_instance_not_filtered_position(lua):
    manager = require_mod(lua, "SmartUtilities.slot_manager")
    cfg = require_mod(lua, "config")
    cfg.progression = "free"
    cfg.species.Garm = lua.table(primary="ground_mount", saddle="SkillUnlock_Garm")
    shown = lua.table(stable_id="chosen", slot_index=0)
    other = lua.table(stable_id="other", slot_index=0, species_id="Garm")
    actual = lua.table(stable_id="chosen", slot_index=127, species_id="Garm")
    state = lua.table(box=lua.table_from([other, actual]), party=lua.table(), owned=lua.table(SkillUnlock_Garm=True))
    step = manager.assignment(cfg, state, "ground_mount", shown, None)
    assert (step.box, step.party, step.incoming) == (127, 5, "chosen")
    state.box[3] = lua.table(stable_id="chosen", slot_index=133, species_id="Garm")
    assert manager.assignment(cfg, state, "ground_mount", shown, None) == (None, "duplicate")
    state.box = lua.table_from([other])
    assert manager.assignment(cfg, state, "ground_mount", shown, None) == (None, "failed")
    state.box = lua.table_from([actual])
    state.party[1] = lua.table(stable_id="new", slot_index=5)
    assert manager.assignment(cfg, state, "ground_mount", shown, None) == (None, "failed")
    assert manager.assignment(cfg, state, "ground_mount", shown, "new").outgoing == "new"
    state.owned = lua.table()
    assert manager.assignment(cfg, state, "ground_mount", shown, "new").incoming == "chosen"


def test_drop_preserves_both_positions_even_when_the_box_is_sorted(lua):
    lua.execute("""
        local manager = require("SmartUtilities.slot_manager")
        local cfg = {base_party_size=5, progression="free", require_saddle=false}
        cfg.species = {Garm={primary="ground_mount"}}
        local pal = {slot_index=23, stable_id="wolf", species_id="Garm"}
        local state = {capacity=30, occupied={[23]=true}, box={pal},
            party={{slot_index=5, stable_id="old"}}}
        local function drop(index, id)
            return manager.drop(cfg, state, "ground_mount", {slot_index=index, stable_id=id}, "old")
        end
        local swap = drop(23, "wolf")
        assert(swap.box==23 and swap.party==5 and swap.incoming=="wolf" and swap.outgoing=="old")
        assert(drop(0).box==0 and drop(18).box==18)
        assert(not drop(23) and not drop(30) and not drop(-1))
        state.occupied[18]=true  -- unreadable
        assert(not drop(18))
        pal.slot_index, state.occupied = 20, {[20]=true}
        assert(not drop(23, "wolf"))
        pal.species_id="Eagle"
        assert(not drop(20, "wolf"))
        state.party[1].stable_id="changed"
        assert(not drop(0))
    """)


def test_picker_ranks_eligible_mounts_by_role_speed_then_stamina(lua):
    lua.execute("""
        local view = require("SmartUtilities.view_model")
        local cfg = {base_party_size=5, progression="free", require_saddle=true, allow_hybrid_mounts=true}
        cfg.species = {WeaselDragon={primary="ground_mount", swim=true},
            IceHorse={primary="flying_mount",walk=true}, Eagle={primary="glider"}}
        local state = {party={}, owned={SkillUnlock_WeaselDragon=true}, box={}}
        local function add(id, species, sprint, swim, stamina)
            table.insert(state.box, {slot_index=#state.box, stable_id=id, species_id=species,
                display_name=id, sprint=sprint, swim_dash=swim, stamina=stamina})
        end
        add("a", "WeaselDragon", 500, 300, 150)
        add("b", "WeaselDragon", 1000, 100, 100)
        add("c", "WeaselDragon", 500, 300, 200)
        add("unknown", "WeaselDragon", -1, nil, nil)
        add("no saddle", "IceHorse", 2000, 800, 350)
        add("wrong role", "Eagle", 2100, 900, 400)
        add("duplicate", "WeaselDragon", 2300, 950, 410)
        add("duplicate", "WeaselDragon", 2300, 950, 410)
        local ground = view.choices(cfg, state, "ground_mount")
        assert(#ground==5 and ground[1].missing_saddle=="SkillUnlock_IceHorse")
        assert(ground[2].pal.stable_id=="b" and ground[3].pal.stable_id=="c")
        assert(ground[2].speed==1000 and ground[2].speed_fraction==1000/4180)
        assert(ground[3].speed_fraction==500/4180 and ground[3].reserve_fraction==0.2)
        assert(not ground[5].speed and ground[5].speed_fraction==0)
        local water = view.choices(cfg, state, "water_mount")
        assert(water[1].pal.stable_id=="c" and water[1].speed==300)
        assert(state.box[1].stable_id=="a")
    """)


def test_picker_sorts_each_column_with_missing_stats_last_and_stable_ties(lua):
    lua.execute("""
        local view = require("SmartUtilities.view_model")
        local rows = {
            {pal={display_name="Birch",slot_index=1},speed=900,reserve=100},
            {pal={display_name="ash",slot_index=2},speed=800,reserve=200},
            {pal={display_name="Ash",slot_index=0},speed=800,reserve=200},
            {pal={display_name="Cedar",slot_index=3}},
        }
        local function order(column, ascending)
            view.sort_choices(rows, column, ascending)
            local indices = {}
            for i,row in ipairs(rows) do indices[i]=row.pal.slot_index end
            return table.concat(indices)
        end
        assert(order("reserve",false)=="0213")
        assert(order("reserve",true)=="1023")
        assert(order("speed",true)=="0213")
        assert(order("name",false)=="3102")
        assert(order("name",true)=="0213")
    """)


def test_picker_normalizes_names_and_search_text_independently_on_demand(lua):
    lua.execute("""
        local view=require("SmartUtilities.view_model")
        local rows={
            {pal={slot_index=0,display_name="Ray%",species_id="BOSS_Fox",species_name="Renard"},speed=2},
            {pal={slot_index=1,display_name="Ash",species_id="Garm"},speed=1,missing_saddle=true},
        }
        local ray,ash=rows[1],rows[2]
        local lower,calls=string.lower,{}
        function string.lower(text)
            calls[text]=(calls[text] or 0)+1
            return lower(text)
        end
        view.sort_choices(rows,"speed",false)
        assert(view.search(rows,"",false)==rows and #view.search(rows,"",true)==1)
        assert(not calls["Ray%"] and not calls["Ray% BOSS_Fox Renard"])
        view.sort_choices(rows,"name",true)
        assert(rows[1]==ash)
        view.sort_choices(rows,"name",false)
        assert(rows[1]==ray and calls["Ray%"]==1 and calls.Ash==1)
        assert(not calls["Ray% BOSS_Fox Renard"])
        for _,q in ipairs({"re","RENARD","%","ray","% boss_","fox ren"}) do
            local found=view.search(rows,q,true)
            assert(#found==1 and found[1]==ray)
        end
        assert(calls["Ray% BOSS_Fox Renard"]==1 and not calls["Ash Garm "])
        assert(view.search(rows,"garm",false)[1]==ash)
        local refreshed={pal={slot_index=0,display_name="Ace",species_id="BOSS_Fox",species_name="Fuchs"}}
        rows={ash,refreshed}
        assert(#view.search(rows,"renard",false)==0)
        assert(view.search(rows,"fuchs",false)[1]==refreshed and not calls.Ace)
        view.sort_choices(rows,"name",true)
        assert(rows[1]==refreshed)
    """)


def test_expedition_blocks_assignment_drop_and_restore_before_recall(lua):
    lua.execute("""
        local manager = require("SmartUtilities.slot_manager")
        local cfg = {base_party_size=5, progression="free"}
        cfg.species = {Alpaca={primary="ground_mount"}}
        local pal = {species_id="Alpaca",stable_id="a",slot_index=0,expedition=true}
        local state = {party={},box={pal},capacity=1}
        local step,reason = manager.assignment(cfg,state,"ground_mount",pal)
        assert(not step and reason=="expedition")
        assert(not manager.drop(cfg,state,"ground_mount",pal))
        assert(#manager.restore(cfg,state,{ground_mount="a"})==0)
    """)


def test_picker_gauges_use_game_records_even_for_one_result(lua):
    lua.execute("""
        local view = require("SmartUtilities.view_model")
        local cfg = {base_party_size=5, progression="free", allow_hybrid_mounts=true}
        cfg.species = {JetDragon={primary="flying_mount"}, PoseidonOrca={primary="water_mount"},
            Eagle={primary="glider"}, Garm={primary="ground_mount"}}
        local function gauge(key, pal)
            pal.stable_id="only"
            return view.choices(cfg,{party={}, box={pal}},key)[1]
        end
        local jet={species_id="JetDragon",sprint=3300,stamina=110}
        assert(gauge("flying_mount",jet).speed_fraction==3300/7260)
        jet.passives={"worldtree_movespeed","legend","movespeed_up_2","movespeed_up_3"}
        assert(gauge("flying_mount",jet).speed_fraction==1)
        local swimmer=gauge("water_mount",{species_id="PoseidonOrca",swim_dash=2000,stamina=410,
            passives={"swimspeed_up_3","stamina_up_3","stamina_up_2","stamina_up_1"}})
        assert(swimmer.speed_fraction==3000/8100 and swimmer.reserve_fraction==1)
        local glide=gauge("glider",{species_id="Eagle",glide=850,rank=2,passives={"movespeed_up_3"}})
        assert(glide.speed_fraction==0.5 and glide.reserve_fraction==0.4)
        assert(gauge("ground_mount",{species_id="Garm",sprint=9999}).speed_fraction==1)
    """)


def test_solmora_lux_is_water_mount_but_needs_its_own_saddle(lua):
    classify = require_mod(lua, "SmartUtilities.pal_classifier")
    travel = require_mod(lua, "SmartUtilities.travel_stats")
    cfg = require_mod(lua, "config")
    pal = lua.table(species_id="KingSunfish_Thunder", swim_dash=1300, stamina=220)
    pal.profile = classify.mount("Swim", 900, 1300, "SkillUnlock_KingSunfish_Thunder")
    assert classify.accepts(pal, "water_mount", cfg)
    assert not classify.accepts(pal, "flying_mount", cfg)
    assert not classify.saddled(pal, lua.table(SkillUnlock_KingSunfish=True), cfg)
    assert classify.saddled(pal, lua.table(SkillUnlock_KingSunfish_Thunder=True), cfg)
    assert travel["values"](pal, "water_mount") == (1300, 220)


def test_mirror_restores_validated_backup_and_rejects_bad_updates(lua, tmp_path):
    store = require_mod(lua, "SmartUtilities.state_store")
    path = tmp_path / "state_store.json"
    assert store.save(str(path), "world", "player", 5, lua.table(glider="original"))
    snapshot = path.read_bytes()
    path.rename(path.with_suffix(".json.bak"))
    path.with_suffix(".json.tmp").write_text('{"world":')
    assert store.load(str(path), "world", "player").slots.glider == "original"
    assert not store.save(str(path), "world", "player", 5, lua.table(unknown="invalid"))
    assert path.read_bytes() == snapshot

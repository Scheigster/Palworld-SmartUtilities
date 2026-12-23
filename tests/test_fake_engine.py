from fake_engine import setup_host


def test_overlapping_callbacks_advance_in_deadline_and_registration_order(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local events = ""
        local function add(name) events = events .. name end
        ExecuteInGameThreadWithDelay(300, function() add("A") end)
        ExecuteInGameThreadWithDelay(150, function()
            add("B")
            ExecuteInGameThreadWithDelay(150, function() add("C") end)
        end)
        ExecuteInGameThreadWithDelay(300, function() add("D") end)
        clock.advance(299)
        assert(events == "B")
        clock.advance(1)
        assert(events == "BADC")
        clock.advance(300)
        assert(events == "BADC")
    """)


def test_registered_objects_can_be_replaced_and_removed(lua, tmp_path):
    setup_host(lua, tmp_path)
    lua.execute("""
        local a,b=obj({}),obj({})
        objects.set("Example",a,b)
        assert(FindFirstOf("Example")==a and FindAllOf("Example")[2]==b)
        objects.set("Example",b)
        assert(FindFirstOf("Example")==b)
        objects.set("Example")
        assert(not FindFirstOf("Example") and #FindAllOf("Example")==0)
    """)

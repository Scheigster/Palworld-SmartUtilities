import pytest
from tool_host import start


@pytest.mark.parametrize("digit", ["One", "Two", "Three", "Four"])
@pytest.mark.parametrize("alt_first", [False, True])
def test_tool_chord_cancels_both_mounts(lua, tmp_path, digit, alt_first):
    start(lua, tmp_path)
    lua.globals().digit = digit
    lua.globals().first = "LeftAlt" if alt_first else digit
    lua.execute("""
        press("LeftAlt")
        keys.LeftAlt=true sample()
        keys[digit]=true sample()
        keys[first]=false sample()
        keys={} sample()
        clock.advance(400)
        assert(active==-1 and not riding)
    """)

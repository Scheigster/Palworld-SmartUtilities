// Standalone test library for the isolated Steam 1.1 driver only.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "palworld_1_1.hpp"
#include "../native/input_name.hpp"
#include <string_view>

namespace {
// Both reviewed builds share the Slate entry points and layout below.
// Keep this profile local to the test helper. Other native mods have their own RVAs.
constexpr PalworldBuild steam27405241{
    158138952, 0x6b20e3db, 0x9c95000,
    {
        0x5b,0x92,0x38,0xf4,0xd5,0x04,0xd1,0x5d,0x89,0x06,0xfa,0x48,0x34,0xfc,0x33,0xc6,
        0x34,0x7d,0x86,0x80,0x13,0xc6,0x6d,0xe0,0xac,0x83,0x91,0x11,0x37,0x0b,0x13,0xd8
    }
};
using Object = unsigned char *;
struct Vec {
    double x, y;
};
struct SharedWindow {
    void *window;
    void *ref;
};
struct Text {
    wchar_t *data;
    int size, capacity;
};
template <class T> T read(Object source, size_t offset) {
    T value;
    std::memcpy(&value, source + offset, sizeof value);
    return value;
}
const auto base = reinterpret_cast<Object>(GetModuleHandleW(nullptr));
bool isolated() {
    wchar_t current[128]{}, active[128]{};
    DWORD length{};
    auto desktop = OpenInputDesktop(0, false, DESKTOP_READOBJECTS);
    if (!desktop)
        return false;
    bool ok = GetUserObjectInformationW(desktop, UOI_NAME, active, sizeof active, &length) &&
              GetUserObjectInformationW(GetThreadDesktop(GetCurrentThreadId()), UOI_NAME, current,
                                        sizeof current, &length) &&
              !wcscmp(current, L"PalworldLiveTest") && _wcsicmp(active, current);
    CloseDesktop(desktop);
    return ok;
}
Object slate() {
    static const bool supported = supportedImage(base) || supportedImage(base, steam27405241);
    if (!supported || !isolated())
        return nullptr;
    auto ue = GetModuleHandleW(L"UE4SS.dll");
    auto gameThread =
        reinterpret_cast<bool (*)()>(GetProcAddress(ue, "?IsInGameThreadRaw@Unreal@RC@@YA_NXZ"));
    auto first = reinterpret_cast<Object (*)(const wchar_t *)>(
        GetProcAddress(ue, "?FindFirstOf@UObjectGlobals@Unreal@RC@@YAPEAVUObject@23@PEB_W@Z"));
    if (!gameThread || !gameThread() || !first)
        return nullptr;
    auto instance = first(L"PalGameInstance");
    if (!instance)
        return nullptr;
    auto dir = read<Text>(instance, 0x798);
    if (!dir.data || dir.size < 33 || dir.size > dir.capacity || dir.size > 1024 || dir.data[dir.size - 1])
        return nullptr;
    std::wstring_view path(dir.data, dir.size - 1);
    if (path.ends_with(L'/') || path.ends_with(L'\\'))
        path.remove_suffix(1);
    if (path.substr(path.find_last_of(L"/\\") + 1) != TEST_WORLD)
        return nullptr;
    auto app = read<Object>(base, 0x91ba120);
    if (!app || read<Object>(app, 0x148) != base + 0x7604b50)
        return nullptr;
    return app;
}
Vec pos{};
int key(bool down, int code = 'A', int character = 'A') {
    auto app = slate();
    if (!app)
        return 0;
    using Key = bool (*)(Object, int, int, bool);
    return reinterpret_cast<Key>(base + (down ? 0x3956fe0 : 0x39572d0))(app + 0x148, code, character, false);
}
int gamepad(const wchar_t *keyName, bool down) {
    auto app = slate();
    auto name = app ? inputName(keyName) : 0;
    if (!name)
        return 0;
    // OnControllerButtonPressed / Released for the first local user and device.
    using Button = bool (*)(Object, unsigned long long, int, int, bool);
    return reinterpret_cast<Button>(base + (down ? 0x3955b10 : 0x3955c90))(app + 0x148, name, 0, 0, false);
}
int forward(float value) {
    auto app = slate();
    auto name = app ? inputName(L"Gamepad_LeftY") : 0;
    if (!name)
        return 0;
    using Analog = bool (*)(Object, unsigned long long, int, int, float);
    return reinterpret_cast<Analog>(base + 0x3955870)(app + 0x148, name, 0, 0, value);
}
int button(int which, bool down) {
    auto app = slate();
    if (!app || !pos.x)
        return 0;
    const SharedWindow empty{};
    using Press = bool (*)(Object, const SharedWindow *, int, const Vec *);
    using Release = bool (*)(Object, int, const Vec *);
    if (down)
        return reinterpret_cast<Press>(base + 0x3957f60)(app + 0x148, &empty, which, &pos);
    return reinterpret_cast<Release>(base + 0x3958500)(app + 0x148, which, &pos);
}
} // namespace
#define ENTRY(n) extern "C" __declspec(dllexport) int n(void *)
ENTRY(ready) { return slate() != nullptr; }
ENTRY(a_down) { return key(true); }
ENTRY(a_up) { return key(false); }
ENTRY(alt_down) { return key(true, VK_LMENU, 0); }
ENTRY(alt_up) { return key(false, VK_LMENU, 0); }
ENTRY(two_down) { return key(true, '2', '2'); }
ENTRY(two_up) { return key(false, '2', '2'); }
ENTRY(v_down) { return key(true, 'V', 'V'); }
ENTRY(v_up) { return key(false, 'V', 'V'); }
ENTRY(escape_down) { return key(true, VK_ESCAPE, 0); }
ENTRY(escape_up) { return key(false, VK_ESCAPE, 0); }
#define KEY_PAIR(id, code, character) \
    ENTRY(id##_down) { return key(true, code, character); } \
    ENTRY(id##_up) { return key(false, code, character); }
KEY_PAIR(one, '1', '1')
KEY_PAIR(three, '3', '3')
KEY_PAIR(four, '4', '4')
KEY_PAIR(space, VK_SPACE, ' ')
KEY_PAIR(tab, VK_TAB, 0)
KEY_PAIR(enter, VK_RETURN, 0)
KEY_PAIR(shift, VK_LSHIFT, 0)
KEY_PAIR(ctrl, VK_LCONTROL, 0)
KEY_PAIR(r, 'R', 'R')
KEY_PAIR(f, 'F', 'F')
KEY_PAIR(p, 'P', 'P')
KEY_PAIR(e, 'E', 'E')
KEY_PAIR(q, 'Q', 'Q')
KEY_PAIR(w, 'W', 'W')
KEY_PAIR(s, 'S', 'S')
KEY_PAIR(d, 'D', 'D')
KEY_PAIR(i, 'I', 'I')
KEY_PAIR(g, 'G', 'G')
KEY_PAIR(h, 'H', 'H')
#undef KEY_PAIR
ENTRY(scroll_up) { return gamepad(L"MouseScrollUp", true) | gamepad(L"MouseScrollUp", false); }
ENTRY(scroll_down) { return gamepad(L"MouseScrollDown", true) | gamepad(L"MouseScrollDown", false); }
#define PAD_BUTTON(id, name) \
    ENTRY(id##_down) { return gamepad(L"Gamepad_" name, true); } \
    ENTRY(id##_up) { return gamepad(L"Gamepad_" name, false); }
PAD_BUTTON(y, L"FaceButton_Top")
PAD_BUTTON(confirm, L"FaceButton_Bottom")
PAD_BUTTON(back, L"FaceButton_Right")
PAD_BUTTON(x, L"FaceButton_Left")
PAD_BUTTON(menu, L"Special_Right")
PAD_BUTTON(rb, L"RightShoulder")
PAD_BUTTON(right_pad, L"DPad_Right")
PAD_BUTTON(left_pad, L"DPad_Left")
PAD_BUTTON(up_pad, L"DPad_Up")
PAD_BUTTON(down_pad, L"DPad_Down")
PAD_BUTTON(lb, L"LeftShoulder")
PAD_BUTTON(ls, L"LeftThumbstick")
PAD_BUTTON(lt, L"LeftTrigger")
PAD_BUTTON(rt, L"RightTrigger")
#undef PAD_BUTTON
ENTRY(forward_down) { return forward(1.0f); }
ENTRY(forward_up) { return forward(0.0f); }
ENTRY(middle_down) {
    pos = {1280, 660};
    return button(1, true);
}
ENTRY(middle_up) { return button(1, false); }
ENTRY(left_down) { return button(0, true); }
ENTRY(left_up) { return button(0, false); }
ENTRY(right_down) { return button(2, true); }
ENTRY(right_up) { return button(2, false); }

namespace {
int move(Vec next) {
    pos = next;
    auto app = slate();
    if (!app || !pos.x)
        return 0;
    static Vec previous = pos;
    alignas(16) unsigned char event[0xa0]{};
    unsigned char invalidKey[24]{};
    unsigned short modifiers{};
    using Construct =
        void (*)(void *, int, int, const Vec *, const Vec *, Object, void *, float, const unsigned short *);
    using Move = bool (*)(Object, void *, bool);
    using Destroy = void (*)(void *);
    reinterpret_cast<Construct>(base + 0x393f1a0)(event, 0, 10, &pos, &previous, app + 0x150, invalidKey, 0,
                                                  &modifiers);
    bool result = reinterpret_cast<Move>(base + 0x395f3a0)(app, event, false);
    reinterpret_cast<Destroy>(base + 0x116e340)(event);
    previous = pos;
    return result;
}

} // namespace
// Legacy English inventory replay at 2560 x 1440.
ENTRY(grapple) { return move({1620, 344}); }
ENTRY(away) { return move({1550, 365}); }
ENTRY(bag) { return move({410, 290}); }
ENTRY(weapon) { return move({1120, 344}); }
ENTRY(start_drag) { return move({1160, 365}); }
ENTRY(cross) { return move({1290, 420}); }
ENTRY(pickaxe) { return move({1620, 521}); }
ENTRY(neutral) { return move({965, 1055}); }
ENTRY(close_menu) { return move({2428, 155}); }

// package.loadlib exposes a Lua C function, but UE4SS does not export the Lua stack API.
// Assemble two 14-bit coordinates in one Lua call without assuming a lua_State layout.
namespace {
thread_local unsigned packed{}, bits{};
int append(unsigned bit) {
    if (!slate() || bits >= 28) return 0;
    packed = (packed << 1) | bit;
    ++bits;
    return 1;
}
}
ENTRY(point_begin) {
    if (!slate()) return 0;
    bits = packed = 0;
    return 1;
}
ENTRY(point_zero) { return append(0); }
ENTRY(point_one) { return append(1); }
ENTRY(point_move) {
    if (bits != 28 || !slate()) return 0;
    bits = 0;
    return move({double(packed >> 14), double(packed & 16383)});
}

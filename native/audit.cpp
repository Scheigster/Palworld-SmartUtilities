#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <cstdio>
#include "resolve.hpp"

int wmain(int argc, wchar_t** argv) {
    if (argc != 2) return 2;
    native::Image image(argv[1]);
    if (!image) {
        std::puts("Cannot map a supported x64 PE image.");
        return 2;
    }
    native::Targets t(image);
#define REPORT(target) std::printf("%-10s %08lx\n", #target, t.target)
    REPORT(holder); REPORT(active); REPORT(pawn); REPORT(size); REPORT(actor);
    REPORT(pressed); REPORT(worker); REPORT(trainer); REPORT(follow); REPORT(handle);
    REPORT(next); REPORT(previous); REPORT(play); REPORT(order); REPORT(grant);
    REPORT(field); REPORT(camp); REPORT(reserve); REPORT(assign); REPORT(tick);
    REPORT(presetAdd); REPORT(presetChange); REPORT(presetApply); REPORT(presetServer);
    REPORT(presetSlots); REPORT(presetPlayer); REPORT(presetHolder);
#undef REPORT
    std::printf("palette=%d attacks=%d orders=%d bonuses=%d work=%d presets=%d\n",
        t.palette, t.attacks, t.orders, t.bonuses, t.work, t.presets);
    return t.palette && t.attacks && t.orders && t.bonuses && t.work && t.presets ? 0 : 1;
}

#include <cassert>
#include <pouch_capture.cpp>
#include "probe_build.hpp"

int wmain(int argc, wchar_t** argv) {
    if (!checkProbeBuild(argc, argv)) return 1;
    assert(!su_capture_start(nullptr));
    assert(!su_capture_stop(nullptr));
    assert(!su_capture_bag_first(nullptr));
    assert(!su_capture_child_first(nullptr));
    assert(confirmedCapture(CostResult::Confirmed, 4) == 4);
    assert(!confirmedCapture(CostResult::Uncertain, 4));
    assert(!confirmedCapture(CostResult::Rejected, 4));
    for (bool first : {false, true}) {
        for (int n = 1; n <= 5; ++n) {
            auto parts = split(2, 3, n, first);
            assert(parts.bag + parts.child == n);
            assert(parts.child == (first ? (std::min)(3, n) : (std::max)(0, n - 2)));
        }
        assert(!split(2, 3, 6, first).valid());
        assert(!split(2, -1, 1, first).valid());
        assert(!split(INT_MAX, 1, 1, first).valid());
        assert(!split(0, 0, 0, first).valid());
        assert(split(0, 3, 1, first).child == 1);
    }
    assert(countSite(0x3335c8d) && countSite(0x332fcff));
    assert(!countSite(0x2a8b3ab) && !countSite(0x31a3e4c));
    assert(needsAdvance(55, 55, 0, 0));
    assert(!needsAdvance(55, 22, 0, 0));
    assert(!needsAdvance(55, 55, 1, 0));
    assert(!needsAdvance(55, 55, 0, 1));
}

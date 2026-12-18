import pytest

import slate_input as replay


def bindings():
    def row(key):
        return dict(Key=dict(KeyName=key), bShift=False, bCmd=False, bCtrl=False, bAlt=False)

    return dict(SphereChange=[row("A")], ThrowObject=[row("MiddleMouseButton")])


@pytest.mark.parametrize("change", [dict(bCtrl=True), dict(Key=dict(KeyName="Q"))])
def test_unexpected_binding_stops_before_any_input(change):
    mapping = bindings()
    mapping["ThrowObject"][0].update(change)
    calls = []

    def call(action):
        calls.append(action)
        return mapping

    with pytest.raises(AssertionError):
        replay.throw(call)
    assert calls == ["bindings"]


@pytest.mark.parametrize("fault", ["double", "not_debited", "mismatch", "aim", None])
def test_shot_requires_same_sample_and_releases_button(monkeypatch, fault):
    monkeypatch.setattr(replay.time, "sleep", lambda _: None)
    counts = {"PalSphere_Giga": 50, replay.EXOTIC: 1}
    remaining = {"PalSphere_Giga": 50}
    events = []
    samples = 0

    def call(action):
        nonlocal samples
        if action == "bindings":
            return bindings()
        if action != "stock":
            events.append(action)
            return True
        released = len(events) == 2
        aiming = len(events) == 1
        qty = remaining if released else counts
        shots = []
        if released:
            samples += 1
            if fault == "double" and samples > 1:
                shots = ["second"]
            elif fault != "not_debited" or samples == 1:
                shots = ["first"]
            if fault == "not_debited" and samples == 1:
                qty = counts
        return dict(pouch=qty, smart=counts if released and fault == "mismatch" else qty,
                    selected="PalSphere_Giga" if released else replay.EXOTIC,
                    aim=aiming and fault != "aim", held="BP_PalSphere_Exotic_C_1",
                    key=False, middle=aiming, shots=shots)

    if fault:
        with pytest.raises(AssertionError):
            replay.throw(call)
    else:
        replay.throw(call)
    assert events == ["middle_down", "middle_up"]

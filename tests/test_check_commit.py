from check_commit import BASELINE, check_report


def test_baseline_only_accepts_reviewed_warning_occurrences(tmp_path, capsys):
    source = tmp_path / "folder with spaces" / "test.lua"
    source.parent.mkdir()
    source.write_text("-- shifted\n    return obj.name\n    return obj.name\n    return other.name\n")
    baseline = tmp_path / BASELINE
    baseline.parent.mkdir()
    baseline.write_text("folder with spaces/test.lua | need-check-nil | 7 | return obj.name\n")

    def check(*locations, severity=2, rule="need-check-nil"):
        entries = [
            {
                "code": rule,
                "message": "probe",
                "severity": severity,
                "range": {"start": {"line": line, "character": 11}},
            }
            for line in locations
        ]
        return check_report(tmp_path, {source.as_uri(): entries})

    assert check() == 0
    assert check(1) == 0
    assert check(1, 2) == 1
    assert "test.lua:3:12" in capsys.readouterr().out
    assert check(1, severity=1) == 1
    assert check(1, rule="undefined-global") == 1
    assert check(3) == 1

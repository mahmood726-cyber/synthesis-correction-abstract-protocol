import pathlib, sys
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "code"))
import score_amendment1 as M


def row(n, g, h, i="result"):
    return {"row": str(n), M.G: g, M.H: h, M.I: i}


def test_verdict():
    assert M.verdict(row(1, "A_to_B", "A")) == "old"
    assert M.verdict(row(1, "A_to_B", "B")) == "new"
    assert M.verdict(row(1, "B_to_A", "B")) == "old"
    assert M.verdict(row(1, "neither", "A")) == "rejected"
    assert M.verdict(row(1, "A_to_B", "both")) == "rejected"
    with pytest.raises(ValueError):
        M.verdict(row(1, "", "A"))


def test_rejected_new_row_does_not_raise_the_estimate():
    keys = {"1": {"machine_state": "old"}, "2": {"machine_state": "new"}, "3": {"machine_state": "new"}}
    rows = [row(1, "A_to_B", "A"), row(2, "neither", "neither"), row(3, "A_to_B", "B", "identifier")]
    out, _ = M.score(rows, keys, 0.5)
    assert out["all_rows"]["corrected_proportion_old"] == 0.5
    assert out["all_rows"]["machine_new"] == {"rows": 2, "old": 0, "new": 1, "rejected": 1}
    assert out["without_identifiers"]["machine_new"]["rows"] == 1
    assert out["identifier_rows"] == 1

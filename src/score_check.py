"""Score the filled human check. A row is correct only if the direction and the machine state are confirmed."""
import csv, json, pathlib
import analysis as A

res = pathlib.Path(__file__).resolve().parent.parent / "results"


def correct(row, key):
    old = key["old_is"]
    new = "B" if old == "A" else "A"
    direction = row["notice_changes (A_to_B / B_to_A / neither)"].strip()
    shows = row["abstract_shows (A / B / both / neither)"].strip()
    return direction == f"{old}_to_{new}" and shows == (old if key["machine_state"] == "old" else new)


def score(rows, keys, p_old):
    ok = {"old": [], "new": []}
    for row in rows:
        key = keys[row["row"]]
        ok[key["machine_state"]].append(correct(row, key))
    ppv, npv = (sum(v) / len(v) if v else 1.0 for v in (ok["old"], ok["new"]))
    return {"ppv_old": ppv, "npv_new": npv, "corrected_proportion_old": A.corrected(p_old, ppv, npv),
            "identifiers": sum(r["number_is (result / identifier)"].strip() == "identifier" for r in rows)}


if __name__ == "__main__":
    primary = json.loads((res / "primary.json").read_text())
    rows = list(csv.DictReader(open(res / "human_check.csv", newline="")))
    keys = {r["row"]: r for r in csv.DictReader(open(res / "human_check_key.csv", newline=""))}
    out = score(rows, keys, primary["proportion_old"])
    # the corrected interval shifts both journal-bootstrap limits with the same PPV and NPV
    out["corrected_ci"] = [A.corrected(x, out["ppv_old"], out["npv_new"]) for x in primary["ci_journal_bootstrap"]]
    out["corrected_decision"] = A.decide(*out["corrected_ci"])
    (res / "human_check_score.json").write_text(json.dumps(out, indent=1))
    print(out)

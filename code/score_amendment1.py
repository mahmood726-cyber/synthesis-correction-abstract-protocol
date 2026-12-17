"""Added scoring of the human check (AMENDMENT_1.md). Declared before any row was answered.
The frozen scorer (src/score_check.py) is unchanged; report both.

A row counts as "old" only when the checker sees the old value: column G gives a direction and column H shows
the value that direction says was replaced. The same rule applies to both machine classes."""
import csv, json, pathlib, sys

S = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(S / "src"))
import analysis as A  # frozen, read only

G = "notice_changes (A_to_B / B_to_A / neither)"
H = "abstract_shows (A / B / both / neither)"
I = "number_is (result / identifier)"


def verdict(row):
    """'old', 'new' or 'rejected', from the checker's answers alone. Unexpected or empty answers stop the run."""
    g, h = row[G].strip(), row[H].strip()
    if g not in ("A_to_B", "B_to_A", "neither") or h not in ("A", "B", "both", "neither"):
        raise ValueError(f"row {row['row']}: unfilled or unexpected answer")
    if g == "neither" or h in ("both", "neither"):
        return "rejected"
    return "old" if h == g[0] else "new"


def score(rows, keys, p_old):
    def part(subset):
        out, share = {}, {}
        for state in ("old", "new"):
            v = [verdict(r) for r in subset if keys[r["row"]]["machine_state"] == state]
            out["machine_" + state] = {"rows": len(v), **{x: v.count(x) for x in ("old", "new", "rejected")}}
            share[state] = v.count("old") / len(v) if v else None
        out["corrected_proportion_old"] = (None if None in share.values()
                                           else p_old * share["old"] + (1 - p_old) * share["new"])
        return out, share

    if any(r[I].strip() not in ("result", "identifier") for r in rows):
        raise ValueError("column I unfilled or unexpected")
    every, share = part(rows)
    results_only, _ = part([r for r in rows if r[I].strip() == "result"])
    return {"all_rows": every, "without_identifiers": results_only,
            "identifier_rows": sum(r[I].strip() == "identifier" for r in rows)}, share


if __name__ == "__main__":
    res = S / "results"
    primary = json.loads((res / "primary.json").read_text())
    rows = list(csv.DictReader(open(res / "human_check.csv", encoding="utf-8", newline="")))
    keys = {r["row"]: r for r in csv.DictReader(open(res / "human_check_key.csv", encoding="utf-8", newline=""))}
    out, share = score(rows, keys, primary["proportion_old"])
    if None not in share.values():
        out["corrected_ci"] = [x * share["old"] + (1 - x) * share["new"] for x in primary["ci_journal_bootstrap"]]
        out["corrected_decision"] = A.decide(*out["corrected_ci"])
    (res / "human_check_score_amendment1.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))

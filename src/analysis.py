"""Frozen estimators. Pure functions; no network."""
import collections, math, random
import parser as P

MIN_N = 150  # fewer primary articles than this: describe only, no decision


def classify(pairs, abstract):
    """One value per notice. Eligibility does not depend on which of old/new the abstract shows."""
    scored = [(P.locate(p, abstract), p) for p in pairs]
    found = [(s, p) for s, p in scored if s in ("old", "new")]
    if found:
        best = P.choose_pair([p for _, p in found])
        return next(s for s, p in found if p is best), best
    return ("both" if any(s == "both" for s, _ in scored) else "none"), None


def one_per_article(records):
    """records: dicts with article, notice_date, state, pair. Earliest eligible notice per article;
    drop the article if a later notice moves the same value again."""
    by = collections.defaultdict(list)
    for r in records:
        if r["state"] in ("old", "new"):
            by[r["article"]].append(r)
    out = []
    for art, rs in by.items():
        rs.sort(key=lambda r: (r["notice_date"], int(r["notice"])))
        first = rs[0]
        touched = {first["pair"]["old"], first["pair"]["new"]}
        if any(r["pair"]["old"] in touched and r["pair"] != first["pair"] for r in rs[1:]):
            continue
        out.append(first)
    return sorted(out, key=lambda r: int(r["notice"]))


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, mid - half), min(1.0, mid + half))


def cluster_bootstrap(records, seed=61, reps=5000):
    """95% percentile interval for the proportion 'old', resampling journals."""
    cl = collections.defaultdict(lambda: [0, 0])
    for r in records:
        cl[r["journal"]][0] += r["state"] == "old"
        cl[r["journal"]][1] += 1
    groups = [cl[j] for j in sorted(cl)]
    if not groups:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    est = []
    for _ in range(reps):
        draw = rng.choices(groups, k=len(groups))
        est.append(sum(g[0] for g in draw) / sum(g[1] for g in draw))
    est.sort()
    return (est[int(0.025 * reps)], est[int(0.975 * reps) - 1])


def decide(lo, hi):
    if lo > 0.20:
        return "common"
    if hi < 0.10:
        return "rare"
    return "intermediate"


def corrected(p_old, ppv_old, npv_new):
    """Proportion truly 'old' given the human check of each machine class."""
    return p_old * ppv_old + (1 - p_old) * (1 - npv_new)


def check_sample(records, seed=62, per_class=30):
    rng = random.Random(seed)
    out = []
    for state in ("old", "new"):
        pool = [r for r in records if r["state"] == state]
        out += rng.sample(pool, min(per_class, len(pool)))
    rng.shuffle(out)  # the checker is not told the machine class
    return out

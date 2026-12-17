"""Main study. Refuses to run unless the frozen files match PROTOCOL.sha256. NOT RUN at protocol stage."""
import collections, csv, datetime, hashlib, json, pathlib, random, sys
import eutils as E
import parser as P
import analysis as A

STUDY = pathlib.Path(__file__).resolve().parent.parent


def verify_freeze():
    for line in (STUDY / "PROTOCOL.sha256").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if hashlib.sha256((STUDY / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"frozen file changed: {name}")


def notice_date(art):
    """Earliest full publication date in the XML; missing month or day counts as the last possible."""
    dates = []
    for d in art.iter("pub-date"):
        y = d.findtext("year")
        if y and d.get("pub-type", d.get("date-type", "")) not in ("pmc-release", "nihms-submitted"):
            dates.append(datetime.date(int(y), int(d.findtext("month") or 12), min(int(d.findtext("day") or 28), 28)))
    return min(dates) if dates else None


def main():
    verify_freeze()
    today = datetime.date.today()
    ids = (STUDY / "data" / "main_frame_pmcids.txt").read_text().split()
    used = set((STUDY / "pilot" / "pilot_pmcids.txt").read_text().split()
               + (STUDY / "pilot" / "validation_pmcids.txt").read_text().split()
               + (STUDY / "pilot" / "fullframe_pmcids.txt").read_text().split())
    flow = collections.Counter(frame=len(ids), excluded_development_or_validation=len(used))
    notices = []
    for pmcid, art in E.fetch_pmc([i for i in ids if i not in used], batch=50):
        flow["fetched"] += 1
        if art.get("article-type") != "correction":
            flow["not_a_correction"] += 1; continue
        date = notice_date(art)
        if date is None or (today - date).days < 365:
            flow["too_recent_or_undated"] += 1; continue
        pairs = P.parse(P.body_text(art))
        if not pairs:
            flow["no_old_new_number_pair"] += 1; continue
        pmid = next((a.text for a in art.iter("article-id") if a.get("pub-id-type") == "pmid"), None)
        if not pmid:
            flow["no_notice_pmid"] += 1; continue
        notices.append({"notice": pmcid, "pmid": pmid, "notice_date": date.isoformat(), "pairs": pairs})
    links = E.fetch_pubmed([n["pmid"] for n in notices])
    for n in notices:
        t = links.get(n["pmid"], {}).get("erratum_for", [])
        n["article"] = t[0] if len(t) == 1 else None
    flow["not_linked_to_one_article"] = sum(n["article"] is None for n in notices)
    notices = [n for n in notices if n["article"]]
    originals = E.fetch_pubmed(sorted({n["article"] for n in notices}))
    records, unnamed = [], []
    for n in notices:
        o = originals.get(n["article"])
        if not o or not o["abstract"]:
            flow["no_pubmed_abstract"] += 1; continue
        # primary: pairs the notice itself places in the abstract; secondary: all other pairs
        for target, named in ((records, True), (unnamed, False)):
            pairs = [p for p in n["pairs"] if p["in_abstract"] is named]
            if not pairs:
                continue
            state, pair = A.classify(pairs, o["abstract"])
            if named:
                flow[f"abstract_{state}" if state in ("none", "both") else "located"] += 1
            target.append({**{k: n[k] for k in ("notice", "article", "notice_date")},
                           "state": state, "pair": pair, "journal": o["journal"], "pmcid": o["pmcid"]})
    primary = A.one_per_article(records)
    flow["primary_articles"] = len(primary)
    # negative control: the same pairs against another article's abstract
    others = [originals[r["article"]]["abstract"] for r in primary]
    random.Random(63).shuffle(others)
    false_hits = sum(A.classify([r["pair"]], a)[0] != "none" for r, a in zip(primary, others))
    k, n = sum(r["state"] == "old" for r in primary), len(primary)
    lo, hi = A.cluster_bootstrap(primary)
    result = {"access_date": today.isoformat(), "flow": flow, "k_old": k, "n": n,
              "proportion_old": k / n if n else None, "ci_journal_bootstrap": [lo, hi],
              "ci_wilson": A.wilson(k, n),
              "decision": A.decide(lo, hi) if n >= A.MIN_N else "no decision: fewer than 150 articles",
              "negative_control_located": false_hits}
    other = A.one_per_article(unnamed)
    kk = sum(r["state"] == "old" for r in other)
    result["secondary_notice_does_not_name_abstract"] = [kk, len(other), A.wilson(kk, len(other))]
    # secondary: the abstract in the PMC copy of the same articles
    want = {r["pmcid"]: r for r in primary if r["pmcid"]}
    states = collections.Counter()
    for pmcid, art in E.fetch_pmc(sorted(want), batch=25):
        text = " ".join(" ".join(a.itertext()) for a in art.findall("front/article-meta/abstract"))
        if pmcid in want and text:
            r = want[pmcid]
            states[f"pubmed_{r['state']}__pmc_{A.classify([r['pair']], text)[0]}"] += 1
    result["secondary_pmc_abstract"] = states
    for name, key in (("number_type", lambda r: P.number_type(r["pair"])),
                      ("notice_year", lambda r: r["notice_date"][:4])):
        groups = collections.defaultdict(list)
        for r in primary:
            groups[str(key(r))].append(r["state"] == "old")
        result["by_" + name] = {g: [sum(v), len(v), A.wilson(sum(v), len(v))] for g, v in sorted(groups.items())}
    out = STUDY / "results"; out.mkdir(exist_ok=True)
    (out / "primary.json").write_text(json.dumps(result, indent=1))
    with open(out / "records.csv", "w", newline="") as f:  # identifiers and numbers only, no abstract text
        w = csv.writer(f); w.writerow(["notice_pmcid", "article_pmid", "notice_date", "old", "new", "state"])
        for r in primary:
            w.writerow([r["notice"], r["article"], r["notice_date"], r["pair"]["old"], r["pair"]["new"], r["state"]])
    with open(out / "human_check.csv", "w", newline="") as f, open(out / "human_check_key.csv", "w", newline="") as g:
        w, key_w = csv.writer(f), csv.writer(g)
        w.writerow(["row", "notice_url", "pubmed_url", "value_A", "value_B", "context_words",
                    "notice_changes (A_to_B / B_to_A / neither)", "abstract_shows (A / B / both / neither)",
                    "number_is (result / identifier)"])
        key_w.writerow(["row", "machine_state", "old_is"])
        rng = random.Random(64)
        for i, r in enumerate(A.check_sample(primary), 1):
            p = r["pair"]
            a_is_old = rng.random() < 0.5
            va, vb = (p["old"], p["new"]) if a_is_old else (p["new"], p["old"])
            w.writerow([i, f"https://pmc.ncbi.nlm.nih.gov/articles/PMC{r['notice']}/",
                        f"https://pubmed.ncbi.nlm.nih.gov/{r['article']}/", va, vb,
                        " ".join(p["left"]) + " ___ " + " ".join(p["right"]), "", "", ""])
            key_w.writerow([i, r["state"], "A" if a_is_old else "B"])


if __name__ == "__main__":
    main()

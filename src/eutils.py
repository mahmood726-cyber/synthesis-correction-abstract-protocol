"""Minimal polite NCBI E-utilities client. Sends a generic tool name and no e-mail."""
import json, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
TOOL = "correction-abstract-study"
DELAY = 0.5  # seconds; NCBI limit without a key is 3 requests per second
FRAME_TERM = ('(correction[ti] OR corrigendum[ti] OR erratum[ti]) AND open access[filter] '
              'AND 2015:2024[pdat] AND abstract[body]')  # first pilot (development) frame
MAIN_TERM = ('(correction[ti] OR corrigendum[ti] OR erratum[ti]) AND open access[filter] '
             'AND 2000:2025[pdat] AND abstract[body]')


def call(endpoint, params, tries=4):
    data = urllib.parse.urlencode({**params, "tool": TOOL}).encode()
    for attempt in range(tries):
        time.sleep(DELAY)
        try:
            with urllib.request.urlopen(BASE + endpoint, data=data, timeout=120) as r:
                return r.read()
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))


def esearch_ids(db, term):
    res = json.loads(call("esearch.fcgi", {"db": db, "term": term, "retmax": 10000,
                                           "retmode": "json"}))["esearchresult"]
    ids = res["idlist"]
    if not ids or len(ids) != int(res["count"]):
        raise RuntimeError(f"incomplete search: {len(ids)} of {res['count']}")
    return sorted(ids, key=int)


def strip_personal(article):
    """Remove author, affiliation and e-mail elements in place."""
    drop = {"contrib-group", "author-notes", "email", "aff", "ack", "funding-group", "ref-list"}
    for parent in list(article.iter()):
        for child in list(parent):
            if child.tag in drop:
                parent.remove(child)  # its trailing text goes too; body paragraphs are unaffected
    return article


def fetch_pmc(ids, batch=20):
    """Yield (pmcid_digits, article element) with personal elements removed."""
    for i in range(0, len(ids), batch):
        root = ET.fromstring(call("efetch.fcgi", {"db": "pmc", "id": ",".join(ids[i:i + batch]),
                                                  "retmode": "xml"}))
        for art in root.iter("article"):
            pmcid = None
            for aid in art.iter("article-id"):
                if aid.get("pub-id-type") in ("pmc", "pmcid", "pmcaid"):
                    pmcid = (aid.text or "").replace("PMC", "")
                    if aid.get("pub-id-type") in ("pmc", "pmcid"):
                        break
            yield pmcid, strip_personal(art)


def main_frame(first=2000, last=2025):
    """All notice candidates, searched month by month to stay under the 10,000 cap."""
    import calendar
    ids = set()
    for y in range(first, last + 1):
        term = f"{MAIN_TERM} AND {y}[pdat]"
        res = json.loads(call("esearch.fcgi", {"db": "pmc", "term": term, "retmax": 0,
                                               "retmode": "json"}))["esearchresult"]
        n = int(res["count"])
        if n == 0:
            continue
        if n < 9999:
            ids.update(esearch_ids("pmc", term))
        else:
            for m in range(1, 13):
                d = calendar.monthrange(y, m)[1]
                ids.update(esearch_ids("pmc", f"{MAIN_TERM} AND {y}/{m:02d}/01:{y}/{m:02d}/{d}[pdat]"))
    return sorted(ids, key=int)


def fetch_pubmed(pmids, batch=200):
    """pmid -> {'abstract', 'journal', 'erratum_for'}; held in memory only, never written out."""
    out = {}
    for i in range(0, len(pmids), batch):
        root = ET.fromstring(call("efetch.fcgi", {"db": "pubmed", "id": ",".join(pmids[i:i + batch]),
                                                  "retmode": "xml"}))
        for art in root.findall("PubmedArticle"):
            out[art.findtext("MedlineCitation/PMID")] = pubmed_record(art)
    return out


def pubmed_record(art):
    parts = art.findall("MedlineCitation/Article/Abstract/AbstractText")
    return {
        "abstract": " ".join("".join(a.itertext()) for a in parts),
        "journal": art.findtext("MedlineCitation/MedlineJournalInfo/NlmUniqueID") or "",
        "pmcid": next((a.text.replace("PMC", "") for a in art.findall("PubmedData/ArticleIdList/ArticleId")
                       if a.get("IdType") == "pmc" and a.text), None),
        "erratum_for": [c.findtext("PMID") for c in art.iter("CommentsCorrections")
                        if c.get("RefType") == "ErratumFor" and c.findtext("PMID")],
    }

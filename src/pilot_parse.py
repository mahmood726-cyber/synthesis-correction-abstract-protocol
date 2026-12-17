import collections, glob, io, json, pathlib, sys
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import parser as P

xml_dir = pathlib.Path(sys.argv[1]); study = pathlib.Path(__file__).resolve().parent.parent
rows, c = [], collections.Counter()
for f in sorted(xml_dir.glob("*.xml")):
    art = ET.parse(f).getroot()
    c["fetched"] += 1
    if art.get("article-type") != "correction":
        c["not_correction_type"] += 1; continue
    text = P.body_text(art)
    if not text:
        c["no_body"] += 1; continue
    c["correction_with_body"] += 1
    if P.ABSTRACT.search(text): c["mentions_abstract"] += 1
    pairs = P.parse(text)
    if pairs: c["any_number_pair"] += 1
    ab = [p for p in pairs if p["in_abstract"]]
    if ab: c["abstract_number_pair"] += 1
    for p in pairs:
        rows.append({"pmcid": f.stem, **p})
(study / "pilot" / "pilot_pairs.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
c["pairs"] = len(rows); c["abstract_pairs"] = sum(r["in_abstract"] for r in rows)
print(dict(c))

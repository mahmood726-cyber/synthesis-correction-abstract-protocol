"""Held-out precision set: random notices from the main frame, excluding all earlier pilot notices."""
import pathlib, random, sys
import xml.etree.ElementTree as ET
from eutils import MAIN_TERM, esearch_ids, fetch_pmc

out = pathlib.Path(sys.argv[1]); study = pathlib.Path(__file__).resolve().parent.parent
ids = esearch_ids("pmc", MAIN_TERM)
(study / "data" / "main_frame_pmcids.txt").write_text("\n".join(ids) + "\n")
used = set()
for name in ("pilot_pmcids.txt", "fullframe_pmcids.txt"):
    used |= set((study / "pilot" / name).read_text().split())
val = sorted(random.Random(6102).sample([i for i in ids if i not in used], 500), key=int)
(study / "pilot" / "validation_pmcids.txt").write_text("\n".join(val) + "\n")
n = 0
for pmcid, art in fetch_pmc(val, batch=25):
    (out / f"{pmcid}.xml").write_bytes(ET.tostring(art)); n += 1
print(len(ids), "frame;", n, "fetched")

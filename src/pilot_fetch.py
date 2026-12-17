import random, sys, pathlib
import xml.etree.ElementTree as ET
from eutils import FRAME_TERM, esearch_ids, fetch_pmc

out = pathlib.Path(sys.argv[1]); study = pathlib.Path(__file__).resolve().parent.parent
ids = esearch_ids("pmc", FRAME_TERM)
(study / "data" / "frame_pmcids.txt").write_text("\n".join(ids) + "\n")
pilot = sorted(random.Random(6100).sample(ids, 300), key=int)
(study / "pilot" / "pilot_pmcids.txt").write_text("\n".join(pilot) + "\n")
n = 0
for pmcid, art in fetch_pmc(pilot):
    (out / f"{pmcid}.xml").write_bytes(ET.tostring(art)); n += 1
print(len(ids), "frame;", n, "fetched")

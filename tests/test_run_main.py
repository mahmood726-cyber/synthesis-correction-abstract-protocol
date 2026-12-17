"""End-to-end on synthetic records with the network replaced."""
import json, pathlib, sys
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import run_main as R


def test_synthetic_run(tmp_path, monkeypatch):
    for d, n in (("data", "main_frame_pmcids.txt"), ("pilot", "pilot_pmcids.txt"),
                 ("pilot", "validation_pmcids.txt"), ("pilot", "fullframe_pmcids.txt")):
        (tmp_path / d).mkdir(exist_ok=True)
        (tmp_path / d / n).write_text("10\n" if d == "data" else "")
    notice = ET.fromstring(
        "<article article-type='correction'><front><article-meta><article-id pub-id-type='pmid'>1</article-id>"
        "<pub-date pub-type='epub'><year>2020</year></pub-date></article-meta></front><body><p>In the Abstract, "
        "\u201c14 patients died\u201d should read \u201c41 patients died\u201d.</p></body></article>")
    original = ET.fromstring("<article><front><article-meta><abstract><p>41 patients died</p></abstract>"
                             "</article-meta></front></article>")
    monkeypatch.setattr(R, "STUDY", tmp_path)
    monkeypatch.setattr(R, "verify_freeze", lambda: None)
    monkeypatch.setattr(R.E, "fetch_pmc", lambda ids, batch=20: [("10", notice)] if "10" in ids else [("20", original)])
    records = {"1": {"erratum_for": ["2"]},
               "2": {"abstract": "14 patients died", "journal": "j", "pmcid": "20", "erratum_for": []}}
    monkeypatch.setattr(R.E, "fetch_pubmed", lambda ids: {i: records[i] for i in ids})
    R.main()
    res = json.loads((tmp_path / "results" / "primary.json").read_text())
    assert (res["k_old"], res["n"]) == (1, 1) and res["decision"].startswith("no decision")
    assert res["secondary_pmc_abstract"] == {"pubmed_old__pmc_new": 1}

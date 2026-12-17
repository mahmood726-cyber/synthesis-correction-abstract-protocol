import sys, pathlib
import xml.etree.ElementTree as ET
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import parser as P
import analysis as A
import eutils as E


def pairs(t):
    return P.parse(P.clean(t))


def test_quoted_old_new_in_abstract():
    r = pairs("Page 691, Abstract, line one, the text \u201cOf 6,311 patients\u201d should read \u201cOf 6113 patients\u201d.")
    assert [(p["old"], p["new"], p["in_abstract"]) for p in r] == [("6311", "6113", True)]


def test_reversed_order_and_given_as():
    r = pairs("In the Abstract, it should read \u2018mortality was 12% overall\u2019 instead of \u2018mortality was 21% overall\u2019.")
    assert (r[0]["old"], r[0]["new"]) == ("21", "12")
    r = pairs("\u201crate of 5.1 per year\u201d was incorrectly given as \u201crate of 1.5 per year\u201d.")
    assert (r[0]["old"], r[0]["new"]) == ("1.5", "5.1")


def test_block():
    r = pairs("A correction has been made to Abstract. This sentence previously stated:\n"
              "\u201cEnergy ranged from 3.8 to 9.7 units in all proteins.\u201d\nThe corrected sentence appears below:\n"
              "\u201cEnergy ranged from 3.4 to 9.7 units in all proteins.\u201d")
    assert [(p["old"], p["new"], p["in_abstract"]) for p in r] == [("3.8", "3.4", True)]


def test_location_outside_abstract():
    r = pairs("In the Results section, \u201c14 patients died\u201d should read \u201c41 patients died\u201d.")
    assert r[0]["in_abstract"] is False
    assert pairs("In the graphical abstract, \u201c14 patients died\u201d should read \u201c41 patients died\u201d.")[0]["in_abstract"] is False


@pytest.mark.parametrize("old,new", [
    ("registered 02/14/2017 at the registry", "registered 06/18/2020 at the registry"),
    ("trial NCT 03053076 was registered", "trial NCT 04440670 was registered"),
    ("as shown in Table 2 above", "as shown in Table 3 above"),
    ("the dose was 1.0 mg daily", "the dose was 1.00 mg daily"),
    ("rates of 23% and 3% respectively", "rates of 3% and 23% respectively"),
    ("an entirely different statement about 4 mice", "we recruited 9 adults from two sites in spring"),
])
def test_rejected(old, new):
    assert pairs(f"\u201c{old}\u201d should read \u201c{new}\u201d.") == []


PAIR = {"old": "6311", "new": "6113", "left": ["of"], "right": ["patients", "had"]}


def test_locate_is_symmetric():
    swapped = {**PAIR, "old": PAIR["new"], "new": PAIR["old"]}
    for text, a, b in [("Of 6,311 patients had asthma", "old", "new"), ("Of 6113 patients had it", "new", "old"),
                       ("6311 mice", "none", "none"), ("Of 6311 patients. Of 6113 patients.", "both", "both")]:
        assert P.locate(PAIR, text) == a and P.locate(swapped, text) == b


def test_one_per_article_and_estimators():
    p = {**PAIR, "in_abstract": True, "order": 0}
    assert A.classify([p], "Of 6113 patients had asthma")[0] == "new"
    assert A.classify([p], "nothing here")[0] == "none"
    rec = lambda n, a, s: {"notice": n, "article": a, "notice_date": "2020-01-0" + n, "state": s,
                           "pair": p, "journal": a}
    assert [r["notice"] for r in A.one_per_article([rec("2", "x", "old"), rec("1", "x", "new"), rec("3", "y", "none")])] == ["1"]
    lo, hi = A.wilson(30, 100)
    assert abs(lo - 0.2189) < 1e-3 and abs(hi - 0.3958) < 1e-3
    assert A.decide(0.21, 0.4) == "common" and A.decide(0.02, 0.09) == "rare" and A.decide(0.15, 0.25) == "intermediate"
    assert A.corrected(0.3, 1.0, 1.0) == pytest.approx(0.3)
    assert A.cluster_bootstrap([rec("1", "a", "old"), rec("2", "b", "old")]) == (1.0, 1.0)


def test_personal_elements_removed_and_pubmed_record():
    art = ET.fromstring("<article><front><contrib-group><email>a@b.c</email></contrib-group></front><body><p>x</p></body></article>")
    assert b"a@b.c" not in ET.tostring(E.strip_personal(art))
    rec = E.pubmed_record(ET.fromstring(
        "<PubmedArticle><MedlineCitation><PMID>1</PMID><Article><Abstract><AbstractText>A 5</AbstractText></Abstract></Article>"
        "<CommentsCorrectionsList><CommentsCorrections RefType='ErratumFor'><PMID>9</PMID></CommentsCorrections>"
        "</CommentsCorrectionsList></MedlineCitation></PubmedArticle>"))
    assert rec["erratum_for"] == ["9"] and rec["abstract"] == "A 5"


def test_human_check_scoring():
    import score_check as S
    key = {"1": {"row": "1", "machine_state": "old", "old_is": "B"}}
    row = {"row": "1", "notice_changes (A_to_B / B_to_A / neither)": "B_to_A",
           "abstract_shows (A / B / both / neither)": "B", "number_is (result / identifier)": "result"}
    assert S.score([row], key, 0.4)["ppv_old"] == 1.0
    assert S.score([{**row, "abstract_shows (A / B / both / neither)": "A"}], key, 0.4)["corrected_proportion_old"] == pytest.approx(0.0)


def test_notice_location_with_quoted_section_names():
    r = pairs("The first sentence of the \u2018Results\u2019 in the \u2018Abstract\u2019 reads as:\n"
              "Among 512 patients the rate rises from 48.7 to 77.1% of cases.\nShould read:\n"
              "Among 512 patients the rate rises from 48.7 to 86.7% of cases.")
    assert [(p["old"], p["new"], p["in_abstract"]) for p in r] == [("77.1", "86.7", True)]


def test_stopwords_alone_do_not_locate():
    assert P.locate({"old": "2", "new": "1", "left": ["of", "the"], "right": ["and"]}, "of the 2 and") == "none"

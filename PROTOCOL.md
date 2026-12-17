# Protocol (study 61): after a correction notice changes a number, does the PubMed abstract still show the old one?

AI-drafted, 17 December 2026. The main outcome has not been computed. Nothing is published. The freeze is the file list in `PROTOCOL.sha256`; it is not yet externally time-stamped (do that before the main run).

## 1. Question and population
Correction notices that themselves say a number in the **abstract** changes from an old value to a new one.

**Frame.** PMC records returned by `eutils.MAIN_TERM`: title contains correction, corrigendum or erratum; open-access subset; publication date 2000-2025; "abstract" in the body. 5,253 records on 17 December 2026, saved in `data/main_frame_pmcids.txt`.

**Excluded before any outcome:** every notice used to build or test the parser (the three lists in `pilot/`).

**Eligibility, applied by `run_main.py` in this order**
1. XML `article-type` is `correction`.
2. Earliest publication date in the XML is at least 365 days before the access date.
3. The parser finds an old/new number pair, placed in the abstract by the notice's own words (section 2).
4. The notice has a PubMed record with exactly one `ErratumFor` link.
5. The linked article has a PubMed abstract.
6. The pair can be located in that abstract: the old **or** the new value appears next to the pair's context words. This rule is the same for both values, so eligibility does not depend on the answer. If both appear, the case is counted and excluded.

**Unit:** the corrected article. One value per article: the first located pair in the earliest eligible notice. The article is dropped if a later notice moves the same value again.

## 2. Parsing rules (`src/parser.py`, frozen)
- Input is the notice body only; tables, figures and reference lists are skipped.
- Pair forms: quoted "old should read / has been corrected to / now reads new"; "should read new instead of old"; "new was incorrectly given as old"; blocks such as "previously stated: A ... the corrected sentence appears below: B".
- The two wordings must be at least half identical. A changed number is a one-to-one replacement with at most three changed words and at least one context word.
- Rejected: equal values (1.0 and 1.00), swapped values, years, dates, numbers with a leading zero, registry and DOI numbers, table, figure, page and reference numbers.
- "In the abstract" means the nearest earlier sentence that names a place names the abstract (not a graphical, video or conference abstract).
- Location in an abstract (`locate`): same numeric value, within six tokens of at least two context words (one if the pair has only one), of which at least one is not a stop word.

## 3. Outcome and analysis
**Primary estimand.** Among eligible articles, the proportion whose PubMed abstract on the access date shows the old value and not the new one.

**Interval.** 95% percentile bootstrap resampling journals (5,000 draws, seed 61). A Wilson interval is also reported.

**Decision rule.** "Common" if the lower limit is above 20%; "rare" if the upper limit is below 10%; otherwise "intermediate". With fewer than 150 articles, report the numbers and make no decision.

**Sampling.** A census of the frame after exclusions; there is no random selection. The interval treats these notices as a sample of correction practice. Seeds: 61 bootstrap, 62 human-check draw, 63 negative control, 64 check-sheet order. Development seeds were 6100, 6101, 6102.

**Secondary (descriptive, with Wilson intervals)**
1. The same outcome for number pairs that the notice does not place in the abstract but that can be located there.
2. The abstract in the PMC copy of the same articles, cross-tabulated with PubMed.
3. By number type (percentage, P value, effect estimate, integer, other) and by notice year.
4. Negative control: share of pairs "located" in another article's abstract (false-match rate).

Publisher websites are not examined, and no claim about them will be made. Changes of direction or significance, and a by-publisher table, were in the shortlist and are dropped: the sample is too small and the program cannot judge them reliably.

## 4. Human check (about 1.5 hours, no clinical knowledge)
`results/human_check.csv`: up to 30 machine-"old" and 30 machine-"new" articles, shuffled, without the machine answer. For each: open the notice and the PubMed page; record which of values A and B replaces which, which one the abstract shows, and whether the number is a result or an identifier (gene, strain, code). Do not open the key file first.

`python src/score_check.py` gives the share of each machine class confirmed, and the corrected proportion p x PPV(old) + (1 - p) x (1 - NPV(new)). The decision rule is applied to both the machine and the corrected interval. **If they disagree, the conclusion is "inconclusive".** The corrected interval ignores the uncertainty of PPV and NPV; say so in the paper. Identifiers are also removed in a labelled sensitivity count among checked rows only.

A second, independently written implementation must re-derive k and n from the same PMIDs before any write-up.

## 5. Pilot (development only; excluded from the main run)
| Set | Draw | Use |
|---|---|---|
| A | 300 from the frame limited to 2015-2024 | build the parser |
| B | 2,000 from all 98,235 correction-titled open-access records (list saved; the drawing function was later removed) | test a wider frame, then further development |
| C | 500 from the main frame, excluding A and B | held-out test of the frozen number-pair rules |

- Set C: 394 corrections; 25 eligible-type notices. The drafter (AI, not a human) judged 22 of 25 to be real result changes placed in the abstract (88%; Wilson 95% about 70-96%). The 3 errors were a strain number, a mutation name and a gene name. The code was not changed after set C.
- Set B, any location in the article: only 23 of 40 parsed notices were real result changes (58%). This is why the primary population is restricted to notices that name the abstract.
- Recall was not measured. Many notices give only the new text and cannot be used.
- Expected primary sample: about 4,350 records x 25/500 = **about 220** (rough range 150-320). The shortlist asked for 300; that bar is **not** met.
- The pilot computed only whether either value could be located. Which value the abstract showed was never printed or saved.

## 6. Limits
1. PMC open-access subset only; journals that deposit notices there are not all journals.
2. Only notices that state both old and new wording. Those may be the more careful journals, which could lower the stale proportion.
3. The abstract is read on one date; when it was changed is not known.
4. "Old value shown" does not show that anyone was misled, or who failed to update the record (publisher or NLM).
5. Matching can miss rewritten abstracts; those cases drop out as "not located".
6. Some changed numbers are identifiers, not results (3 of 25 in set C).
7. Precision was judged by the AI that wrote the parser.
8. Novelty check was short: two PubMed queries plus the shortlist's search found no study of this question. Repeat it, including Scholar, Embase and OpenAlex, before the paper.

## 7. Data, licences, ethics
NCBI E-utilities only, tool name `correction-abstract-study`, no e-mail, at most 2 requests a second. Notices are open-access subset items under mixed licences (mostly CC BY; some NC or ND; a few unstated). Abstracts remain copyright of their owners: they are read in memory and never saved or republished. Saved outputs are PMIDs, PMCIDs, numbers and at most ten context words. Author, affiliation and e-mail elements are removed on download. No human participants. Report totals; do not rank or blame named articles.

## 8. Run
```
python -m pytest -q tests
python src/run_main.py      # refuses to run if a frozen file changed
# human check, then:
python src/score_check.py
```
The main run streams about 4,400 small XML files and writes under 1 MB.

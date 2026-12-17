# Amendment 1 (study 61): an added scoring of the human check

Declared 17 December 2026, before any row of the check sheet was answered. On that date the answer columns of
`human_check/check_sheet.xlsx` and `results/human_check.csv` were read by program and were all empty. The main
results had already been computed and seen, so this amendment is not part of the frozen protocol. It was drafted by
an AI assistant after an AI review of the study. It changes no frozen file, no case in the sheet and no question
asked of the checker.

## Why
The frozen scorer (`src/score_check.py`) marks a row "not confirmed" when the checker does not confirm both the
direction of the change and the value the program saw. For a row the program read as "new", its correction formula
then treats every unconfirmed row as truly "old". A row rejected for another reason (for example, the checker finds
that the notice states neither direction, or that the abstract shows neither value) therefore raises the estimate.

## The added scoring (`code/score_amendment1.py`)
1. Each checked row is classed from the checker's answers alone. "Old": column G gives a direction and column H shows
   the value that direction says was replaced. "New": column H shows the replacing value. "Rejected": column G is
   "neither", or column H is "both" or "neither".
2. a = share of checked machine-"old" rows classed old; b = share of checked machine-"new" rows classed old.
   Rejected rows stay in both denominators and are not counted as old.
3. Corrected proportion = p x a + (1 - p) x b, where p is the machine proportion. The two limits of the machine
   interval are moved in the same way and the frozen decision rule is applied to them. As in the protocol, the
   uncertainty of a and b is ignored.
4. Rejected rows are reported as a count for each machine class.
5. The same figures are also given after leaving out rows the checker marked "identifier". This is a sensitivity
   figure among checked rows only; p still includes identifiers.

## Reporting
The frozen scoring and this one are both reported, whatever they show. If the decisions from the machine interval,
the frozen corrected interval and the added corrected interval are not all the same, the conclusion is
"inconclusive".

## Run
```
python -X utf8 code/score_filled_sheet.py    # runs the frozen scorer, then this one
```

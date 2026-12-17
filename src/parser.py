"""Parse old/new number pairs from a correction notice. Uses the notice only, never the abstract."""
import difflib, re, unicodedata

BLOCK = {"p", "title", "sec", "disp-quote", "list-item", "list", "boxed-text", "abstract", "label", "def"}
SKIP = {"table-wrap", "fig", "xref", "disp-formula", "supplementary-material", "ref-list"}


def body_text(article):
    body = article.find("body")
    out = []

    def walk(e):
        if e.tag in SKIP:
            out.append(e.tail or "")
            return
        if e.tag in BLOCK:
            out.append("\n")
        out.append(e.text or "")
        for c in e:
            walk(c)
        if e.tag in BLOCK:
            out.append("\n")
        out.append(e.tail or "")

    if body is not None:
        walk(body)
    return clean("".join(out))


def clean(text):
    text = text.replace("\u00b7", ".").replace("\u2212", "-").replace("\u2010", "-").replace("\u2011", "-")
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[^\S\n]+", " ", text)
    return re.sub(r" ?\n[ \n]*", "\n", text).strip()


NUM = r"\d+(?:,\d{3})*(?:\.\d+)?|\.\d+"
TOKEN = re.compile(rf"{NUM}|[^\W\d_]+|\S")


def tokens(s):
    return TOKEN.findall(s)


def is_num(t):
    return bool(re.fullmatch(NUM, t))


def value(t):
    return float(t.replace(",", ""))


def is_word(t):
    return t.isalpha()


def is_identifier_or_date(a, b, left, right):
    """Registry numbers, DOIs and dates are not results."""
    if any(x.startswith("0") and "." not in x and len(x) > 1 for x in (a, b)):
        return True
    if all(re.fullmatch(r"(19|20)\d\d", x) for x in (a, b)):
        return True
    near = left[-3:] + right[:2]
    return "/" in near[-4:] or any(t in {"nct", "doi", "crd", "isrctn", "orcid", "pmid"} for t in left[-3:])


NOT_DATA = {"table", "tables", "figure", "fig", "page", "pages", "ref", "reference", "references",
            "section", "line", "paragraph", "equation", "eq", "volume", "issue", "affiliation", "doi"}


def number_pairs(old, new, window=5):
    """Changed numbers between two versions of the same wording."""
    a, b = tokens(old), tokens(new)
    sm = difflib.SequenceMatcher(None, [t.lower() for t in a], [t.lower() for t in b], autojunk=False)
    matched = sum(m.size for m in sm.get_matching_blocks())
    if not a or not b or matched / min(len(a), len(b)) < 0.5:
        return []
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "replace":
            continue
        na = [i for i in range(i1, i2) if is_num(a[i])]
        nb = [j for j in range(j1, j2) if is_num(b[j])]
        words = max(sum(map(is_word, a[i1:i2])), sum(map(is_word, b[j1:j2])))
        if not na or len(na) != len(nb) or words > 3:
            continue
        for i, j in zip(na, nb):
            if value(a[i]) == value(b[j]):
                continue
            left = [t.lower() for t in a[max(0, i - window):i]]
            right = [t.lower() for t in a[i + 1:i + 1 + window]]
            if left and left[-1].strip(".") in NOT_DATA or len(left) > 1 and left[-1] == "." and left[-2] in NOT_DATA:
                continue
            if is_identifier_or_date(a[i], b[j], left, right):
                continue
            ctx = [t for t in left + right if is_word(t)]
            if not ctx:
                continue
            out.append({"old": a[i].replace(",", ""), "new": b[j].replace(",", ""),
                        "left": left, "right": right})
    return out


Q = r'(?:\u201c([^\u201c\u201d]{1,1200}?)\u201d|"([^"\n]{1,1200}?)"|\u2018((?:[^\u2018\u2019\n]|\u2019(?=\w)){1,800}?)\u2019(?!\w)|(?<!\w)\'((?:[^\'\n]|\'(?=\w)){1,800}?)\'(?!\w))'
READ = (r"(?:(?:should|must)(?: instead| now| have| correctly| therefore)* "
        r"(?:read|be|state|say)(?: as)?(?: (?:replaced|changed|corrected|revised|amended) (?:with|by|to|as))?"
        r"|(?:has|have) (?:now )?been (?:corrected|changed|revised|amended|replaced) (?:to|with|by)(?: read)?"
        r"|is corrected to(?: read)?|now reads?(?: as)?"
        r"|(?:has|have) (?:now )?been updated to (?:read|state))")
PAT_OLD_NEW = re.compile(Q + r"[^\u201c\u201d\"]{0,60}?" + READ + r"[ :,\n]{0,4}" + Q, re.I)
# "... X was incorrectly given as Y": X is the correct value, Y the printed error
PAT_GIVEN_AS = re.compile(Q + r"[^\u201c\u201d\"\n]{0,60}?(?:was|were) (?:incorrectly|wrongly|erroneously|mistakenly) "
                          r"(?:given|written|reported|stated|listed|printed|published|shown) as " + Q, re.I)
PAT_NEW_OLD = re.compile(READ + r"[ :,]{0,3}" + Q + r"[ ,.]{0,3}(?:instead of|rather than|and not|not)[ :]{1,3}" + Q, re.I)

T_OLD = re.compile(
    r"(?:(?:previously|originally|incorrectly|erroneously|mistakenly) (?:read|reads|stated|states|reported|appeared as|written as)"
    r"|(?:original|incorrect|previous) (?:\w+ )?(?:sentence|text|statement|version)(?: (?:read|reads|stated|was))?"
    r"|the (?:following )?sentences? (?:in|from) the abstract|\breads as)(?: as follows| as)?[ ]?[:\n,]", re.I)
T_NEW = re.compile(
    r"(?:(?:it |this |the sentence |the text )?" + READ +
    r"|(?:corrected|correct|revised) (?:\w+ )?(?:sentence|text|statement|version|paragraph)s? "
    r"(?:is|are|should read|reads|read|appears?)(?: below| as follows| shown below)?"
    r"|is restated as|the correct(?:ed)? (?:sentence|text) is)(?: as follows)?[ ]?[:\n,.]", re.I)


def pick(groups):
    return next(g for g in groups if g is not None)


def statements(text):
    """(start, end, old, new, pattern) in order of appearance."""
    found = []
    for m in PAT_OLD_NEW.finditer(text):
        g = m.groups()
        found.append((m.start(), m.end(), pick(g[:4]), pick(g[4:]), "quoted_old_new"))
    for m in PAT_GIVEN_AS.finditer(text):
        g = m.groups()
        found.append((m.start(), m.end(), pick(g[4:]), pick(g[:4]), "quoted_given_as"))
    for m in PAT_NEW_OLD.finditer(text):
        g = m.groups()
        found.append((m.start(), m.end(), pick(g[4:]), pick(g[:4]), "quoted_new_old"))
    for m in T_OLD.finditer(text):
        n = T_NEW.search(text, m.end(), m.end() + 2500)
        if not n:
            continue
        old = text[m.end():n.start()].strip(' \n"\u201c\u201d')
        rest = text[n.end():].lstrip(' \n"\u201c\u2018:')
        new = rest.split("\n")[0][:int(len(old) * 1.6) + 40]
        if not old or not new or T_OLD.search(old):
            continue
        found.append((m.start(), n.end() + len(new), old, new, "block"))
    return sorted(found)


CUE = re.compile(r"\b(abstract|introduction|background|methods?|results?|discussion|conclusions?|tables?|"
                 r"figures?|fig\.|section|paragraph|page|keywords|highlights|summary|main text|appendix)\b", re.I)
ABSTRACT = re.compile(r"(?<!graphical )(?<!graphic )(?<!video )(?<!conference )\babstract\b(?! screening| book)", re.I)


def mask_quotes(s):
    """Hide quoted article text, but keep short quoted place names such as 'Abstract'."""
    return re.sub(Q, lambda m: m.group(0) if len(m.group(0)) <= 30 else " Q ", s)


def location(lead):
    """True/False if the lead-in names a place, None if it names none."""
    parts = [p for p in re.split(r"(?<=[.;])\s+(?=[A-Z])|\n", mask_quotes(lead)) if CUE.search(p)]
    if not parts:
        return None
    return bool(ABSTRACT.search(parts[-1]))


def parse(text):
    """All changed-number pairs, each flagged for whether the notice places it in the abstract."""
    out, prev_end, here = [], 0, False
    for start, end, old, new, pattern in statements(text):
        loc = location(text[max(prev_end, start - 400):start + 0])
        if loc is not None:
            here = loc
        prev_end = max(prev_end, end)
        pairs = number_pairs(old, new)
        changes = {(p["old"], p["new"]) for p in pairs}
        for p in pairs:
            if (p["new"], p["old"]) in changes:  # two values swapped: no single "old" value
                continue
            p.update(in_abstract=here, pattern=pattern, order=start)
            if not any(all(p[k] == q[k] for k in ("old", "new", "left", "right")) for q in out):
                out.append(p)
    return out


STOP = set("a an and as at be by for from has have in is it of on or than that the their there these this "
           "to was were which with we our not no p n vs per after before between".split())


def locate(pair, abstract, window=6):
    """'old', 'new', 'both' or 'none'. Symmetric in the two values."""
    toks = [t.lower() for t in tokens(clean(abstract))]
    ctx = {t for t in pair["left"] + pair["right"] if is_word(t)}
    need = min(2, len(ctx))
    content = ctx - STOP  # at least one of these must be near the number
    hit = {"old": False, "new": False}
    for i, t in enumerate(toks):
        if not is_num(t):
            continue
        near = set(toks[max(0, i - window):i] + toks[i + 1:i + 1 + window])
        for side in hit:
            if need and value(t) == value(pair[side]) and len(ctx & near) >= need and content & near:
                hit[side] = True
    if hit["old"] and hit["new"]:
        return "both"
    return "old" if hit["old"] else "new" if hit["new"] else "none"


def number_type(pair):
    left, right = pair["left"], pair["right"]
    if right[:1] == ["%"] or right[:2] == ["percent"]:
        return "percentage"
    if "p" in left[-3:] and any(t in {"=", "<", ">"} for t in left[-2:]):
        return "p_value"
    if {"or", "hr", "rr", "irr", "aor", "ahr", "smd", "md", "ci"} & {t for t in left if len(t) > 1} - ({"or"} if "ci" not in left + right and "=" not in left else set()):
        return "effect_estimate"
    if all("." not in pair[k] for k in ("old", "new")):
        return "integer"
    return "other_decimal"


def choose_pair(pairs):
    """One pair per notice, fixed rule: first in notice order among pairs the abstract can locate."""
    return min(pairs, key=lambda p: (not p["in_abstract"], p["order"]))

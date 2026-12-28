# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
"""Recognizer of the law-reference texts (FS-001 §7.3), a pure function.

No odoo import at module level: the data generator imports ``norm_code`` from here.
Ported from ``parse()`` / ``match()`` of the reference engine ``concordanza.py``.
"""

from __future__ import unicode_literals

import re

SUFF = r"(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies)"

# Norm codes that need the year to stay unique (two different laws with the same number)
_COLLIDING = {("DL", "34"), ("DL", "70")}
_LABEL_RE = re.compile(r"^\s*(D\.?\s?Lgs\.?|DPR|DL|L\.?)\s*(\d+)\s*/\s*(\d{2,4})\s*$", re.IGNORECASE | re.UNICODE)

# (regex on the lowercase text, code); first match wins, the order matters
_NORM_PATTERNS = [
    (r"331", "DL331"),
    (r"633|d\.?\s?p\.?\s?r|drp", "DPR633"),
    (r"41/95|41/1995", "DL41"),
    (r"190/2014|190/14|l190|ls2015|legge 190", "L190"),
    (r"244/2007", "L244"),
    (r"98/2011", "DL98"),
    (r"67/1988", "L67"),
    (r"196/97|196/1997", "L196"),
    (r"49/1987|49/87", "L49"),
    (r"537", "L537"),
    (r"388/2000", "L388"),
    (r"34/2020", "DL34_2020"),
    (r"178/2020", "L178"),
    (r"413/91|413/1991", "L413"),
]
# letter of art. 17 c. 6 DPR 633/72 deduced from the nature of the tax
_RC6_BY_NATURE = {
    "N6.3": "a",
    "N6.4": "a-bis",
    "N6.7": "a-ter",
    "N6.5": "b",
    "N6.6": "c",
    "N6.8": "d-bis,d-ter,d-quater",
}
_ART_7 = ("7", "7-bis", "7-ter", "7-quater", "7-quinquies", "7-sexies", "7-septies")
_NORM_ONLY_ART = {"L190": ("1", "54-89"), "L244": ("1", "96-117"), "L67": ("8", "35")}


def norm_code(label):
    """«DPR 633/72» -> ``DPR633``, «DL 34/2020» -> ``DL34_2020`` (year only where two laws collide)."""
    match = _LABEL_RE.match(label or "")
    if not match:
        raise ValueError("Norm label not recognised: %r" % (label,))
    prefix = re.sub(r"[^A-Za-z]", "", match.group(1)).upper()
    number, year = match.group(2), match.group(3)
    if (prefix, number) in _COLLIDING:
        year = year if len(year) == 4 else ("19" if int(year) >= 50 else "20") + year
        return "%s%s_%s" % (prefix, number, year)
    return "%s%s" % (prefix, number)


# the TU as people name it: «TU», «T.U. IVA», «testo unico», «D.Lgs. 10/2026», «decreto legislativo n. 10/26»
_TU = re.compile(
    r"\bTU\b|\bT\.\s?U\b\.?|\btesto\s+unico\b|\b(?:D\.?\s?Lgs\.?|decreto\s+legislativo)\s*(?:n\.\s*)?10/(?:20)?26\b|(?<![\d/])10/2026\b",
    re.IGNORECASE | re.UNICODE,
)


def cites_tu(text):
    """True when the text names the TU: its articles are then those of the TU, never of the old norms."""
    return bool(_TU.search(text or ""))


# «art 8 1c lett c»: the paragraph written before its sign, as users do
_COMMA_FIRST = re.compile(r"(\bart(?:icolo)?\.?\s*\d+(?:\s*-?\s*" + SUFF + r")?)\s+(\d+)\s*c(?:omma|\.)?(?=\s)", re.IGNORECASE | re.UNICODE)


# «Art.8 C1/lett B»: a bar between the paragraph and the letter
_SLASH_LETTER = re.compile(r"(\d)\s*/\s*(?=lett)", re.IGNORECASE | re.UNICODE)


# «art. 58 CO1»
_CO = re.compile(r"(\bart(?:icolo)?\.?\s*\d+(?:\s*-?\s*" + SUFF + r")?)\s+co\.?\s*(?=\d)", re.IGNORECASE | re.UNICODE)


def plain_comma(text):
    """The text in the usual form: «art 8 1c lett c» -> «art 8 c.1 lett c», «C1/lett B» -> «C1 lett B», «art 58 CO1» -> «art 58 c.1»."""
    return _SLASH_LETTER.sub(r"\1 ", _CO.sub(r"\1 c.", _COMMA_FIRST.sub(r"\1 c.\2", text or "")))


def _norm_of(text):
    if cites_tu(text):
        return "TU"
    for pattern, code in _NORM_PATTERNS:
        if re.search(pattern, text):
            return code
    return ""


def _parse(text):
    """Extract (norm, article, comma, letter/number) from a hand-written reference."""
    t = text.lower().replace("&nbsp;", " ")
    t = re.sub(r"\barticle\b", "art.", t)
    t = re.sub(r"\bparagraph\b", "comma", t)
    t = re.sub(r"\bletter\b", "lett.", t)
    t = t.replace("presidential decree no. 633", "dpr 633")
    t = t.replace("quarter", "quater")
    t = re.sub(r"(\d)\s*-\s*[a-z]\s*\)\s*(" + SUFF + r")\b", r"\1-\2", t)
    t = re.sub(r"(\d)\s*-?\s*(" + SUFF + r")\b", r"\1-\2", t)
    t = re.sub(r"\blett(?:era)?\.?\s*([a-e])\.?\s+(" + SUFF + r")\b", r"lett. \1-\2", t)
    t = re.sub(r"\bart\.?\s*(\d+)c(\d+)\b", r"art. \1 c. \2", t)
    norm = _norm_of(t)
    art = re.search(r"art(?:icolo|t)?\.?\s*(\d+(?:-" + SUFF + r")?)", t) or re.search(r"\b(\d+(?:-" + SUFF + r"))\b", t)
    art = art.group(1) if art else ""
    comma = re.search(r"(?:\bco?\.?|comm[ae])\s*(\d+(?:\s*-\s*\d+)?(?:-" + SUFF + r")?)", t)
    comma = re.sub(r"\s", "", comma.group(1)) if comma else ""
    letter = re.search(r"lett(?:era)?\.?\s*([a-z](?:-" + SUFF + r")?)\b", t) or re.search(r"\bart\.?\s*\d+/?([a-e])\b(?!\w)", t)
    letter = letter.group(1) if letter else ""
    number = re.search(r"\bn\.?\s*(\d+(?:-" + SUFF + r")?)\b(?!\s*/)", t)
    if number and not letter and norm == "DPR633" and art in ("2", "9", "10", "15"):
        letter = "n." + number.group(1)
    if norm in _NORM_ONLY_ART:
        art, comma = _NORM_ONLY_ART[norm]
        letter = ""
    if not norm and art:
        norm = "DL331?" if art in ("38", "40", "41", "42", "58", "50-bis") else "DPR633?"
    return norm, art, comma, letter


def _numbers(text):
    """«1, 3-5» -> ['1', '3', '4', '5']; a range of non-integers keeps its two ends."""
    out = []
    for part in re.split(r"\s*,\s*", text.strip().strip(",-")):
        first, _sep, last = part.partition("-")
        first, last = first.strip(), last.strip()
        if first.isdigit() and last.isdigit():
            out.extend(str(n) for n in range(int(first), int(last) + 1))
        else:
            out.extend(x for x in (first, last) if x)
    return out


def _multiple_keys(low, art, comma, norm):
    """Keys of the known multiple references, or [] when the text is a single one."""
    if re.search(r"da 7 a 7-?septies|artt\.? da 7", low):
        return [("DPR633", a, "", "") for a in _ART_7]
    if re.search(r"8\s*-\s*8\s*bis\s*-\s*9|artt\.?\s*8.*8.?bis.*9", low):
        return [("DPR633", a, "", "") for a in ("8", "8-bis", "9")]
    if re.search(r"artt\.? 1 e 5", low):
        return [("DPR633", "1", "", ""), ("DPR633", "5", "", "")]
    if art in ("8", "74") and re.search(r"lett\.?\s*a\)?\s*[-e,]\s*b\)?|lettera a\) e b\)|lett\. a, b|lett\.?a/b", low):
        return [("DPR633", art, "1", "a"), ("DPR633", art, "1", "b")]
    if art == "10" and norm.startswith("DPR") and re.search(r"n\.?\s*\d+\s*-\s*\d+", low):
        nums = re.search(r"n\.?\s*([\d,\-\s]+)", low).group(1)
        return [("DPR633", "10", "1", "n.%s" % n) for n in _numbers(nums)]
    return []


def recognize(text, nature=""):
    """Return ``(keys, kind)``: concordance keys ``(old_norm, article, comma, letter)`` and the match kind.

    kind: norm | inferred | multiple | already_tu | non_vat | no_norm | empty.
    """
    if not text or not text.strip():
        return [], "empty"
    text = plain_comma(text)
    low = text.lower()
    norm, art, comma, letter = _parse(text)
    if norm == "TU":
        return [], "already_tu"
    if "enasarco" in low or low.startswith("arca evolution"):
        return [], "non_vat"
    keys = _multiple_keys(low, art, comma, norm)
    if keys:
        return keys, "multiple"
    if re.search(r"tab(?:ella|\.)?\s*a\W+(?:parte|p\.)\s*(?:ii-?bis|iii|ii)\b", low):
        return [], "no_norm"
    if art == "17" and comma == "6" and not letter and nature in _RC6_BY_NATURE:
        letter = _RC6_BY_NATURE[nature]
    if art == "17" and "d-bis" in low:
        letter = "d-bis,d-ter,d-quater"
    if art == "74" and re.search(r"7\s*[-e]\s*8|commi 7 e 8|c\.\s*7\s*e\s*8|74c\.7-8", low):
        comma = "7-8"
    if not art:
        return [], "no_norm"
    return [(norm.rstrip("?"), art, comma, letter)], "inferred" if norm.endswith("?") else "norm"


# A citation inside a free text («art. 8 c.1 lett. c», «art. 8 c. 1 lett. c) DPR 633/72», «artt. 1 e 5 L 190/14»), used to rewrite names and notes
_S = r"(?:\s|&nbsp;)*"
# article number with its suffix as people write it: «7-bis», «7 Ter», «7- f ) quinquies»
_NUM = r"\d+(?:\s*-?\s*" + SUFF + r"\b|\s*-\s*[a-z]\s*\)\s*" + SUFF + r"\b)?"
# suffix written apart from a letter or a number: «lett. a ter», «n. 27 quinquies»
_DETACHED = _S + r"-?" + _S + SUFF + r"\b"
_TAIL = r"(?:-[a-z]+|" + _DETACHED + r")?"
_LABEL = r"(?:D\.?\s?P\.?\s?R\.?|D\.?\s?Lgs\.?|D\.?\s?L\.?|Legge|L\.?)" + _S + r"(?:n\.\s*)?\d+" + _S + r"/" + _S + r"(?:19|20)?\d{2}\b"
# paragraph and letter written after the norm: «art. 8 DPR 633/72 co. 1 lett. c»
_POST = (
    r"(?P<post>(?:" + _S + r",?" + _S + r"(?:comm[ae]|co?\.)" + _S + r"\d+(?:" + _S + r"(?:-|\be\b)" + _S + r"\d+)?(?!\d))?"
    r"(?:" + _S + r",?" + _S + r"lett(?:era|\.)?" + _S + r"[a-z]" + _TAIL + r"(?![a-z])\)?)?)"
)
# what follows a citation when its detail is a list, or a number the citation did not take: «… lett. a» + « e b», «… c. 1» + « n. 18»
_MORE_DETAIL = re.compile(_S + r"(?:(?:,|\be\b|\bed\b|\bo\b)" + _S + r"(?:[a-z](?![a-z'’])|\d+(?![\d,.]*\s*%|\d))|,?" + _S + r"n\." + _S + r"\d)", re.IGNORECASE | re.UNICODE)
CITATION = re.compile(
    r"\b(?P<art>articolo|art)(?P<pl>t)?\.?" + _S + r"(?P<n>" + _NUM + r")"
    r"(?(pl)(?P<more>(?:" + _S + r"(?:,|\be\b|\bed\b|-)" + _S + _NUM + r")*))"
    r"(?:/(?P<c2>\d+-\d+))?"
    r"(?:" + _S + r",?" + _S + r"c(?:omma|\.)?" + _S + r"(?P<c>\d+(?:-\d+)?))?"
    r"(?:" + _S + r",?" + _S + r"(?:lett(?:era|\.)?" + _S + r"(?P<l>[a-z]{1,2}" + _TAIL + r")(?![a-z])|(?!N[1-7]\.\d)n\.?" + _S + r"(?P<nn>\d+" + _TAIL + r"))\)?)?"
    r"(?P<tail>" + _S + r",?" + _S + r"(?:(?:della|dell'|del)" + _S + r")?" + _LABEL + _POST + r")?",
    re.IGNORECASE | re.UNICODE,
)
NORM_LABEL = re.compile(r"\b" + _LABEL, re.IGNORECASE | re.UNICODE)
# signs of a paragraph, letter or number, looked for in the words around a citation
_LOOSE_COMMA = re.compile(r"\bcomm[aei]\b|\bparagraph\b|\bco?\.?\s*\d", re.IGNORECASE | re.UNICODE)
_LOOSE_LETTER = re.compile(
    r"\blett(?:era|ere|er|ers)?\b\.?\s*[a-z](?![a-z'’])"  # «lettera a», not «lettera d'intento»
    r"|(?<!\w)[a-z]\s*-?\s*" + SUFF + r"\b|(?<![\w(])[a-m]\s*\)"  # «a-ter», «c)»
    r"|\b(?:nn?\s*[.°º]?|n(?:r|um)\.?|numer[oi]|punt[oi])\s*\d+\b(?!\s*/)"  # «n. 18», «nr. 18», «punto 18», not «n. 633/72»
    r"|\b\d+(?:\s*-?\s*" + SUFF + r"\b|\s*\))",  # «8-ter», «18)»
    re.IGNORECASE | re.UNICODE,
)
# «(a)», not «(A)» of the purchase taxes: the case matters, and Python 2 has no inline flag for a part of a pattern
_LOOSE_PAREN = re.compile(r"\([a-m]\)")
# detail or norm glued to the citation in a form it does not take
_LOOSE_NEXT = re.compile(
    r"\s*/\s*(?:[a-z](?![a-z])|\d)"  # «art. 8/a»
    r"|\s*-\s*" + SUFF + r"\b"  # «lett. a)-bis»
    r"|(?:\s+[ivx]+)?\s+[a-h](?=\s*(?:$|[-()]))"  # «art. 8 C», «art. 74 I c»
    r"|\s*,?\s*(?:D\.?\s?P\.?\s?R\b|D\.?\s?Lgs\b|D\.\s?L\b|Legge\b)",  # «art. 10 D.P.R.633»
    re.IGNORECASE | re.UNICODE,
)
# nature code of the electronic invoice, not a number: «[N1] Escluse», «N3.2 Art. 41»; the rate in «(Iva 22)» is not one either
_NATURE_CODE = re.compile(r"(?<![\w.])N[1-7](?:\.\d{1,2})?(?![\w°º])")
_RATE = re.compile(r"\(\s*iva\s*\d+\s*%?\s*\)", re.IGNORECASE | re.UNICODE)
_EX_CITATION = re.compile(r"\bex\s+" + CITATION.pattern, re.IGNORECASE | re.UNICODE)


def _article_id(token):
    return re.sub(r"\s*-?\s*(?:[a-z]\s*\)\s*)?(" + SUFF + r")\b", r"-\1", token.lower())


def list_articles(match):
    """Article numbers of a plural citation: «artt. 1 e 5» -> ['1', '5']."""
    return [_article_id(x) for x in re.findall(_NUM, match.group("n") + (match.group("more") or ""), re.IGNORECASE | re.UNICODE)]


def splits_detail(match, comma=""):
    """True when rewriting the citation would lose or cut the paragraphs, letters or numbers written after the norm.

    ``comma``: paragraph of the concordance row; a pair («c. 7 e 8») is whole only on a row that covers it («7-8»).
    """
    if not match.group("post"):
        return False
    pair = re.search(r"\d\s*(?:-|\be\b)\s*\d", match.group("post"), re.IGNORECASE | re.UNICODE)
    return bool(match.group("pl") or _MORE_DETAIL.match(match.string, match.end()) or (pair and "-" not in (comma or "")))


def loose_detail(match):
    """True when a letter, number or paragraph of the citation is written around it: «lett. a-ter) art. 17», «art. 17 co. 6 lett. a-ter)».

    A citation is rewritten only when all its detail is inside it: the old letter left next to the new article would cite another case.
    """
    text, start, end = match.string, 0, len(match.string)
    for other in CITATION.finditer(text):
        if other.end() <= match.start():
            start = other.end()
        elif other.start() >= match.end():
            end = other.start()
            break
    if _LOOSE_NEXT.match(text, match.end()) or _MORE_DETAIL.match(text, match.end()):
        return True
    # why: «art. 10 N4» is number 4 as well as the nature N4
    if match.group("nn") and _NATURE_CODE.search(match.group(0)):
        return True
    # why: the notes of the fiscal positions are Html
    around = [_RATE.sub(" ", _NATURE_CODE.sub(" ", re.sub(r"<[^>]*>|&nbsp;", " ", part))) for part in (text[start : match.start()], text[match.end() : end])]
    post = match.group("post") or ""
    has_letter = match.group("l") or match.group("nn") or re.search(r"lett", post, re.IGNORECASE | re.UNICODE)
    has_comma = match.group("c") or match.group("c2") or re.search(r"\bco?", post, re.IGNORECASE | re.UNICODE)
    return any((not has_letter and (_LOOSE_LETTER.search(part) or _LOOSE_PAREN.search(part))) or (not has_comma and _LOOSE_COMMA.search(part)) for part in around)


def cites_norm(text):
    """True when a free text still cites an old norm: an article or a norm label.

    In a text already on the TU only a norm label outside «ex art. …» counts: the articles are those of the TU.
    """
    if not text:
        return False
    if cites_tu(text):
        return bool(NORM_LABEL.search(_EX_CITATION.sub("", _TU.sub("", text))))
    return bool(CITATION.search(text) or NORM_LABEL.search(text))


def has_loose_label(text):
    """True when a norm label stands outside every citation, so a rewrite would leave it behind."""
    return bool(NORM_LABEL.search(CITATION.sub("", text or "")))


def cited_articles(text):
    """Articles cited by a free text, in the form of the concordance («7-bis»)."""
    out = set()
    for match in CITATION.finditer(text or ""):
        if match.group("pl"):
            out.update(list_articles(match))
        else:
            keys = recognize(match.group(0))[0]
            if keys:
                out.add(keys[0][1])
    return out


def rewrite_citations(text, resolve):
    """Replace every citation of ``text`` with ``resolve(match)``; ``None`` keeps it and counts it as unresolved.

    Returns ``(new_text, unresolved)``. A text already on the TU is left alone.
    """
    if cites_tu(text):
        # why: read as an old article, «art. 5 TU IVA» would become «art. 4 TU TU IVA»
        return text, 0
    unresolved = []

    def repl(match):
        new = resolve(match)
        if new is None:
            unresolved.append(match)
            return match.group(0)
        return new

    return CITATION.sub(repl, text or ""), len(unresolved)

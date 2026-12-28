# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
import base64
import json
import re
from collections import Counter

from openerp import SUPERUSER_ID
from openerp.osv import fields, orm
from openerp.tools.translate import _

from ..models import common
from ..models.common import date_it, unique
from ..models.concordance import OUTCOMES
from ..models.recognizer import (
    CITATION,
    SUFF,
    cites_norm,
    cites_tu,
    has_loose_label,
    list_articles,
    loose_detail,
    plain_comma,
    recognize,
    rewrite_citations,
    splits_detail,
)

LINE_OUTCOMES = OUTCOMES + [
    ("GIA_TU", "Already on the TU"),
    ("SOLO_NATURA", "Proposed from the nature"),
    ("NON_ABBINATO", "Text not recognised"),
    ("VUOTO", "Empty reference"),
]
NAME_SIZE = 64
# outcomes whose TU text is preselected
CONVERTIBLE = ("RINUMERATO", "RINUMERATO_LETTERA_CAMBIA", "INVARIATO", "MULTIPLO")
# outcomes that never give a name to the TU
NO_TEXT = (
    "IN_SCADENZA_31_12_2026",
    "ABROGATO_SENZA_SUCCESSORE",
    "GIA_ABROGATO_O_ESAURITO",
    "NON_RIPRESO",
    "RIFERIMENTO_ERRATO",
    "NON_IVA",
    "NUOVO_NEL_TU",
)
TU_SOURCE = "D.Lgs. 10/2026"
# a citation glued to letters or digits («Art10es», «Art26a») or followed by a compact norm label («Art1L190») is not a clean one
_GLUED = re.compile(r"[a-z\d]|\s*(?:d\.?\s?lgs|dpr|dl|l)\.?\s*\d", re.IGNORECASE | re.UNICODE)
_LEFTOVER = re.compile(r"(?:\bTU|\d)\s+" + SUFF + r"\b", re.IGNORECASE | re.UNICODE)
# number of an old norm without its label: «art. 58 CO1 331/93»
_BARE_NORM = re.compile(r"\b(?:633|331)\s*/\s*(?:19)?\d{2}\b")
# nature written by hand in the reference: «N3.1 NI art 8», «N. 2.2 art. 26», «N6.9 acq art 17»
_NATURE_IN_TEXT = re.compile(r"^\s*N\.?\s*([1-7](?:\.\d)?)\b", re.IGNORECASE)


def _join_e(items):
    items = list(items)
    return ", ".join(items[:-1]) + " e " + items[-1] if len(items) > 1 else (items[0] if items else "")


def _cite(key):
    article, comma, letter = key
    return article + (comma and " c. %s" % comma) + (letter and " %s" % letter)


def _letter(letter):
    return "n. %s)" % letter[2:] if letter.startswith("n.") else "%s)" % letter


def _compose(rows):
    """Text of a multiple reference from the rows of its parts, within the 100 characters of the XML."""
    first = rows[0]

    def side(article_key, comma_key, letter_key, word, letter_word):
        articles = unique(row[article_key] for row in rows)
        if len(articles) > 1:
            return "%stt. %s" % (word, _join_e(articles))
        out = "%st. %s" % (word, articles[0])
        if first[comma_key] and len(set(row[comma_key] for row in rows)) == 1:
            out += " c. %s" % first[comma_key]
        if all(row[letter_key] for row in rows):
            out += letter_word + _join_e(_letter(row[letter_key]) for row in rows)
        return out

    new = side("tu_article", "tu_comma", "tu_letter", "Ar", " lett. ")
    old = side("old_article", "old_comma", "old_letter", "ar", " ")
    full = "%s %s (ex %s %s)" % (new, first["tu_source"], old, first["old_norm_label"])
    return full if len(full) <= 100 else "%s %s" % (new, first["tu_source"])


def _art_word(match, plural=False):
    return match.group("art")[:3] + ("t" if plural else "") + "."


def _format_name(match, row):
    out = "%s %s" % (_art_word(match, "-" in row["tu_article"]), row["tu_article"])
    if row["tu_comma"]:
        out += " c.%s" % row["tu_comma"]
    if row["tu_letter"]:
        out += " lett. %s" % row["tu_letter"]
    # why: only the TU is abbreviated; another target norm (L. 190/2014 -> D.Lgs. 117/2026) must name itself
    return "%s %s" % (out, "TU" if row["tu_source"] == TU_SOURCE else row["tu_source"])


def _format_list(match, rows):
    articles = unique(row["tu_article"] for row in rows)
    return "%s %s TU" % (_art_word(match, len(articles) > 1), _join_e(articles))


class Proposer(object):
    """Reads the texts of taxes and tax codes against the concordance; no writes."""

    def __init__(self, concordance, natures, msg):
        self.conc = dict(((row["old_norm"], row["old_article"] or "", row["old_comma"] or "", row["old_letter"] or ""), row) for row in concordance)
        self.natures = dict((row["nature"], row) for row in natures)
        self.msg = msg

    def lookup(self, key):
        """Concordance row of a key (then paragraph, then article level) and the level it was found at."""
        norm, art, comma, letter = key
        for level, candidate in enumerate(((norm, art, comma, letter), (norm, art, comma, ""), (norm, art, "", ""))):
            if candidate in self.conc:
                return self.conc[candidate], level
        return None, 0

    def row_warnings(self, row, nature):
        msg, warnings = self.msg, []
        if row["outcome"] in msg:
            warnings.append(msg[row["outcome"]])
        if row["outcome"] in ("ABROGATO_SENZA_SUCCESSORE", "NON_RIPRESO", "RIFERIMENTO_ERRATO") and row["note"]:
            warnings.append(row["note"])
        if row["check_kind"] in msg:
            warnings.append(msg[row["check_kind"]])
        if nature and row["expected_natures"] and nature not in row["expected_natures"].split(","):
            warnings.append(msg["incoherent"] % row["expected_natures"])
        return warnings

    def analyse(self, text, nature):
        """Outcome, proposed text, warnings and preselection of a law reference."""
        msg = self.msg
        keys, kind = recognize(text, nature)
        res = {"keys": keys, "kind": kind, "row": None, "outcome": False, "text": "", "warnings": [], "preselect": False, "selectable": True}
        found = [self.lookup(key) for key in keys]
        if kind == "non_vat":
            pass
        elif kind == "empty":
            res.update(outcome="VUOTO", warnings=[msg["empty"]])
        elif kind == "already_tu":
            res.update(outcome="GIA_TU", warnings=[msg["already_tu"]], selectable=False)
        elif kind == "multiple":
            rows = [row for row, level in found if row and not level]
            res["outcome"] = "MULTIPLO"
            if len(rows) == len(found) and all(row["tu_article"] for row in rows):
                res["text"] = _compose(rows)
                res["preselect"] = all(row["outcome"] in CONVERTIBLE and row["check_kind"] == "TESTO" for row in rows)
                res["warnings"] = unique(warning for row in rows for warning in self.row_warnings(row, nature))
            else:
                res["warnings"] = [msg["multiple"]]
        elif found and found[0][0]:
            row, level = found[0]
            res.update(row=row, outcome=row["outcome"], text=row["reference_text"] or "")
            res["warnings"] = self.row_warnings(row, nature) + ([msg["level_%s" % level]] if level else [])
            res["preselect"] = bool(row["outcome"] in CONVERTIBLE and res["text"] and row["check_kind"] == "TESTO" and not level)
            if row["outcome"] == "IN_SCADENZA_31_12_2026":
                res.update(text="", selectable=False, preselect=False)
        else:
            default = self.natures.get(nature)
            if default and default["expiring"]:
                res.update(outcome="IN_SCADENZA_31_12_2026", warnings=[msg["IN_SCADENZA_31_12_2026"]], selectable=False)
            elif default and default["reference_text"]:
                res.update(outcome="SOLO_NATURA", text=default["reference_text"], warnings=[msg["natura"]])
            else:
                res.update(outcome="NON_ABBINATO", warnings=[msg["nonmatch"]])
        written = _NATURE_IN_TEXT.match(text or "")
        if written and nature and not nature[1:].startswith(written.group(1)):
            res["warnings"].append(msg["nature_mismatch"] % {"text": "N" + written.group(1), "nature": nature})
            res["preselect"] = False
        return res

    def rewrite_name(self, text, nature):
        """``(new name, rows used)``; the name is empty when it cites no norm or cannot be rewritten whole."""
        rows, text = [], plain_comma(text)

        def usable_row(citation):
            keys, kind = recognize(citation, nature)
            row, level = self.lookup(keys[0]) if kind in ("norm", "inferred") else (None, 0)
            if not row or level or not row["tu_article"] or "," in row["tu_article"] or row["outcome"] in NO_TEXT:
                return None
            return row

        def resolve(match):
            if _GLUED.match(match.string, match.end()) or loose_detail(match) or (match.group("pl") and splits_detail(match)):
                return None
            if match.group("pl"):
                # why: a range («7-7septies») or a mix of norms cannot be mapped article by article
                if re.search(r"-\s*\d", match.group("more") or ""):
                    return None
                found = [usable_row("art. %s %s" % (art, match.group("tail") or "")) for art in list_articles(match)]
                if not all(found) or set(row["tu_source"] for row in found) != set([TU_SOURCE]):
                    return None
                rows.extend(found)
                return _format_list(match, found)
            row = usable_row(match.group(0))
            if not row or splits_detail(match, row["old_comma"]):
                return None
            rows.append(row)
            return _format_name(match, row)

        new, unresolved = rewrite_citations(text, resolve)
        # why: a half-rewritten name would keep an old norm, or a suffix of the old article, next to the TU one
        if not rows or unresolved or has_loose_label(text) or _LEFTOVER.search(new) or _BARE_NORM.search(new) or len(new) > NAME_SIZE:
            return "", []
        return new, rows

    def name_vs_reference(self, name, nature, ref_keys):
        """``(cited, reference)`` texts when the name cites what the reference does not, else ``None``."""
        refs, cited = set(key[1:] for key in ref_keys), set()
        for match in CITATION.finditer(plain_comma(name)):
            if match.group("pl"):
                cited.update((art, "", "") for art in list_articles(match))
            else:
                cited.update(key[1:] for key in recognize(match.group(0), nature)[0])
        # why: a part the name does not state (no paragraph, no letter) cannot contradict the reference
        clash = [
            c for c in cited if not any(c[0] == ref[0] and (not c[1] or c[1] == ref[1]) and (not c[2] or c[2] == ref[2]) for ref in refs)
        ]
        if refs and clash:
            return _join_e(sorted(_cite(c) for c in clash)), _join_e(sorted(_cite(ref) for ref in refs))
        return None


class TuConvertWizard(orm.TransientModel):
    _name = "l10n_it_tu.convert.wizard"
    _description = "Convert taxes to the TU IVA"

    _columns = {
        "company_id": fields.many2one("res.company", "Company", required=True, readonly=True),
        "switch_date": fields.related("company_id", "l10n_it_tu_switch_date", type="date", string="TU IVA switch date", readonly=True),
        "tax_line_ids": fields.one2many("l10n_it_tu.convert.line", "wizard_id", "Taxes", domain=[("tax_id", "!=", False)]),
        "code_line_ids": fields.one2many("l10n_it_tu.convert.line", "wizard_id", "Tax codes", domain=[("tax_code_id", "!=", False)]),
        "export_file": fields.binary("Warnings file", readonly=True),
        "export_filename": fields.char("File name", size=64, readonly=True),
    }

    def action_open(self, cr, uid, context=None):
        company = self.pool.get("res.users").browse(cr, uid, uid, context=context).company_id
        wizard_id = self.create(cr, uid, {"company_id": company.id}, context)
        line_obj = self.pool.get("l10n_it_tu.convert.line")
        for sequence, vals in enumerate(self._prepare_lines(cr, uid, company, context)):
            line_obj.create(cr, uid, dict(vals, wizard_id=wizard_id, sequence=sequence), context)
        return self._action(cr, uid, wizard_id, context)

    def _action(self, cr, uid, wizard_id, context=None):
        return {
            "type": "ir.actions.act_window",
            "name": _("Convert taxes to TU IVA"),
            "res_model": self._name,
            "res_id": wizard_id,
            "view_type": "form",
            "view_mode": "form",
            "target": "new",
        }

    # ------------------------------------------------------------------ preview
    def _proposer(self, cr, uid, context=None):
        conc_obj, nature_obj = self.pool.get("l10n_it_tu.concordance"), self.pool.get("l10n_it_tu.nature.default")
        msg = {
            "RINUMERATO_LETTERA_CAMBIA": _("letter changed: to check"),
            "IN_SCADENZA_31_12_2026": _("expiring: to decide after the 2027 budget law"),
            "GIA_ABROGATO_O_ESAURITO": _("to archive after the 2026 closing"),
            "ABROGATO_SENZA_SUCCESSORE": _("repealed without successor"),
            "NON_RIPRESO": _("not taken over by the TU"),
            "RIFERIMENTO_ERRATO": _("reference already wrong today"),
            "INVARIATO": _("unchanged: no TU row to add"),
            "DOMANDA": _("the text does not decide: question for the accountant"),
            "TESTO_PARZIALE": _("text read in part: to check"),
            "natura": _("to be confirmed: text proposed from the nature"),
            "from_name": _("to be confirmed: reference taken from the norm cited in the name"),
            "nonmatch": _("text not recognised"),
            "empty": _("text not recognised: empty reference"),
            "already_tu": _("already on the TU: no conversion"),
            "archived": _("archived tax: converted like the others"),
            "multiple": _("multiple reference: the verified text of a part is missing"),
            "level_1": _("matched at paragraph level: to check"),
            "level_2": _("matched at article level: to check"),
            "incoherent": _("inconsistent nature (expected %s)"),
            "nature_mismatch": _("the reference says %(text)s, the nature of the tax is %(nature)s: decide which one is right"),
            "update": _("update the TU row: the concordance text changed"),
            "name_manual": _("the name cites a norm and cannot be rewritten automatically: name to write by hand"),
            "name_mismatch": _("the name cites art. %(name)s, the reference art. %(reference)s: check the name"),
            "name_only": _("purchase tax without a reference: only the name changes"),
            "duplicate": _("another record would get the same name: change one of the two"),
            "manual": _("the concordance text changed but confirmed documents use it: add a row with the date from which the new text applies"),
        }
        concordance = conc_obj.read(cr, uid, conc_obj.search(cr, uid, [], context=context), [], context)
        return Proposer(concordance, nature_obj.read(cr, uid, nature_obj.search(cr, uid, []), [], context), msg)

    def _prepare_lines(self, cr, uid, company, context=None):
        """Values of the preview lines: taxes first, then tax codes."""
        proposer, lang = self._proposer(cr, uid, context), (context or {}).get("lang") or "en_US"
        ctx = dict(context or {}, active_test=False)
        res = []
        for model, prepare in (("account.tax", self._tax_line), ("account.tax.code", self._code_line)):
            obj = self.pool.get(model)
            ids = obj.search(cr, uid, [("company_id", "=", company.id)], context=ctx)
            names = dict((code, dict((row["id"], row["name"]) for row in obj._tu_raw(cr, ids, ["name"], code))) for code in obj._tu_langs(cr))
            names.setdefault(lang, names["en_US"])
            lines = []
            for record in obj.browse(cr, uid, ids, context=ctx):
                vals = prepare(cr, uid, record, dict((code, names[code][record.id]) for code in names), lang, proposer)
                if vals:
                    lines.append(vals)
            # why: the periodic VAT statement stops on two tax codes with the same name
            after = dict(names[lang])
            key = "tax_id" if model == "account.tax" else "tax_code_id"
            after.update((vals[key], vals["proposed_name"]) for vals in lines if vals.get("proposed_name"))
            before, count = Counter(names[lang].values()), Counter(after.values())
            for vals in lines:
                if vals.get("proposed_name") and count[vals["proposed_name"]] > max(1, before[names[lang][vals[key]]]):
                    vals["to_convert"] = False
                    vals["warning"] = "; ".join(filter(None, [vals["warning"], proposer.msg["duplicate"]]))
            res += lines
        return res

    def _names_by_lang(self, names, lang, nature, proposer, ref_keys=()):
        """``({lang: new name}, rows)``: a name in another language counts only when it agrees with the reference of the tax.

        Without a reference it has to agree with the name the user reads: translations left on another article exist.
        """
        out, used = {}, []
        ref_keys = ref_keys or recognize(names[lang], nature)[0]
        for code in [lang] + sorted(set(names) - set([lang])):
            new, rows = proposer.rewrite_name(names[code], nature)
            if new and (code == lang or not proposer.name_vs_reference(names[code], nature, ref_keys)):
                out[code] = new
                if code == lang:
                    used = rows
        return out, used

    def _tax_line(self, cr, uid, tax, names, lang, proposer):
        msg = proposer.msg
        nature, reference, name = tax.non_taxable_nature or "", tax.law_reference or "", names[lang]
        vals = {"tax_id": tax.id, "current_name": name, "current_reference": reference, "nature": nature, "to_convert": False, "selectable": True}
        if tax.l10n_it_tu_converted:
            row = [ref for ref in tax.l10n_it_tu_reference_ids if ref.follows_switch][:1]
            text = tax.l10n_it_tu_concordance_id and tax.l10n_it_tu_concordance_id.reference_text
            if not (row and text and row[0].origin == "conversion" and row[0].reference == row[0].concordance_text and text != row[0].reference):
                return None
            manual = bool(self.pool.get("l10n_it_tu.tax.reference")._tu_used_count(cr, [row[0].id]))
            return dict(
                vals,
                concordance_id=tax.l10n_it_tu_concordance_id.id,
                outcome=tax.l10n_it_tu_concordance_id.outcome,
                proposed_reference=text,
                to_convert=not manual,
                selectable=not manual,
                warning=msg["manual" if manual else "update"],
            )
        analysis = proposer.analyse(reference, nature)
        if analysis["kind"] == "non_vat":
            return None
        proposals, rows = self._names_by_lang(names, lang, nature, proposer, analysis["keys"])
        cited = any(cites_norm(text) for text in names.values())
        if not (reference or cited or (nature.startswith("N") and tax.type_tax_use != "purchase")):
            return None
        warnings, preselect = list(analysis["warnings"]), analysis["preselect"]
        if analysis["kind"] == "empty" and tax.type_tax_use == "purchase":
            # why: a purchase tax has no reference in the XML, what the registers print is its name
            analysis.update(text="", row=rows[0] if rows else None, outcome=rows[0]["outcome"] if rows else False)
            warnings = [msg["name_only"]] + unique(warning for row in rows for warning in proposer.row_warnings(row, nature))
            preselect = bool(proposals.get(lang)) and all(row["outcome"] in CONVERTIBLE and row["check_kind"] == "TESTO" for row in rows)
        elif analysis["outcome"] == "SOLO_NATURA" and len(rows) == 1 and rows[0]["reference_text"]:
            # why: the norm written in the name says more than the nature, and the two proposals must cite the same article
            analysis.update(row=rows[0], outcome=rows[0]["outcome"], text=rows[0]["reference_text"])
            warnings = [msg["from_name"] if text == msg["natura"] else text for text in warnings] + proposer.row_warnings(rows[0], nature)
        if not tax.active:
            warnings.insert(0, msg["archived"])
        if cites_norm(name):
            mismatch = proposer.name_vs_reference(name, nature, analysis["keys"])
            if mismatch:
                warnings.append(msg["name_mismatch"] % {"name": mismatch[0], "reference": mismatch[1]})
                preselect = False
            if not proposals.get(lang):
                warnings.append(msg["name_manual"])
                preselect = False
        if cites_tu(name) and analysis["row"] and analysis["row"]["tu_article"]:
            articles = [article for match in CITATION.finditer(name) for article in list_articles(match)]
            if articles and analysis["row"]["tu_article"] not in articles:
                warnings.append(msg["name_mismatch"] % {"name": _join_e(articles), "reference": analysis["row"]["tu_article"]})
                preselect = False
        return dict(
            vals,
            concordance_id=analysis["row"]["id"] if analysis["row"] else False,
            outcome=analysis["outcome"],
            proposed_reference=analysis["text"],
            proposed_name=proposals.get(lang, ""),
            names_json=json.dumps(proposals),
            to_convert=preselect,
            selectable=analysis["selectable"],
            warning="; ".join(warnings),
        )

    def _code_line(self, cr, uid, code, names, lang, proposer):
        if code.l10n_it_tu_converted or not any(cites_norm(text) for text in names.values()):
            return None
        proposals, rows = self._names_by_lang(names, lang, "", proposer)
        row = rows[0] if rows else None
        warnings = unique(warning for item in rows for warning in proposer.row_warnings(item, ""))
        if not proposals.get(lang):
            warnings.append(proposer.msg["name_manual"])
        return {
            "tax_code_id": code.id,
            "code": code.code,
            "current_name": names[lang],
            "proposed_name": proposals.get(lang, ""),
            "names_json": json.dumps(proposals),
            "concordance_id": row["id"] if row else False,
            "outcome": row["outcome"] if row else "NON_ABBINATO",
            "to_convert": bool(proposals.get(lang)) and all(item["outcome"] in CONVERTIBLE and item["check_kind"] == "TESTO" for item in rows),
            "selectable": True,
            "warning": "; ".join(warnings),
        }

    # ------------------------------------------------------------------ conversion
    def action_convert(self, cr, uid, ids, context=None):
        wizard = self.browse(cr, uid, ids[0], context=context)
        # why: a line that cannot be selected is skipped also when a client ticks it
        tax_lines = [line for line in wizard.tax_line_ids if line.to_convert and line.selectable]
        code_lines = [line for line in wizard.code_line_ids if line.to_convert and line.selectable]
        if not tax_lines and not code_lines:
            raise orm.except_orm(_("Error"), _("Tick at least one line"))
        for line in tax_lines:
            if not line.proposed_reference and (line.current_reference or line.tax_id.type_tax_use != "purchase"):
                raise orm.except_orm(_("Error"), _('The tax "%s" has no TU reference: write it or untick the line') % line.current_name)
        for line in tax_lines + code_lines:
            if not line.proposed_name and cites_norm(line.current_name) and not (line.tax_id and line.tax_id.l10n_it_tu_converted):
                raise orm.except_orm(_("Error"), _('The name "%s" cites a norm: write the name from the switch or untick the line') % line.current_name)
        # why: the rights are the ones of the user on taxes and tax codes: only the accounting manager can write them
        self._convert(cr, uid, "account.tax", [line for line in tax_lines if not line.tax_id.l10n_it_tu_converted], context)
        self._convert(cr, uid, "account.tax.code", code_lines, context)
        self._update(cr, uid, [line for line in tax_lines if line.tax_id.l10n_it_tu_converted], context)
        return self._converted_action(cr, uid, tax_lines, code_lines, context)

    def _converted_action(self, cr, uid, tax_lines, code_lines, context=None):
        """List of the converted taxes, or of the tax codes when only those were ticked: the window would close without a word."""
        model, name, record_ids = "account.tax", _("Converted taxes"), [line.tax_id.id for line in tax_lines]
        if not tax_lines:
            model, name, record_ids = "account.tax.code", _("Converted tax codes"), [line.tax_code_id.id for line in code_lines]
        return {
            "type": "ir.actions.act_window",
            "name": name,
            "res_model": model,
            "view_type": "form",
            "view_mode": "tree,form",
            "domain": [("id", "in", record_ids)],
            "context": {"active_test": False},
        }

    def _names_after(self, line, names, lang):
        """Name from the switch in every language: what the user wrote for the own one, the proposals for the others."""
        proposals = json.loads(line.names_json or "{}")
        after = {}
        for code, current in names.items():
            if code == lang:
                after[code] = line.proposed_name or current
            else:
                after[code] = proposals.get(code) or (line.proposed_name if cites_norm(current) and line.proposed_name else current)
        return after

    def _convert(self, cr, uid, model, lines, context=None):
        if not lines:
            return
        obj, lang = self.pool.get(model), (context or {}).get("lang") or "en_US"
        field = "tax_id" if model == "account.tax" else "tax_code_id"
        record_ids = [line[field].id for line in lines]
        langs = unique(obj._tu_langs(cr) + [lang])
        names = dict((code, dict((row["id"], row["name"]) for row in obj._tu_raw(cr, record_ids, ["name"], code))) for code in langs)
        after = dict((line[field].id, self._names_after(line, dict((code, names[code][line[field].id]) for code in langs), lang)) for line in lines)
        self._check_names(cr, uid, obj, names, after, lines[0].wizard_id.company_id.id, context)
        user_name = self.pool.get("res.users").browse(cr, uid, uid, context=context).name
        for line in lines:
            record = line[field]
            log = _("Converted on %(date)s by %(user)s: «%(before)s» → «%(after)s»") % {
                "date": date_it(common.today()),
                "user": user_name,
                "before": line.current_name,
                "after": after[record.id][lang],
            }
            if line.tax_id:
                log += _("; reference «%(before)s» → «%(after)s»") % {"before": line.current_reference or "", "after": line.proposed_reference or ""}
            for code in langs:
                obj.write(
                    cr, uid, [record.id], {"l10n_it_tu_name_before": names[code][record.id], "l10n_it_tu_name_after": after[record.id][code]}, {"lang": code}
                )
            vals = {"l10n_it_tu_log": log}
            if line.tax_id:
                vals["l10n_it_tu_concordance_id"] = line.concordance_id.id
                self._create_references(cr, uid, line, context)
            obj.write(cr, uid, [record.id], dict(vals, l10n_it_tu_converted=True), context)

    def _check_names(self, cr, uid, obj, names, after, company_id, context=None):
        """No two records of the company with the same name from the switch, unless they already share it today."""
        all_ids = obj.search(cr, uid, [("company_id", "=", company_id)], context={"active_test": False})
        for lang in names:
            owners, today = {}, {}
            for row in obj._tu_raw(cr, all_ids, ["name", "l10n_it_tu_name_after"], lang):
                today[row["id"]] = row["name"]
                owners.setdefault(after[row["id"]][lang] if row["id"] in after else row["l10n_it_tu_name_after"] or row["name"], []).append(row["id"])
            for name, ids in owners.items():
                if len(ids) > 1 and set(ids) & set(after) and len(set(today[record_id] for record_id in ids)) > 1:
                    raise orm.except_orm(
                        _("Error"), _('The name "%(name)s" would be shared by: %(records)s. Change one of the proposed names') % {"name": name, "records": ", ".join(sorted(today[record_id] for record_id in ids))}
                    )

    def _create_references(self, cr, uid, line, context=None):
        reference_obj, tax = self.pool.get("l10n_it_tu.tax.reference"), line.tax_id
        rows = tax.l10n_it_tu_reference_ids
        if not [row for row in rows if not row.date_from and not row.follows_switch]:
            # why: also when it is empty, a 2026 document has to find what the tax said then
            reference_obj.create(cr, uid, {"tax_id": tax.id, "reference": line.current_reference, "origin": "original"}, context)
        if line.proposed_reference and not [row for row in rows if row.follows_switch]:
            reference_obj.create(cr, uid, self._switch_row(line), context)

    def _switch_row(self, line):
        return {
            "tax_id": line.tax_id.id,
            "follows_switch": True,
            "reference": line.proposed_reference,
            "origin": "conversion",
            "concordance_id": line.concordance_id.id,
            "concordance_text": line.proposed_reference,
        }

    def _update(self, cr, uid, lines, context=None):
        reference_obj = self.pool.get("l10n_it_tu.tax.reference")
        for line in lines:
            for row in line.tax_id.l10n_it_tu_reference_ids:
                if row.follows_switch:
                    reference_obj.write(cr, uid, [row.id], {"reference": line.proposed_reference, "concordance_text": line.proposed_reference}, context)

    # ------------------------------------------------------------------ export
    def action_export_warnings(self, cr, uid, ids, context=None):
        """CSV of the lines left out of the conversion, for the accountant."""
        wizard = self.browse(cr, uid, ids[0], context=context)
        outcomes = dict(self.pool.get("l10n_it_tu.convert.line").fields_get(cr, uid, ["outcome"], context)["outcome"]["selection"])
        rows = [[_("Kind"), _("Name today"), _("Today's reference"), _("Nature"), _("Outcome"), _("Proposed reference"), _("Reason")]]
        for line in list(wizard.tax_line_ids) + list(wizard.code_line_ids):
            if not (line.to_convert and line.selectable) and line.outcome != "GIA_TU":
                reason = line.warning or _("Not selected")
                rows.append([_("Tax codes") if line.tax_code_id else _("Taxes"), line.current_name, line.current_reference, line.nature, outcomes.get(line.outcome), line.proposed_reference, reason])

        def cell(value):
            value = (value or u"").replace('"', '""')
            # why: a spreadsheet runs a cell that starts with one of these
            return u'"%s"' % (u"'" + value if value[:1] in (u"=", u"+", u"-", u"@", u"\t", u"\r") else value)

        content = u"\ufeff" + u"".join(u";".join(cell(value) for value in row) + u"\r\n" for row in rows)
        self.write(cr, uid, ids[:1], {"export_file": base64.b64encode(content.encode("utf-8")), "export_filename": "segnalazioni_tu_iva.csv"}, context)
        return self._action(cr, uid, ids[0], context)


class TuConvertLine(orm.TransientModel):
    _name = "l10n_it_tu.convert.line"
    _description = "Preview line of the TU IVA conversion"
    _order = "sequence, id"

    _columns = {
        "wizard_id": fields.many2one("l10n_it_tu.convert.wizard", "Conversion", required=True, ondelete="cascade"),
        "sequence": fields.integer("Sequence"),
        "tax_id": fields.many2one("account.tax", "Tax record", ondelete="cascade"),
        "tax_code_id": fields.many2one("account.tax.code", "Tax code record", ondelete="cascade"),
        "code": fields.char("Code", size=64, readonly=True),
        "concordance_id": fields.many2one("l10n_it_tu.concordance", "Concordance row", readonly=True, ondelete="cascade"),
        "current_name": fields.char("Name today", size=64, readonly=True),
        "current_reference": fields.char("Reference today", size=100, readonly=True),
        "nature": fields.char("Nature", size=8, readonly=True),
        "outcome": fields.selection(LINE_OUTCOMES, "Outcome", readonly=True),
        "proposed_name": fields.char("Name from the switch", size=NAME_SIZE),
        "proposed_reference": fields.char("Reference from the switch", size=100),
        "names_json": fields.text("Proposals in the other languages", readonly=True),
        "to_convert": fields.boolean("Convert"),
        "selectable": fields.boolean("Convertible", readonly=True),
        "warning": fields.text("To check", readonly=True),
    }

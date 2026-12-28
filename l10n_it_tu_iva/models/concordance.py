# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp.osv import fields, orm

OUTCOMES = [
    ("RINUMERATO", "Renumbered"),
    ("RINUMERATO_LETTERA_CAMBIA", "Renumbered, paragraph or letter changed"),
    ("INVARIATO", "Unchanged"),
    ("ABROGATO_SENZA_SUCCESSORE", "Repealed without successor"),
    ("GIA_ABROGATO_O_ESAURITO", "Already repealed or expired"),
    ("IN_SCADENZA_31_12_2026", "Expiring on 31/12/2026"),
    ("NON_RIPRESO", "Not taken over by the TU"),
    ("NUOVO_NEL_TU", "New in the TU"),
    ("RIFERIMENTO_ERRATO", "Wrong reference"),
    ("NON_IVA", "Not VAT"),
    ("MULTIPLO", "Multiple reference"),
]


class TuConcordance(orm.Model):
    _name = "l10n_it_tu.concordance"
    _description = "TU IVA concordance row"
    _order = "old_norm, old_article, old_comma, old_letter"

    _columns = {
        "old_norm": fields.char("Old norm code", size=32, required=True, select=True),
        "old_norm_label": fields.char("Old norm", size=64),
        "old_article": fields.char("Old article", size=32),
        "old_comma": fields.char("Old paragraph", size=32),
        "old_letter": fields.char("Old letter or number", size=64),
        "expected_natures": fields.char("Expected natures", size=128, help="Natures coherent with the norm, comma separated."),
        "outcome": fields.selection(OUTCOMES, "Outcome", required=True),
        "tu_source": fields.char("TU source", size=64),
        "tu_article": fields.char("TU article", size=32),
        "tu_comma": fields.char("TU paragraph", size=32),
        "tu_letter": fields.char("TU letter", size=64),
        "reference_text": fields.char("TU reference text", size=100, help="Text of the TU reference row, at most 100 characters."),
        "check_kind": fields.selection(
            [
                ("TESTO", "Text of the law"),
                ("TESTO_PARZIALE", "Text read in part"),
                ("DOMANDA", "Question for the accountant"),
            ],
            "Verification",
            required=True,
        ),
        "note": fields.text("Note"),
        "active": fields.boolean("Active"),
    }
    _defaults = {"active": True}

    def init(self, cr):
        # why: the key has nullable columns, a plain UNIQUE would let duplicates through
        cr.execute("SELECT 1 FROM pg_indexes WHERE indexname = 'l10n_it_tu_concordance_key_uniq'")
        if not cr.fetchone():
            cr.execute(
                """CREATE UNIQUE INDEX l10n_it_tu_concordance_key_uniq ON l10n_it_tu_concordance
                   (old_norm, COALESCE(old_article, ''), COALESCE(old_comma, ''), COALESCE(old_letter, ''))"""
            )

    def name_get(self, cr, uid, ids, context=None):
        if isinstance(ids, (int, long)):
            ids = [ids]
        res = []
        for row in self.read(cr, uid, ids, ["old_norm", "old_norm_label", "old_article", "old_comma", "old_letter"], context=context):
            parts = (row["old_norm_label"] or row["old_norm"], row["old_article"], row["old_comma"], row["old_letter"])
            res.append((row["id"], u" · ".join(p for p in parts if p and p != "-")))
        return res


class TuNatureDefault(orm.Model):
    _name = "l10n_it_tu.nature.default"
    _description = "TU IVA default reference per nature"
    _order = "nature"
    _rec_name = "nature"

    _columns = {
        "nature": fields.char("Nature", size=8, required=True),
        "tu_article": fields.char("TU article", size=32),
        "tu_comma": fields.char("TU paragraph", size=32),
        "tu_letter": fields.char("TU letter", size=64),
        "reference_text": fields.char("TU reference text", size=100, help="Text proposed for references without a norm, at most 100 characters."),
        "expiring": fields.boolean("Expiring", help="The destination norm expires on 31/12/2026."),
    }
    _sql_constraints = [("nature_uniq", "unique(nature)", "Nature must be unique.")]

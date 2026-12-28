# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp import SUPERUSER_ID
from openerp.osv import fields, orm
from openerp.tools.translate import _

from .common import SYNC_KEY, date_it

LOCKED_FIELDS = ("tax_id", "follows_switch", "date_from", "reference")


class TuTaxReference(orm.Model):
    _name = "l10n_it_tu.tax.reference"
    _description = "TU IVA dated law reference of a tax"
    _order = "tax_id, follows_switch, date_from, id"
    _rec_name = "reference"

    _columns = {
        "tax_id": fields.many2one("account.tax", "Tax", required=True, ondelete="cascade", select=True),
        # why: stored, on 6.1 a rule that goes through the tax would hide the archived ones
        "company_id": fields.related("tax_id", "company_id", type="many2one", relation="res.company", string="Company", store=True, readonly=True),
        "follows_switch": fields.boolean("Follows the switch date"),
        "date_from": fields.date("Valid from", help="Empty means valid since always. With «Follows the switch date» it is the switch date of the company."),
        "reference": fields.char("Law reference", size=100),
        "origin": fields.selection([("original", "Original"), ("conversion", "Conversion"), ("manual", "Manual")], "Origin", required=True, readonly=True),
        "concordance_id": fields.many2one("l10n_it_tu.concordance", "Concordance row", readonly=True, ondelete="restrict"),
        "concordance_text": fields.char("Text of the concordance when converted", size=100, readonly=True),
    }
    _defaults = {"origin": "manual"}

    def _check_rows(self, cr, uid, ids, context=None):
        cr.execute(
            """SELECT 1 FROM l10n_it_tu_tax_reference a
                 JOIN l10n_it_tu_tax_reference b ON b.tax_id = a.tax_id AND b.id != a.id
                WHERE a.id IN %s AND ((a.follows_switch AND b.follows_switch) OR a.date_from = b.date_from
                   OR (a.date_from IS NULL AND b.date_from IS NULL
                       AND NOT COALESCE(a.follows_switch, false) AND NOT COALESCE(b.follows_switch, false)))
                LIMIT 1""",
            (tuple(ids),),
        )
        return not cr.fetchone()

    def _check_filled(self, cr, uid, ids, context=None):
        return all(row.origin == "original" or row.reference for row in self.browse(cr, uid, ids, context=context))

    _constraints = [
        (_check_rows, "The tax already has a law reference valid from the same date.", ["date_from"]),
        (_check_filled, "Write the law reference.", ["reference"]),
    ]

    # why: a char longer than its column is cut without a word
    def _check_text(self, cr, uid, vals, context=None):
        if len(vals.get("reference") or "") > 100:
            raise orm.except_orm(_("Error"), _("The law reference cannot exceed 100 characters (now %s)") % len(vals["reference"]))

    def _switch_date(self, cr, tax_id):
        cr.execute("SELECT c.l10n_it_tu_switch_date FROM account_tax t JOIN res_company c ON c.id = t.company_id WHERE t.id = %s", (tax_id,))
        row = cr.fetchone()
        return row and row[0] or False

    def _tu_used_count(self, cr, ids):
        """Confirmed documents that cite the rows: by their fixed texts, or by date when confirmed before the module."""
        cr.execute(
            """SELECT count(DISTINCT i.id) FROM l10n_it_tu_invoice_text t JOIN account_invoice i ON i.id = t.invoice_id
                WHERE t.reference_id IN %s AND i.state IN ('open', 'paid')""",
            (tuple(ids),),
        )
        fixed = cr.fetchone()[0]
        # why: the same taxes the XML looks up, the ones of the lines and the ones the tax lines name by code
        cr.execute(
            """SELECT count(DISTINCT d.invoice_id) FROM (
                    SELECT t.id AS tax_id, i.id AS invoice_id, i.date_invoice AS day
                      FROM account_tax t
                      JOIN account_invoice_line_tax lt ON lt.tax_id IN (t.id, t.parent_id)
                      JOIN account_invoice_line l ON l.id = lt.invoice_line_id
                      JOIN account_invoice i ON i.id = l.invoice_id
                     WHERE t.id IN (SELECT tax_id FROM l10n_it_tu_tax_reference WHERE id IN %(ids)s) AND t.l10n_it_tu_converted
                       AND i.state IN ('open', 'paid') AND i.l10n_it_tu_text_date IS NULL
                    UNION
                    SELECT t.id, i.id, i.date_invoice
                      FROM account_tax t
                      JOIN account_invoice_tax x ON x.name LIKE '%% - %%' AND split_part(x.name, ' - ', 1) = t.description
                      JOIN account_invoice i ON i.id = x.invoice_id AND i.company_id = t.company_id
                     WHERE t.id IN (SELECT tax_id FROM l10n_it_tu_tax_reference WHERE id IN %(ids)s) AND t.l10n_it_tu_converted
                       AND i.state IN ('open', 'paid') AND i.l10n_it_tu_text_date IS NULL
               ) d
                WHERE (SELECT r.id FROM l10n_it_tu_tax_reference r
                        WHERE r.tax_id = d.tax_id
                          AND (r.date_from <= d.day OR (r.date_from IS NULL AND NOT COALESCE(r.follows_switch, false)))
                        ORDER BY r.date_from DESC NULLS LAST LIMIT 1) IN %(ids)s""",
            {"ids": tuple(ids)},
        )
        return fixed + cr.fetchone()[0]

    def _check_not_used(self, cr, uid, ids, context=None):
        count = self._tu_used_count(cr, ids)
        if count:
            raise orm.except_orm(_("Error"), _("The reference was already used by %s confirmed documents: add a row with a new date") % count)

    def create(self, cr, uid, vals, context=None):
        vals = dict(vals)
        self._check_text(cr, uid, vals, context)
        if vals.get("follows_switch"):
            vals["date_from"] = self._switch_date(cr, vals["tax_id"])
        row_id = super(TuTaxReference, self).create(cr, uid, vals, context)
        # why: a new row may start before documents that have no fixed texts, their XML would change
        self._check_not_used(cr, uid, [row_id], context)
        self.pool.get("account.tax")._tu_sync(cr, [vals["tax_id"]])
        return row_id

    def write(self, cr, uid, ids, vals, context=None):
        ids = [ids] if isinstance(ids, (int, long)) else ids
        if (context or {}).get(SYNC_KEY) and uid == SUPERUSER_ID:
            # the switch date of the company moved: res.company has already checked the documents
            return super(TuTaxReference, self).write(cr, uid, ids, vals, context)
        self._check_text(cr, uid, vals, context)
        changed = False
        for row in self.read(cr, uid, ids, LOCKED_FIELDS, context, load="_classic_write") if ids else []:
            changed = changed or any(key in vals and (vals[key] or False) != (row[key] or False) for key in LOCKED_FIELDS)
        if changed:
            self._check_not_used(cr, uid, ids, context)
        tax_ids = [row.tax_id.id for row in self.browse(cr, uid, ids, context=context)]
        res = super(TuTaxReference, self).write(cr, uid, ids, vals, context)
        for row in self.browse(cr, uid, ids, context=context):
            switch = self._switch_date(cr, row.tax_id.id)
            if row.follows_switch and (row.date_from or False) != switch:
                super(TuTaxReference, self).write(cr, uid, [row.id], {"date_from": switch}, context)
            tax_ids.append(row.tax_id.id)
        if changed:
            self._check_not_used(cr, uid, ids, context)
        self.pool.get("account.tax")._tu_sync(cr, list(set(tax_ids)))
        return res

    def unlink(self, cr, uid, ids, context=None):
        ids = [ids] if isinstance(ids, (int, long)) else ids
        if not ids:
            return True
        self._check_not_used(cr, uid, ids, context)
        tax_ids = list(set(row.tax_id.id for row in self.browse(cr, uid, ids, context=context)))
        res = super(TuTaxReference, self).unlink(cr, uid, ids, context)
        self.pool.get("account.tax")._tu_sync(cr, tax_ids)
        return res

    def onchange_follows_switch(self, cr, uid, ids, follows_switch, context=None):
        return {"value": {"date_from": False}}


class TuInvoiceText(orm.Model):
    _name = "l10n_it_tu.invoice.text"
    _description = "TU IVA texts fixed on a confirmed document"
    _order = "invoice_id, id"

    _columns = {
        "invoice_id": fields.many2one("account.invoice", "Document", required=True, ondelete="cascade", select=True),
        # why: stored, on 6.1 a rule that goes through the document would search all of them
        "company_id": fields.related("invoice_id", "company_id", type="many2one", relation="res.company", string="Company", store=True, readonly=True),
        "tax_id": fields.many2one("account.tax", "Tax", required=True, ondelete="restrict", select=True),
        "name": fields.char("Tax name", size=64),
        "reference": fields.char("Law reference", size=100),
        "reference_id": fields.many2one("l10n_it_tu.tax.reference", "Reference row", ondelete="set null", select=True),
    }
    _sql_constraints = [("invoice_tax_uniq", "unique(invoice_id, tax_id)", "The texts of the tax are already fixed on the document.")]

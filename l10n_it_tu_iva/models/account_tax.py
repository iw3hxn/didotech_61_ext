# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
import logging

from openerp import SUPERUSER_ID
from openerp.osv import fields, orm
from openerp.tools.translate import _

from .common import DATE_KEY, INVOICE_KEY, SYNC_KEY
from .tu_names import TuNames, tu_name_columns

_logger = logging.getLogger(__name__)


class AccountTax(TuNames, orm.Model):
    _inherit = "account.tax"

    _tu_dated_fields = ("name", "law_reference")

    _columns = dict(
        tu_name_columns(),
        l10n_it_tu_reference_ids=fields.one2many("l10n_it_tu.tax.reference", "tax_id", "Law references"),
        l10n_it_tu_concordance_id=fields.many2one("l10n_it_tu.concordance", "Concordance row", readonly=True, ondelete="restrict"),
    )

    # ------------------------------------------------------------------ service
    def _tu_references(self, cr, ids, on_date):
        """``{tax_id: {"id", "reference"}}``: latest dated row not after the date, else the «since always» row."""
        if not ids:
            return {}
        cr.execute(
            """SELECT tax_id, id, reference FROM l10n_it_tu_tax_reference
                WHERE tax_id IN %s AND (date_from <= %s OR (date_from IS NULL AND NOT COALESCE(follows_switch, false)))
                ORDER BY tax_id, date_from NULLS FIRST""",
            (tuple(ids), on_date),
        )
        return dict((tax_id, {"id": row_id, "reference": reference}) for tax_id, row_id, reference in cr.fetchall())

    def _tu_texts(self, cr, ids, on_date, lang=None):
        """``{id: {name, reference, reference_id}}`` of every tax at the date."""
        ids = list(ids)
        names, rows = self._tu_names(cr, ids, on_date, lang), self._tu_references(cr, ids, on_date)
        res = {}
        for tax in self._tu_raw(cr, ids, ["name", "law_reference"], lang):
            converted = tax["id"] in names
            row = converted and rows.get(tax["id"])
            res[tax["id"]] = {
                "name": names.get(tax["id"], tax["name"]),
                "reference": (row["reference"] if row else tax["law_reference"]) or False,
                "reference_id": row["id"] if row else False,
            }
        return res

    def _tu_context_texts(self, cr, ids, context):
        res, on_date = {}, context.get(DATE_KEY)
        if context.get(INVOICE_KEY):
            # why: only the reference, the name of the tax line is already stored on the document
            for tax_id, reference in self.pool.get("account.invoice")._tu_references(cr, context[INVOICE_KEY], ids).items():
                res[tax_id] = {"law_reference": reference}
        elif on_date:
            converted = self._tu_names(cr, ids, on_date, context.get("lang"))
            for tax_id, texts in self._tu_texts(cr, converted.keys(), on_date, context.get("lang")).items():
                res[tax_id] = {"name": texts["name"], "law_reference": texts["reference"]}
        return res

    def _tu_today_values(self, cr, ids, today, lang):
        converted = self._tu_names(cr, ids, today, lang)
        return dict(
            (tax_id, {"name": texts["name"], "law_reference": texts["reference"]}) for tax_id, texts in self._tu_texts(cr, converted.keys(), today, lang).items()
        )

    def cron_l10n_it_tu_sync(self, cr, uid, context=None):
        """Daily: names and law references valid today, company by company, so that an error of one does not stop the others."""
        for company_id in self.pool.get("res.company").search(cr, SUPERUSER_ID, []):
            for model in ("account.tax", "account.tax.code"):
                cr.execute("SAVEPOINT l10n_it_tu_sync")
                try:
                    self.pool.get(model)._tu_sync_companies(cr, [company_id])
                    cr.execute("RELEASE SAVEPOINT l10n_it_tu_sync")
                except Exception:
                    cr.execute("ROLLBACK TO SAVEPOINT l10n_it_tu_sync")
                    _logger.exception("TU IVA sync of %s failed for company %s", model, company_id)
        return True

    # ------------------------------------------------------------------ ORM
    def write(self, cr, uid, ids, vals, context=None):
        if "law_reference" in vals and not (uid == SUPERUSER_ID and (context or {}).get(SYNC_KEY)):
            for tax in self._tu_raw(cr, [ids] if isinstance(ids, (int, long)) else ids, ["name", "law_reference", "l10n_it_tu_converted"]):
                if tax["l10n_it_tu_converted"] and (tax["law_reference"] or False) != (vals["law_reference"] or False):
                    raise orm.except_orm(
                        _("Error"),
                        _('The law reference of the converted tax "%s" follows its dated references: change them in the page «TU IVA» of the tax') % tax["name"],
                    )
        return super(AccountTax, self).write(cr, uid, ids, vals, context)

    def unlink(self, cr, uid, ids, context=None):
        ids = [ids] if isinstance(ids, (int, long)) else ids
        cr.execute("SELECT 1 FROM l10n_it_tu_invoice_text WHERE tax_id IN %s LIMIT 1", (tuple(ids) or (0,),))
        if cr.fetchone():
            raise orm.except_orm(_("Error"), _("The tax is in the fiscal texts of confirmed documents: archive it instead of deleting it"))
        return super(AccountTax, self).unlink(cr, uid, ids, context)

    def copy_data(self, cr, uid, record_id, default=None, context=None):
        default = dict(default or {}, l10n_it_tu_reference_ids=[], l10n_it_tu_concordance_id=False)
        return super(AccountTax, self).copy_data(cr, uid, record_id, default, context)

    def get_tax_by_invoice_tax(self, cr, uid, invoice_tax, context=None):
        """A tax without a code is found by its name: the document may carry the one of the other period."""
        if " - " not in invoice_tax and not self.search(cr, uid, [("name", "=", invoice_tax)], context=context):
            tax_ids = self.search(cr, uid, ["|", ("l10n_it_tu_name_before", "=", invoice_tax), ("l10n_it_tu_name_after", "=", invoice_tax)], context=context)
            if len(tax_ids) == 1:
                return tax_ids[0]
        return super(AccountTax, self).get_tax_by_invoice_tax(cr, uid, invoice_tax, context=context)

# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp import SUPERUSER_ID
from openerp.osv import fields, orm
from openerp.tools.translate import _

from .common import SYNC_KEY, date_it


class ResCompany(orm.Model):
    _inherit = "res.company"

    _columns = {
        "l10n_it_tu_switch_date": fields.date("TU IVA switch date", help="From this date the documents carry the articles of the D.Lgs. 10/2026. Empty: never."),
        "l10n_it_tu_refund_policy": fields.selection(
            [("origin", "Same texts as the original document"), ("tu", "TU texts")], "Credit notes on earlier documents", required=True
        ),
        "l10n_it_tu_check_until": fields.date(
            "TU references check until", help="Until this date the user checks the law references before confirming a customer document. Empty: no check."
        ),
    }
    _defaults = {
        "l10n_it_tu_switch_date": "2027-01-01",
        "l10n_it_tu_refund_policy": "origin",
        "l10n_it_tu_check_until": "2027-03-31",
    }

    def _check_until(self, cr, uid, ids, context=None):
        return not any(
            company.l10n_it_tu_switch_date and company.l10n_it_tu_check_until and company.l10n_it_tu_check_until < company.l10n_it_tu_switch_date
            for company in self.browse(cr, uid, ids, context=context)
        )

    _constraints = [(_check_until, "The end of the check must be on or after the switch date.", ["l10n_it_tu_check_until"])]

    def _tu_check_switch_move(self, cr, uid, ids, new_switch, context=None):
        """Block a later switch date when confirmed documents already carry the TU texts; no date means «never»."""
        for company in self.browse(cr, SUPERUSER_ID, ids):
            switch = company.l10n_it_tu_switch_date
            if not switch or (new_switch and new_switch <= switch):
                continue
            cr.execute(
                """SELECT min(i.l10n_it_tu_text_date), count(DISTINCT i.id) FROM account_invoice i
                     JOIN l10n_it_tu_invoice_text t ON t.invoice_id = i.id JOIN account_tax x ON x.id = t.tax_id
                    WHERE i.company_id = %s AND i.state IN ('open', 'paid') AND x.l10n_it_tu_converted
                      AND i.l10n_it_tu_text_date >= %s AND i.l10n_it_tu_text_date < %s""",
                (company.id, switch, new_switch or "9999-12-31"),
            )
            first, count = cr.fetchone()
            if count:
                raise orm.except_orm(
                    _("Error"),
                    _("There are %(count)s confirmed documents that already used the TU texts from %(first)s: the switch date cannot be later than %(first)s")
                    % {"count": count, "first": date_it(first)},
                )

    def write(self, cr, uid, ids, vals, context=None):
        ids = [ids] if isinstance(ids, (int, long)) else ids
        if "l10n_it_tu_switch_date" not in vals:
            return super(ResCompany, self).write(cr, uid, ids, vals, context)
        self._tu_check_switch_move(cr, uid, ids, vals["l10n_it_tu_switch_date"], context)
        res = super(ResCompany, self).write(cr, uid, ids, vals, context)
        reference_obj = self.pool.get("l10n_it_tu.tax.reference")
        row_ids = reference_obj.search(cr, SUPERUSER_ID, [("follows_switch", "=", True), ("tax_id.company_id", "in", ids)], context={"active_test": False})
        reference_obj.write(cr, SUPERUSER_ID, row_ids, {"date_from": vals["l10n_it_tu_switch_date"] or False}, {SYNC_KEY: True})
        for model in ("account.tax", "account.tax.code"):
            self.pool.get(model)._tu_sync_companies(cr, ids)
        return res

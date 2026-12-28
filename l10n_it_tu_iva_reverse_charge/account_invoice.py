# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp.osv import orm

from openerp.addons.l10n_it_tu_iva.models import common


class AccountInvoice(orm.Model):
    _inherit = "account.invoice"

    def auto_invoice_vals(self, cr, uid, invoice_id, fiscal_position_id, context=None):
        vals = super(AccountInvoice, self).auto_invoice_vals(cr, uid, invoice_id, fiscal_position_id, context)
        if vals:
            # why: the self-invoice is dated when the purchase is booked, but the operation is the same: the two documents
            # must cite the same articles, also for a credit note that keeps the texts of a purchase made before
            invoice = self.browse(cr, uid, invoice_id, context)
            on_date, switch = self._tu_text_date(invoice), invoice.company_id.l10n_it_tu_switch_date
            before = bool(switch and on_date < switch <= (vals.get("date_invoice") or common.today()))
            vals.update(l10n_it_tu_effected_before=before, l10n_it_tu_effective_date=before and on_date)
        return vals

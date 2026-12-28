# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
import time

from openerp import SUPERUSER_ID
from openerp.osv import fields, orm
from openerp.tools.translate import _

from ..models.account_invoice import CHECKED_KEY, CONFIRMED, REASONS

# order of the window: the expiring references first
SEQUENCE = {"expiring": 0, "old_reference": 1, "cross_refund": 2, "effected_before": 3, "reference": 4}


class TuCheckWizard(orm.TransientModel):
    _name = "l10n_it_tu.check.wizard"
    _description = "TU IVA references check before confirming"

    _columns = {
        "invoice_ids": fields.many2many("account.invoice", "l10n_it_tu_check_invoice_rel", "wizard_id", "invoice_id", "Documents"),
        "line_ids": fields.one2many("l10n_it_tu.check.wizard.line", "wizard_id", "References"),
        "is_bulk": fields.boolean("Several documents", readonly=True),
        "from_list": fields.boolean("From the button of the list", readonly=True),
        "other_count": fields.integer("Documents without references to check", readonly=True),
    }

    def open_for(self, cr, uid, invoice_ids, is_bulk, context=None, from_list=False):
        """Action of the window, or ``False`` when the documents have nothing to check."""
        lines = self.pool.get("account.invoice").tu_check_lines(cr, uid, invoice_ids, context)
        if not lines:
            return False
        wizard_id = self.create(
            cr,
            uid,
            {
                "invoice_ids": [(6, 0, invoice_ids)],
                "is_bulk": is_bulk,
                "from_list": from_list,
                "other_count": len(set(invoice_ids) - set(line["invoice_id"] for line in lines)),
                "line_ids": [(0, 0, dict(line, sequence=SEQUENCE[line["reason"]])) for line in lines],
            },
            context,
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("TU references check"),
            "res_model": self._name,
            "res_id": wizard_id,
            "view_type": "form",
            "view_mode": "form",
            "target": "new",
            "context": context or {},
        }

    def action_confirm(self, cr, uid, ids, context=None):
        wizard = self.browse(cr, uid, ids[0], context=context)
        invoice_obj = self.pool.get("account.invoice")
        invoice_ids = [invoice.id for invoice in wizard.invoice_ids]
        # why: the same window may be open twice, a document already confirmed keeps who checked it
        to_confirm = [invoice.id for invoice in wizard.invoice_ids if invoice.state not in CONFIRMED]
        checked_ids = list(set(line.invoice_id.id for line in wizard.line_ids) & set(to_confirm))
        ctx = dict((key, value) for key, value in (context or {}).items() if key in ("lang", "tz"))
        ctx.update({CHECKED_KEY: True, "active_model": "account.invoice", "active_ids": invoice_ids, "active_id": invoice_ids[0]})
        if wizard.is_bulk:
            result = self.pool.get("account.invoice.confirm").invoice_confirm(cr, uid, [], ctx)
        elif wizard.from_list:
            result = invoice_obj.tu_list_approve(cr, uid, invoice_ids, ctx)
        else:
            result = invoice_obj.create_form_validate_check(cr, uid, invoice_ids, ctx)
        # why: the confirmation may still ask for missing values: the check of the references is done all the same
        invoice_obj.write(
            cr, SUPERUSER_ID, checked_ids, {"l10n_it_tu_checked_uid": uid, "l10n_it_tu_checked_on": time.strftime("%Y-%m-%d %H:%M:%S")}
        )
        if not isinstance(result, dict):
            return {"type": "ir.actions.act_window_close"}
        # why: the window of the missing values comes without a context, and the client would fill ``active_id`` with this window
        return dict(result, context=dict(result.get("context") or {}, **ctx))


class TuCheckWizardLine(orm.TransientModel):
    _name = "l10n_it_tu.check.wizard.line"
    _description = "TU IVA references check line"
    _order = "sequence, invoice_id, id"

    _columns = {
        "wizard_id": fields.many2one("l10n_it_tu.check.wizard", "Check", required=True, ondelete="cascade"),
        "sequence": fields.integer("Sequence"),
        "invoice_id": fields.many2one("account.invoice", "Document", readonly=True),
        "partner_id": fields.related("invoice_id", "partner_id", type="many2one", relation="res.partner", string="Customer", readonly=True),
        "origin": fields.related("invoice_id", "origin", type="char", size=64, string="Source document", readonly=True),
        "amount_total": fields.related("invoice_id", "amount_total", type="float", string="Total", readonly=True),
        "date_invoice": fields.related("invoice_id", "date_invoice", type="date", string="Date", readonly=True),
        "tax_id": fields.many2one("account.tax", "Tax record", readonly=True),
        "tax_name": fields.char("Tax", size=64, readonly=True),
        "reference": fields.char("Reference in the XML", size=100, readonly=True),
        "reason": fields.selection(REASONS, "Reason", readonly=True),
        "detail": fields.char("Detail", size=128, readonly=True),
    }

    # why: the related fields read as administrator, the line must be on a document the user may read
    def _check_invoice(self, cr, uid, vals, context=None):
        if vals.get("invoice_id"):
            invoice_obj = self.pool.get("account.invoice")
            invoice_obj.check_access_rights(cr, uid, "read")
            invoice_obj.check_access_rule(cr, uid, [vals["invoice_id"]], "read", context=context)

    def create(self, cr, uid, vals, context=None):
        self._check_invoice(cr, uid, vals, context)
        return super(TuCheckWizardLine, self).create(cr, uid, vals, context)

    def write(self, cr, uid, ids, vals, context=None):
        self._check_invoice(cr, uid, vals, context)
        return super(TuCheckWizardLine, self).write(cr, uid, ids, vals, context)


class AccountInvoiceConfirm(orm.TransientModel):
    _inherit = "account.invoice.confirm"

    def invoice_confirm(self, cr, uid, ids, context=None):
        context = context or {}
        if not context.get(CHECKED_KEY) and context.get("active_ids"):
            action = self.pool.get("l10n_it_tu.check.wizard").open_for(cr, uid, context["active_ids"], True, context)
            if action:
                return action
        return super(AccountInvoiceConfirm, self).invoice_confirm(cr, uid, ids, context=context)

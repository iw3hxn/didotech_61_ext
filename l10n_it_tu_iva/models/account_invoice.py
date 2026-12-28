# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp import SUPERUSER_ID, netsvc
from openerp.osv import fields, orm
from openerp.tools.translate import _

from . import common
from .common import DATE_KEY, date_it
from .recognizer import recognize

REFUND_TYPES = ("out_refund", "in_refund")
CONFIRMED = ("open", "paid")
CHECKED_KEY = "l10n_it_tu_checked"  # the user has just checked the references
SYSTEM_FIELDS = ("l10n_it_tu_text_date", "l10n_it_tu_text_ids", "l10n_it_tu_checked_uid", "l10n_it_tu_checked_on")
LOCKED_FIELDS = ("l10n_it_tu_effected_before", "l10n_it_tu_effective_date", "l10n_it_tu_origin_id")
REASONS = [
    ("reference", "Law reference present"),
    ("expiring", "Reference expiring on 31/12/2026: check the extension before confirming"),
    ("old_reference", "Old reference without a TU row"),
    ("cross_refund", "Credit note across the switch"),
    ("effected_before", "2026 texts kept"),
]
EXPIRING_OUTCOME = "IN_SCADENZA_31_12_2026"
OLD_NORM_KINDS = ("norm", "inferred", "multiple")


class AccountInvoice(orm.Model):
    _inherit = "account.invoice"

    _columns = {
        "l10n_it_tu_effected_before": fields.boolean(
            "Operation made before the TU switch",
            readonly=True,
            states={"draft": [("readonly", False)], "proforma2": [("readonly", False)]},
            help="The document is dated from the switch but the operation was made before: it keeps the 2026 articles.",
        ),
        "l10n_it_tu_effective_date": fields.date(
            "Effective date", readonly=True, states={"draft": [("readonly", False)], "proforma2": [("readonly", False)]}
        ),
        "l10n_it_tu_origin_id": fields.many2one(
            "account.invoice",
            "Credited document",
            readonly=True,
            states={"draft": [("readonly", False)], "proforma2": [("readonly", False)]},
            help="The original document of a credit note: when it is dated before the switch the credit note can keep its texts.",
        ),
        "l10n_it_tu_text_date": fields.date("Fiscal texts date", readonly=True),
        "l10n_it_tu_text_ids": fields.one2many("l10n_it_tu.invoice.text", "invoice_id", "Fiscal texts", readonly=True),
        "l10n_it_tu_checked_uid": fields.many2one("res.users", "References checked by", readonly=True),
        "l10n_it_tu_checked_on": fields.datetime("References checked on", readonly=True),
    }

    def _check_effective_date(self, cr, uid, ids, context=None):
        for invoice in self.browse(cr, uid, ids, context=context):
            if invoice.l10n_it_tu_effected_before:
                switch, effective = invoice.company_id.l10n_it_tu_switch_date, invoice.l10n_it_tu_effective_date
                if not effective or (switch and effective >= switch):
                    return False
        return True

    _constraints = [
        (
            _check_effective_date,
            "For an operation made before the switch write its effective date, earlier than the switch date of the company.",
            ["l10n_it_tu_effective_date"],
        )
    ]

    # ------------------------------------------------------------------ texts of the document
    def _tu_cross_origin_date(self, invoice):
        """Text date of the credited document when this credit note, dated from the switch, refunds an earlier one."""
        origin, switch = invoice.l10n_it_tu_origin_id, invoice.company_id.l10n_it_tu_switch_date
        if invoice.type not in REFUND_TYPES or not switch or not origin or origin.state not in CONFIRMED:
            return False
        origin_date = origin.l10n_it_tu_text_date or origin.date_invoice
        return origin_date if origin_date and origin_date < switch <= (invoice.date_invoice or common.today()) else False

    def _tu_text_date(self, invoice):
        if invoice.state in CONFIRMED and invoice.l10n_it_tu_text_date:
            return invoice.l10n_it_tu_text_date
        if invoice.l10n_it_tu_effected_before and invoice.l10n_it_tu_effective_date:
            return invoice.l10n_it_tu_effective_date
        origin_date = self._tu_cross_origin_date(invoice)
        if origin_date and invoice.company_id.l10n_it_tu_refund_policy == "origin":
            return origin_date
        return invoice.date_invoice or common.today()

    def _tu_tax_ids(self, cr, invoice):
        """Taxes of the lines with their children, and the ones the tax lines name by code (the XML looks them up that way)."""
        tax_ids = set()
        for line in invoice.invoice_line:
            for tax in line.invoice_line_tax_id:
                tax_ids.update([tax.id] + [child.id for child in tax.child_ids])
        codes = [line.name.split(" - ")[0] for line in invoice.tax_line if " - " in (line.name or "")]
        if codes:
            tax_ids.update(self.pool.get("account.tax").search(cr, SUPERUSER_ID, [("description", "in", codes)]))
        return sorted(tax_ids)

    def _tu_references(self, cr, invoice_id, tax_ids):
        """``{tax_id: law reference}`` of the document: the fixed one, else the one valid at the date of its texts."""
        invoice = self.browse(cr, SUPERUSER_ID, invoice_id)
        texts = self.pool.get("account.tax")._tu_texts(cr, tax_ids, self._tu_text_date(invoice))
        res = dict((tax_id, row["reference"]) for tax_id, row in texts.items())
        if invoice.state in CONFIRMED:
            res.update((row.tax_id.id, row.reference or False) for row in invoice.l10n_it_tu_text_ids if row.tax_id.id in res)
        return res

    # ------------------------------------------------------------------ confirmation
    def _tu_rename_tax_lines(self, cr, invoice):
        """Give the automatic tax lines the name valid for the document: a draft may have waited across the switch."""
        tax_obj, line_obj = self.pool.get("account.tax"), self.pool.get("account.invoice.tax")
        on_date, size = self._tu_text_date(invoice), line_obj._columns["name"].size
        switch = invoice.company_id.l10n_it_tu_switch_date
        lines = [line for line in invoice.tax_line if not line.manual]
        if not switch or not lines:
            return
        renamed, right = {}, set()
        for lang in tax_obj._tu_langs(cr):
            for tax in tax_obj._tu_raw(
                cr, self._tu_tax_ids(cr, invoice), ["description", "l10n_it_tu_converted", "l10n_it_tu_name_before", "l10n_it_tu_name_after"], lang
            ):
                before, after = tax["l10n_it_tu_name_before"], tax["l10n_it_tu_name_after"]
                if not (tax["l10n_it_tu_converted"] and before and after):
                    continue
                prefix = tax["description"] and tax["description"] + " - " or ""
                before, after = (prefix + before)[:size], (prefix + after)[:size]
                old, new = (before, after) if on_date >= switch else (after, before)
                renamed.setdefault(old, new)
                right.add(new)
        for line in lines:
            if line.name in renamed and line.name not in right:
                line_obj.write(cr, SUPERUSER_ID, [line.id], {"name": renamed[line.name]})

    def _tu_fix_texts(self, cr, ids):
        """Fix on the just confirmed documents the date and the texts of their taxes, in the language of the partner."""
        text_obj, tax_obj = self.pool.get("l10n_it_tu.invoice.text"), self.pool.get("account.tax")
        for invoice in self.browse(cr, SUPERUSER_ID, ids):
            on_date = self._tu_text_date(invoice)
            text_obj.unlink(cr, SUPERUSER_ID, [row.id for row in invoice.l10n_it_tu_text_ids])
            texts = tax_obj._tu_texts(cr, self._tu_tax_ids(cr, invoice), on_date, invoice.partner_id.lang)
            for tax_id, values in sorted(texts.items()):
                text_obj.create(cr, SUPERUSER_ID, dict(values, invoice_id=invoice.id, tax_id=tax_id))
            self.write(cr, SUPERUSER_ID, [invoice.id], {"l10n_it_tu_text_date": on_date})

    def action_move_create(self, cr, uid, ids, context=None):
        ids = [ids] if isinstance(ids, (int, long)) else ids
        # why: a document that already has its entry was issued, whatever its state says: it keeps its texts
        to_fix = [invoice.id for invoice in self.browse(cr, SUPERUSER_ID, ids) if invoice.state not in CONFIRMED and not invoice.move_id]
        for invoice in self.browse(cr, SUPERUSER_ID, to_fix):
            # why: before super(), the entry takes its descriptions from the tax lines
            self._tu_rename_tax_lines(cr, invoice)
        res = super(AccountInvoice, self).action_move_create(cr, uid, ids, context)
        self._tu_fix_texts(cr, to_fix)
        return res

    def refund(self, cr, uid, ids, *args, **kwargs):
        new_ids = []
        for invoice_id in ids:
            refund_ids = super(AccountInvoice, self).refund(cr, uid, [invoice_id], *args, **kwargs)
            self.write(cr, uid, refund_ids, {"l10n_it_tu_origin_id": invoice_id})
            new_ids += refund_ids
        return new_ids

    # ------------------------------------------------------------------ ORM
    def copy_data(self, cr, uid, record_id, default=None, context=None):
        default = dict(default or {})
        for field in SYSTEM_FIELDS + LOCKED_FIELDS:
            default.setdefault(field, [] if field.endswith("_ids") else False)
        return super(AccountInvoice, self).copy_data(cr, uid, record_id, default, context)

    def create(self, cr, uid, vals, context=None):
        if uid != SUPERUSER_ID:
            vals = dict((key, value) for key, value in vals.items() if key not in SYSTEM_FIELDS)
        return super(AccountInvoice, self).create(cr, uid, vals, context)

    def write(self, cr, uid, ids, vals, context=None):
        if uid != SUPERUSER_ID and set(SYSTEM_FIELDS) & set(vals):
            raise orm.except_orm(_("Error"), _("The fiscal texts fixed at confirmation cannot be edited by hand"))
        if set(LOCKED_FIELDS) & set(vals):
            for row in self.read(cr, uid, [ids] if isinstance(ids, (int, long)) else ids, ("state", "move_id") + LOCKED_FIELDS, context, load="_classic_write"):
                if (row["state"] in CONFIRMED or row["move_id"]) and any(key in vals and (vals[key] or False) != (row[key] or False) for key in LOCKED_FIELDS):
                    raise orm.except_orm(_("Error"), _("The operation made before the switch cannot be changed on a confirmed document"))
        return super(AccountInvoice, self).write(cr, uid, ids, vals, context)

    # ------------------------------------------------------------------ check window
    def _tu_reason(self, cr, uid, invoice, context=None):
        """``(reason, detail)`` that hold for the whole document, or ``(False, "")`` when only its taxes matter."""
        if invoice.l10n_it_tu_effected_before and invoice.l10n_it_tu_effective_date:
            return "effected_before", _("Operation made on %s") % date_it(invoice.l10n_it_tu_effective_date)
        origin_date = self._tu_cross_origin_date(invoice)
        if origin_date:
            if invoice.company_id.l10n_it_tu_refund_policy == "origin":
                return "cross_refund", _("Texts of the original document, dated %s") % date_it(origin_date)
            return "cross_refund", _("TU texts, the original document is dated %s") % date_it(origin_date)
        return False, ""

    def tu_check_lines(self, cr, uid, ids, context=None):
        """One dict per (draft customer document, tax with a reference) the user must check before confirming."""
        tax_obj, nature_obj = self.pool.get("account.tax"), self.pool.get("l10n_it_tu.nature.default")
        nature_ids = nature_obj.search(cr, SUPERUSER_ID, [("expiring", "=", True)])
        expiring = [row["nature"] for row in nature_obj.read(cr, SUPERUSER_ID, nature_ids, ["nature"])]
        lines = []
        # why: the rights are those of the user on the documents, the switch date of the company is system data
        self.check_access_rights(cr, uid, "read")
        self.check_access_rule(cr, uid, ids, "read", context=context)
        for invoice in self.browse(cr, SUPERUSER_ID, ids):
            company = invoice.company_id
            switch, until = company.l10n_it_tu_switch_date, company.l10n_it_tu_check_until
            if invoice.state in CONFIRMED + ("cancel",) or not invoice.type.startswith("out_") or not (switch and until):
                continue
            reason, detail = self._tu_reason(cr, uid, invoice, context)
            on_date = self._tu_text_date(invoice)
            # why: a document that keeps the old texts is checked on its own date, its text date is before the switch
            if not switch <= ((invoice.date_invoice or common.today()) if reason else on_date) <= until:
                continue
            tax_ids = self._tu_tax_ids(cr, invoice)
            texts = tax_obj._tu_texts(cr, tax_ids, on_date, (context or {}).get("lang"))
            for tax in tax_obj.browse(cr, SUPERUSER_ID, tax_ids):
                reference = texts[tax.id]["reference"]
                # why: without a nature the XML of the tax carries no reference
                if not reference or not tax.non_taxable_nature:
                    continue
                kind = recognize(reference, tax.non_taxable_nature)[1]
                if reason:
                    tax_reason = reason
                elif kind != "already_tu" and (tax.non_taxable_nature in expiring or tax.l10n_it_tu_concordance_id.outcome == EXPIRING_OUTCOME):
                    tax_reason = "expiring"
                else:
                    tax_reason = "old_reference" if kind in OLD_NORM_KINDS else "reference"
                lines.append(
                    {"invoice_id": invoice.id, "tax_id": tax.id, "tax_name": texts[tax.id]["name"], "reference": reference, "reason": tax_reason, "detail": detail}
                )
        return lines

    def create_form_validate_check(self, cr, uid, ids, context):
        """«Validate» of the customer document: first the check of the references, when there is something to check."""
        if not (context or {}).get(CHECKED_KEY):
            action = self.pool.get("l10n_it_tu.check.wizard").open_for(cr, uid, ids, False, context)
            if action:
                return action
        return super(AccountInvoice, self).create_form_validate_check(cr, uid, ids, context)

    def tu_list_approve(self, cr, uid, ids, context=None):
        """«Approve» of the list: the check of the references first, then the same workflow signal as before."""
        if not (context or {}).get(CHECKED_KEY):
            action = self.pool.get("l10n_it_tu.check.wizard").open_for(cr, uid, ids, False, context, from_list=True)
            if action:
                return action
        for invoice_id in ids:
            netsvc.LocalService("workflow").trg_validate(uid, "account.invoice", invoice_id, "invoice_open", cr)
        return True


class AccountInvoiceTax(orm.Model):
    _inherit = "account.invoice.tax"

    def compute(self, cr, uid, invoice_id, context=None):
        invoice_obj = self.pool.get("account.invoice")
        first = invoice_id if isinstance(invoice_id, (int, long)) else invoice_id[0]
        context = dict(context or {})
        context[DATE_KEY] = invoice_obj._tu_text_date(invoice_obj.browse(cr, SUPERUSER_ID, first))
        return super(AccountInvoiceTax, self).compute(cr, uid, invoice_id, context=context)

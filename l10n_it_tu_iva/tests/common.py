# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp import netsvc
from openerp.osv import orm
from openerp.tests.common import TransactionCase

from ..models import common as tu_common

ART8C = u"Art. 45 c. 1 lett. d) D.Lgs. 10/2026 (ex art. 8 c. 1 lett. c) DPR 633/72)"


class TuCase(TransactionCase):
    """Records of its own on the data of the database; ``set_today`` moves the clock of the module."""

    def setUp(self):
        super(TuCase, self).setUp()
        self._today = tu_common.today
        self.addCleanup(setattr, tu_common, "today", self._today)
        self.set_today("2026-12-28")
        self.tax_obj, self.code_obj = self.registry("account.tax"), self.registry("account.tax.code")
        self.invoice_obj = self.registry("account.invoice")
        self.company = self.registry("res.users").browse(self.cr, self.uid, self.uid).company_id
        self.company.write({"l10n_it_tu_switch_date": "2027-01-01", "l10n_it_tu_refund_policy": "origin", "l10n_it_tu_check_until": "2027-03-31"})
        self.it = {"lang": "it_IT"}
        self.journals = {}
        self._ensure_year("2026")
        self._ensure_year("2027")
        self.manager = self._user("tu_manager", ["account.group_account_manager", "account.group_account_invoice", "base.group_user"])
        self.accountant = self._user("tu_accountant", ["account.group_account_invoice", "base.group_user"])

    def set_today(self, day):
        tu_common.today = lambda: day

    def _user(self, login, groups):
        return self.registry("res.users").create(
            self.cr,
            self.uid,
            {"name": login, "login": login, "password": login, "context_lang": "it_IT", "groups_id": [(6, 0, [self.ref(group) for group in groups])]},
        )

    def _ensure_year(self, year):
        period_obj, year_obj = self.registry("account.period"), self.registry("account.fiscalyear")
        if not period_obj.search(self.cr, self.uid, [("date_start", "=", year + "-01-01"), ("company_id", "=", self.company.id), ("special", "=", False)]):
            year_id = year_obj.create(
                self.cr, self.uid, {"name": "TU " + year, "code": "T" + year, "date_start": year + "-01-01", "date_stop": year + "-12-31", "company_id": self.company.id}
            )
            year_obj.create_period(self.cr, self.uid, [year_id])

    # ------------------------------------------------------------------ records
    def _account(self, account_type):
        return self.registry("account.account").search(self.cr, self.uid, [("type", "=", account_type), ("company_id", "=", self.company.id)], limit=1)[0]

    def make_tax(self, code, name, name_it=None, reference=None, nature="N3.5", use="sale", amount=0.0):
        sign = 1 if use == "sale" else -1
        base_id = self.code_obj.create(self.cr, self.uid, {"name": "TU base " + code, "code": "B" + code, "company_id": self.company.id})
        vat_id = self.code_obj.create(self.cr, self.uid, {"name": "TU vat " + code, "code": "V" + code, "company_id": self.company.id})
        account_id = self._account("other")
        tax_id = self.tax_obj.create(
            self.cr,
            self.uid,
            {
                "name": name,
                "description": code,
                "amount": amount,
                "type": "percent",
                "type_tax_use": use,
                "non_taxable_nature": nature,
                "law_reference": reference,
                "company_id": self.company.id,
                "account_collected_id": account_id,
                "account_paid_id": account_id,
                "base_code_id": base_id,
                "ref_base_code_id": base_id,
                "tax_code_id": vat_id,
                "ref_tax_code_id": vat_id,
                "base_sign": sign,
                "ref_base_sign": -sign,
                "tax_sign": sign,
                "ref_tax_sign": -sign,
            },
        )
        if name_it:
            self.tax_obj.write(self.cr, self.uid, [tax_id], {"name": name_it}, self.it)
        return tax_id

    def make_partner(self):
        return self.registry("res.partner").create(
            self.cr, self.uid, {"name": "Cliente TU", "customer": True, "supplier": True, "lang": "it_IT", "address": [(0, 0, {"type": "default", "street": "Via Prova 1", "city": "Milano"})]}
        )

    def journal(self, kind):
        """A journal of its own: the ones of the company refuse a date before their last document."""
        if kind not in self.journals:
            journal_obj = self.registry("account.journal")
            model_id = journal_obj.search(self.cr, self.uid, [("type", "=", kind), ("company_id", "=", self.company.id)], limit=1)[0]
            view_id = journal_obj.browse(self.cr, self.uid, model_id).view_id.id
            code = "T%s" % len(self.journals)
            self.journals[kind] = journal_obj.create(
                self.cr, self.uid, {"name": "TU " + kind, "code": code, "type": kind, "view_id": view_id, "company_id": self.company.id, "update_posted": True}
            )
        return self.journals[kind]

    def make_invoice(self, tax_ids, day, invoice_type="out_invoice", **vals):
        partner = self.registry("res.partner").browse(self.cr, self.uid, vals.pop("partner_id", None) or self.make_partner())
        sale = invoice_type.startswith("out_")
        kind = ("sale" if sale else "purchase") + ("_refund" if invoice_type.endswith("refund") else "")
        data = {
            "type": invoice_type,
            "partner_id": partner.id,
            "address_invoice_id": partner.address[0].id,
            "account_id": self._account("receivable" if sale else "payable"),
            "journal_id": self.journal(kind),
            "company_id": self.company.id,
            "currency_id": self.company.currency_id.id,
            "date_invoice": day,
            "payment_term": self.registry("account.payment.term").search(self.cr, self.uid, [], limit=1)[0],
            "invoice_line": [
                (0, 0, {"name": "Riga", "quantity": 1, "price_unit": 100.0, "account_id": self._account("other"), "invoice_line_tax_id": [(6, 0, tax_ids)]})
            ],
        }
        data.update(vals)
        invoice_id = self.invoice_obj.create(self.cr, self.uid, data)
        self.invoice_obj.button_reset_taxes(self.cr, self.uid, [invoice_id], {})
        return invoice_id

    def confirm(self, invoice_id):
        netsvc.LocalService("workflow").trg_validate(self.uid, "account.invoice", invoice_id, "invoice_open", self.cr)
        invoice = self.invoice_obj.browse(self.cr, self.uid, invoice_id)
        self.assertEqual(invoice.state, "open")
        return invoice

    # ------------------------------------------------------------------ conversion
    def open_wizard(self, uid=None):
        uid, wizard_obj = uid or self.manager, self.registry("l10n_it_tu.convert.wizard")
        wizard_id = wizard_obj.action_open(self.cr, uid, self.it)["res_id"]
        return wizard_obj.browse(self.cr, uid, wizard_id, self.it)

    def line_of(self, wizard, tax_id=None, code_id=None):
        lines = [line for line in wizard.tax_line_ids if line.tax_id.id == tax_id] if tax_id else [line for line in wizard.code_line_ids if line.tax_code_id.id == code_id]
        return lines[0] if lines else None

    def convert(self, tax_ids=(), code_ids=(), uid=None, **edits):
        """Convert only the given records, with the proposals of the wizard."""
        uid = uid or self.manager
        wizard = self.open_wizard(uid)
        line_obj = self.registry("l10n_it_tu.convert.line")
        for line in list(wizard.tax_line_ids) + list(wizard.code_line_ids):
            wanted = line.tax_id.id in tax_ids if line.tax_id else line.tax_code_id.id in code_ids
            line_obj.write(self.cr, uid, [line.id], dict(edits if wanted else {}, to_convert=wanted))
        return self.registry("l10n_it_tu.convert.wizard").action_convert(self.cr, uid, [wizard.id], self.it)

    def tax(self, tax_id, **context):
        return self.tax_obj.browse(self.cr, self.uid, tax_id, context)

    def xml_reference(self, invoice_id, context=None):
        """References the export writes in ``DatiRiepilogo``."""

        class Box(object):
            pass

        body = Box()
        body.DatiBeniServizi = Box()
        body.DatiBeniServizi.DatiRiepilogo = []
        context = {"lang": "it_IT"} if context is None else context
        self.registry("wizard.export.fatturapa").setDatiRiepilogo(self.cr, self.uid, self.invoice_obj.browse(self.cr, self.uid, invoice_id), body, context=context)
        return [row.RiferimentoNormativo for row in body.DatiBeniServizi.DatiRiepilogo]

    def assertBlocked(self, method, *args, **kwargs):
        self.cr.execute("SAVEPOINT tu_blocked")
        with self.assertRaises(orm.except_orm):
            method(*args, **kwargs)
        self.cr.execute("ROLLBACK TO SAVEPOINT tu_blocked")

    def assertInvalid(self, method, *args, **kwargs):
        """A ``_constraints`` refusal: 6.1 rolls back the whole transaction, so this is the last step of a test."""
        with self.assertRaises(orm.except_orm):
            method(*args, **kwargs)

# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from __future__ import unicode_literals

from openerp.addons.l10n_it_tu_iva.tests.common import TuCase

OLD = "art. 17 c. 6 lett. a-ter) DPR 633/72"


class TestReverseCharge(TuCase):
    """The purchase creates and confirms its self-invoice, dated when the purchase is booked."""

    def setUp(self):
        super(TestReverseCharge, self).setUp()
        self.sale_tax = self.make_tax("TURCS", "RC vendite art. 17 DPR 633/72", None, OLD, "N6.7", "sale", 0.22)
        self.purchase_tax = self.make_tax("TURCP", "RC acquisti", None, None, "N6.7", "purchase", 0.22)
        self.tax_obj.write(self.cr, self.uid, [self.purchase_tax], {"auto_invoice_tax_id": self.sale_tax})
        self.convert([self.sale_tax])
        self.new = [row.reference for row in self.tax(self.sale_tax).l10n_it_tu_reference_ids if row.follows_switch][0]
        self.assertNotEqual(self.new, OLD)
        self.partner = self.registry("res.partner").browse(self.cr, self.uid, self.make_partner())
        self.position_id = self.registry("account.fiscal.position").create(
            self.cr,
            self.uid,
            {
                "name": "TU RC",
                "active_reverse_charge": True,
                "use_same_partner": True,
                "no_check_vat": True,
                "account_transient_id": self._account("other"),
                "journal_auto_invoice_id": self.journal("sale"),
                "journal_transfer_entry_id": self.journal("general"),
            },
        )

    def purchase(self, day, booked, invoice_type="in_invoice", **vals):
        self.set_today(booked)
        invoice_id = self.make_invoice(
            [self.purchase_tax],
            day,
            invoice_type,
            partner_id=self.partner.id,
            account_id=self.partner.property_account_payable.id,
            fiscal_position=self.position_id,
            registration_date=booked,
            supplier_invoice_number="%s %s" % (invoice_type, day),
            **vals
        )
        return self.confirm(invoice_id)

    def assertSelfInvoice(self, purchase, invoice_type, text_date, reference):
        document = purchase.auto_invoice_id
        # why: the transfer entry may already have reconciled it
        self.assertIn(document.state, ("open", "paid"))
        self.assertEqual((document.type, document.date_invoice), (invoice_type, purchase.registration_date))
        self.assertEqual((document.l10n_it_tu_text_date, self.xml_reference(document.id)), (text_date, [reference]))

    def test_december_purchase_booked_in_january(self):
        self.assertSelfInvoice(self.purchase("2026-12-18", "2027-01-10"), "out_invoice", "2026-12-18", OLD)

    def test_january_purchase(self):
        self.assertSelfInvoice(self.purchase("2027-01-10", "2027-01-12"), "out_invoice", "2027-01-12", self.new)

    def test_operation_made_before(self):
        purchase = self.purchase("2027-01-10", "2027-01-12", l10n_it_tu_effected_before=True, l10n_it_tu_effective_date="2026-12-20")
        self.assertSelfInvoice(purchase, "out_invoice", "2026-12-20", OLD)

    def test_credit_note_of_a_december_purchase(self):
        origin = self.purchase("2026-12-18", "2026-12-20")
        self.assertSelfInvoice(origin, "out_invoice", "2026-12-20", OLD)
        refund = self.purchase("2027-01-10", "2027-01-12", "in_refund", l10n_it_tu_origin_id=origin.id)
        self.assertSelfInvoice(refund, "out_refund", "2026-12-18", OLD)

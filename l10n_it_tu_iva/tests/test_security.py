# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from __future__ import unicode_literals

from .common import ART8C
from .test_invoice import InvoiceCase


class TestSecurity(InvoiceCase):
    """What a user can do by calling the methods, without the buttons."""

    def setUp(self):
        super(TestSecurity, self).setUp()
        self.convert([self.tax_id])
        self.set_today("2027-01-10")
        self.wizard_obj = self.registry("l10n_it_tu.check.wizard")
        self.reference_obj = self.registry("l10n_it_tu.tax.reference")

    def test_back_to_draft_does_not_change_the_fixed_texts(self):
        """W1: the state written by hand, with the entry still there, is not a new confirmation."""
        seller = self._user("tu_seller", ["account.group_account_invoice", "base.group_sale_salesman", "base.group_user"])
        invoice = self.confirm(self.invoice("2027-01-10"))
        self.invoice_obj.write(self.cr, seller, [invoice.id], {"state": "draft"})
        before = {"l10n_it_tu_effected_before": True, "l10n_it_tu_effective_date": "2026-12-20"}
        self.assertBlocked(self.invoice_obj.write, self.cr, seller, [invoice.id], before)
        self.invoice_obj.write(self.cr, seller, [invoice.id], {"date_invoice": "2026-12-20"})
        self.invoice_obj.action_move_create(self.cr, seller, [invoice.id], {"lang": "it_IT"})
        self.invoice_obj.write(self.cr, seller, [invoice.id], {"state": "open"})
        self.assertEqual(self.xml_reference(invoice.id), [ART8C])

    def test_a_cancelled_document_takes_the_new_texts(self):
        """The real way back removes the entry: the texts are fixed again."""
        invoice = self.confirm(self.invoice("2027-01-10"))
        self.invoice_obj.action_cancel(self.cr, self.uid, [invoice.id], {})
        self.invoice_obj.action_cancel_draft(self.cr, self.uid, [invoice.id])
        self.invoice_obj.write(self.cr, self.uid, [invoice.id], {"l10n_it_tu_effected_before": True, "l10n_it_tu_effective_date": "2026-12-20"})
        self.assertEqual(self.confirm(invoice.id).l10n_it_tu_text_date, "2026-12-20")

    def test_a_tax_of_a_confirmed_document_is_not_deleted(self):
        """W2"""
        invoice = self.confirm(self.invoice("2027-01-10"))
        self.assertBlocked(self.tax_obj.unlink, self.cr, self.manager, [self.tax_id])
        self.assertEqual(len(self.invoice_obj.browse(self.cr, self.uid, invoice.id).l10n_it_tu_text_ids), 1)

    def test_the_window_needs_the_rights_on_the_document(self):
        """W3"""
        nobody, invoice_id = self._user("tu_nobody", []), self.invoice("2027-01-10")
        self.assertBlocked(self.invoice_obj.tu_check_lines, self.cr, nobody, [invoice_id], {})
        line_obj = self.registry("l10n_it_tu.check.wizard.line")
        self.assertBlocked(self.wizard_obj.create, self.cr, nobody, {"line_ids": [(0, 0, {"invoice_id": invoice_id})]})
        wizard_id = self.wizard_obj.create(self.cr, nobody, {"line_ids": [(0, 0, {})]})
        line_ids = line_obj.search(self.cr, nobody, [("wizard_id", "=", wizard_id)])
        self.assertBlocked(line_obj.write, self.cr, nobody, line_ids, {"invoice_id": invoice_id})

    def test_checked_by_cannot_be_forged(self):
        """W4: neither on another document through the window, nor on a new one."""
        other, invoice_id = self.confirm(self.invoice("2027-01-10")), self.invoice("2027-01-10")
        action = self.invoice_obj.create_form_validate_check(self.cr, self.uid, [invoice_id], {"lang": "it_IT"})
        self.wizard_obj.write(self.cr, self.uid, [action["res_id"]], {"line_ids": [(0, 0, {"invoice_id": other.id})]})
        self.wizard_obj.action_confirm(self.cr, self.uid, [action["res_id"]], {"lang": "it_IT"})
        checked = [row.l10n_it_tu_checked_uid.id for row in self.invoice_obj.browse(self.cr, self.uid, [invoice_id, other.id])]
        self.assertEqual(checked, [self.uid, False])
        source = self.invoice_obj.browse(self.cr, self.uid, invoice_id)
        vals = dict((key, source[key].id) for key in ("partner_id", "address_invoice_id", "account_id", "journal_id", "company_id", "currency_id"))
        new_id = self.invoice_obj.create(self.cr, self.accountant, dict(vals, type="out_invoice", l10n_it_tu_checked_uid=self.uid, l10n_it_tu_text_date="2026-12-01"))
        new = self.invoice_obj.browse(self.cr, self.uid, new_id)
        self.assertFalse(new.l10n_it_tu_checked_uid or new.l10n_it_tu_text_date)

    def test_references_of_another_company(self):
        """W5; an archived tax of the own company stays editable."""
        # why: SQL, create() stops where the default of another module is not valid
        self.cr.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'res_company' AND column_name NOT IN ('id', 'name')")
        columns = ", ".join('"%s"' % row[0] for row in self.cr.fetchall())
        self.cr.execute("INSERT INTO res_company (name, %s) SELECT 'TU other', %s FROM res_company WHERE id = %%s RETURNING id" % (columns, columns), (self.company.id,))
        company_id = self.cr.fetchone()[0]
        foreign = self.make_tax("TUF", "NI Art.8 DPR 633/72 altra", None, "art. 8 DPR 633/72")
        self.cr.execute("UPDATE account_tax SET company_id = %s WHERE id = %s", (company_id, foreign))
        vals = {"date_from": "2027-07-01", "reference": "Testo di luglio"}
        self.assertBlocked(self.reference_obj.create, self.cr, self.manager, dict(vals, tax_id=foreign))
        self.tax_obj.write(self.cr, self.uid, [self.tax_id], {"active": False})
        self.assertTrue(self.reference_obj.create(self.cr, self.manager, dict(vals, tax_id=self.tax_id)))

    def test_the_sync_key_is_of_the_system(self):
        """I1"""
        self.assertBlocked(self.tax_obj.write, self.cr, self.manager, [self.tax_id], {"law_reference": "x"}, {"l10n_it_tu_sync": True})

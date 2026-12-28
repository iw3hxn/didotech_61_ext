# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from __future__ import unicode_literals

from .common import ART8C, TuCase

OLD = "art. 8 c. 1 lett. c) DPR 633/72"
OLD_LINE = "TU8C - NI Art.8 c.1 lett. c DPR 633/72 (deb prv)"
NEW_LINE = "TU8C - NI Art. 45 c.1 lett. d TU (deb prv)"


class InvoiceCase(TuCase):
    def setUp(self):
        super(InvoiceCase, self).setUp()
        self.tax_id = self.make_tax("TU8C", "NI Art.8 c.1 lett. c DPR 633/72 (deb prv)", None, OLD)
        self.partner_id = self.make_partner()

    def invoice(self, day, invoice_type="out_invoice", **vals):
        return self.make_invoice([self.tax_id], day, invoice_type, partner_id=self.partner_id, **vals)

    def line_names(self, invoice_id):
        return [line.name for line in self.invoice_obj.browse(self.cr, self.uid, invoice_id).tax_line]


class TestInvoice(InvoiceCase):
    def test_2026_and_2027(self):
        self.convert([self.tax_id])
        for day, line_name, reference in (("2026-12-31", OLD_LINE, OLD), ("2027-01-01", NEW_LINE, ART8C)):
            self.set_today(day)
            invoice = self.confirm(self.invoice(day))
            self.assertEqual(self.line_names(invoice.id), [line_name])
            self.assertIn(line_name, [line.name for line in invoice.move_id.line_id])
            self.assertEqual(self.xml_reference(invoice.id), [reference])
            self.assertEqual((invoice.l10n_it_tu_text_date, [row.reference for row in invoice.l10n_it_tu_text_ids]), (day, [reference]))

    def test_the_date_of_the_document_counts_not_today(self):
        self.convert([self.tax_id])
        self.set_today("2027-01-08")
        self.tax_obj.cron_l10n_it_tu_sync(self.cr, self.uid)
        invoice = self.confirm(self.invoice("2026-12-30"))
        self.assertEqual((self.line_names(invoice.id), self.xml_reference(invoice.id)), ([OLD_LINE], [OLD]))

    def test_xml_of_2026_exported_after_the_conversion(self):
        """An invoice confirmed before the module knew it: no fixed text, the date decides."""
        invoice = self.confirm(self.invoice("2026-12-10"))
        self.cr.execute("DELETE FROM l10n_it_tu_invoice_text WHERE invoice_id = %s", (invoice.id,))
        self.cr.execute("UPDATE account_invoice SET l10n_it_tu_text_date = NULL WHERE id = %s", (invoice.id,))
        self.convert([self.tax_id])
        self.set_today("2027-02-01")
        self.tax_obj.cron_l10n_it_tu_sync(self.cr, self.uid)
        self.assertEqual(self.tax(self.tax_id).law_reference, ART8C)
        self.assertEqual(self.xml_reference(invoice.id), [OLD])
        context = {"lang": "it_IT"}
        self.xml_reference(invoice.id, context)
        self.assertEqual(sorted(context), ["lang", "type"])

    def test_dated_rows_do_not_change_a_document_without_fixed_texts(self):
        """Confirmed before the module: no row added, corrected or deleted may change its XML."""
        invoice = self.confirm(self.invoice("2026-12-10"))
        self.cr.execute("DELETE FROM l10n_it_tu_invoice_text WHERE invoice_id = %s", (invoice.id,))
        self.cr.execute("UPDATE account_invoice SET l10n_it_tu_text_date = NULL WHERE id = %s", (invoice.id,))
        self.convert([self.tax_id])
        row_obj = self.registry("l10n_it_tu.tax.reference")
        original = [row for row in self.tax(self.tax_id).l10n_it_tu_reference_ids if row.origin == "original"][0]
        self.assertBlocked(row_obj.create, self.cr, self.manager, {"tax_id": self.tax_id, "date_from": "2026-12-01", "reference": "Altro"})
        self.assertBlocked(row_obj.write, self.cr, self.manager, [original.id], {"reference": "Altro"})
        self.assertBlocked(row_obj.unlink, self.cr, self.manager, [original.id])
        later = row_obj.create(self.cr, self.manager, {"tax_id": self.tax_id, "date_from": "2026-12-11", "reference": "Altro"})
        self.assertBlocked(row_obj.write, self.cr, self.manager, [later], {"date_from": "2026-12-10"})
        self.assertEqual(self.xml_reference(invoice.id), [OLD])

    def test_draft_across_the_switch(self):
        self.convert([self.tax_id])
        invoice_id = self.invoice("2026-12-28")
        self.assertEqual(self.line_names(invoice_id), [OLD_LINE])
        self.set_today("2027-01-04")
        self.invoice_obj.write(self.cr, self.uid, [invoice_id], {"date_invoice": "2027-01-04"})
        invoice = self.confirm(invoice_id)
        self.assertEqual((self.line_names(invoice_id), self.xml_reference(invoice_id)), ([NEW_LINE], [ART8C]))
        self.assertIn(NEW_LINE, [line.name for line in invoice.move_id.line_id])

    def test_a_fixed_text_does_not_move(self):
        """Also of a tax not converted yet: what was in the XML stays."""
        invoice = self.confirm(self.invoice("2026-12-10"))
        self.tax_obj.write(self.cr, self.uid, [self.tax_id], {"law_reference": "Art. 9 DPR 633/72"})
        self.assertEqual(self.xml_reference(invoice.id), [OLD])
        self.assertBlocked(self.invoice_obj.write, self.cr, self.accountant, [invoice.id], {"l10n_it_tu_text_date": "2027-01-01"})

    def test_operation_made_before(self):
        self.convert([self.tax_id])
        self.set_today("2027-01-10")
        invoice = self.confirm(self.invoice("2027-01-10", l10n_it_tu_effected_before=True, l10n_it_tu_effective_date="2026-12-20"))
        self.assertEqual((self.line_names(invoice.id), self.xml_reference(invoice.id)), ([OLD_LINE], [OLD]))
        self.assertBlocked(self.invoice_obj.write, self.cr, self.uid, [invoice.id], {"l10n_it_tu_effected_before": False})
        copy = self.invoice_obj.browse(self.cr, self.uid, self.invoice_obj.copy(self.cr, self.uid, invoice.id, {}, {}))
        self.assertFalse(copy.l10n_it_tu_effected_before or copy.l10n_it_tu_text_date or copy.l10n_it_tu_text_ids)

    def test_effective_date_is_required(self):
        self.assertInvalid(self.invoice, "2027-01-10", l10n_it_tu_effected_before=True)

    def test_effective_date_is_before_the_switch(self):
        self.assertInvalid(self.invoice, "2027-01-10", l10n_it_tu_effected_before=True, l10n_it_tu_effective_date="2027-01-01")

    def refund_of(self, day, policy):
        self.company.write({"l10n_it_tu_refund_policy": policy})
        origin = self.confirm(self.invoice("2026-12-10"))
        self.set_today(day)
        refund_id = self.invoice_obj.refund(self.cr, self.uid, [origin.id], day, None, "Reso", self.journal("sale_refund"))[0]
        self.invoice_obj.button_reset_taxes(self.cr, self.uid, [refund_id], {})
        refund = self.confirm(refund_id)
        self.assertEqual(refund.l10n_it_tu_origin_id.id, origin.id)
        return self.line_names(refund_id), self.xml_reference(refund_id)

    def test_refund_keeps_the_texts_of_the_original(self):
        self.convert([self.tax_id])
        self.assertEqual(self.refund_of("2027-01-15", "origin"), ([OLD_LINE], [OLD]))

    def test_refund_with_the_tu_texts(self):
        self.convert([self.tax_id])
        self.assertEqual(self.refund_of("2027-01-15", "tu"), ([NEW_LINE], [ART8C]))

    def test_supplier_document(self):
        tax_id = self.make_tax("TU15A", "Imponibile Escluso Art.15 DPR 633/72 (cred prv)", None, None, "N1", "purchase")
        self.convert([tax_id])
        self.set_today("2027-01-10")
        old = self.make_invoice([tax_id], "2026-12-20", "in_invoice", supplier_invoice_number="1")
        new = self.make_invoice([tax_id], "2027-01-10", "in_invoice", supplier_invoice_number="2")
        self.assertIn("DPR 633/72", self.line_names(old)[0])
        self.assertIn(" TU (cred prv)", self.line_names(new)[0])


class TestCheckWindow(InvoiceCase):
    def validate(self, invoice_id, uid=None):
        return self.invoice_obj.create_form_validate_check(self.cr, uid or self.uid, [invoice_id], {"lang": "it_IT"})

    def test_window_and_confirm(self):
        self.convert([self.tax_id])
        self.set_today("2027-01-10")
        invoice_id = self.invoice("2027-01-10")
        action = self.validate(invoice_id)
        self.assertEqual(action["res_model"], "l10n_it_tu.check.wizard")
        self.assertEqual(self.invoice_obj.browse(self.cr, self.uid, invoice_id).state, "draft")
        wizard_obj = self.registry("l10n_it_tu.check.wizard")
        line = wizard_obj.browse(self.cr, self.uid, action["res_id"]).line_ids[0]
        self.assertEqual((line.reference, line.reason), (ART8C, "reference"))
        wizard_obj.action_confirm(self.cr, self.uid, [action["res_id"]], {"lang": "it_IT"})
        invoice = self.invoice_obj.browse(self.cr, self.uid, invoice_id)
        self.assertEqual((invoice.state, invoice.l10n_it_tu_checked_uid.id), ("open", self.uid))

    def test_window_of_the_missing_values_works_on_the_invoice(self):
        """The window that follows ours validates ``active_id``: it has to be the invoice, not our window."""
        self.convert([self.tax_id])
        self.set_today("2027-01-10")
        invoice_id = self.invoice("2027-01-10")
        self.invoice_obj.browse(self.cr, self.uid, invoice_id).partner_id.write({"invoice_warn": "warning", "invoice_warn_msg": "to check"})
        action = self.validate(invoice_id)
        action = self.registry("l10n_it_tu.check.wizard").action_confirm(self.cr, self.uid, [action["res_id"]], {"active_id": action["res_id"]})
        self.assertEqual(action["res_model"], "check.account.invoice")
        self.assertEqual((action["context"]["active_id"], action["context"]["active_ids"]), (invoice_id, [invoice_id]))
        self.registry("check.account.invoice").action_invoice_validate(self.cr, self.uid, [action["res_id"]], action["context"])
        self.assertEqual(self.invoice_obj.browse(self.cr, self.uid, invoice_id).state, "open")

    def test_a_second_window_does_not_check_again(self):
        """The same draft open twice: the second confirmation leaves who checked it first."""
        self.convert([self.tax_id])
        self.set_today("2027-01-10")
        invoice_id = self.invoice("2027-01-10")
        first, second = self.validate(invoice_id), self.validate(invoice_id)
        wizard_obj = self.registry("l10n_it_tu.check.wizard")
        wizard_obj.action_confirm(self.cr, self.uid, [first["res_id"]], {"lang": "it_IT"})
        self.cr.execute("UPDATE account_invoice SET l10n_it_tu_checked_on = '2027-01-10 08:00:00' WHERE id = %s", (invoice_id,))
        move = self.invoice_obj.browse(self.cr, self.uid, invoice_id).move_id.id
        wizard_obj.action_confirm(self.cr, self.uid, [second["res_id"]], {"lang": "it_IT"})
        self.cr.execute("SELECT move_id, l10n_it_tu_checked_on FROM account_invoice WHERE id = %s", (invoice_id,))
        self.assertEqual([str(value) for value in self.cr.fetchone()], [str(move), "2027-01-10 08:00:00"])

    def test_approve_of_the_list(self):
        """The button of the list opens the same window, then confirms with the workflow signal it had."""
        self.convert([self.tax_id])
        self.set_today("2027-01-10")
        view = self.invoice_obj.fields_view_get(self.cr, self.uid, self.ref("account.invoice_tree"), "tree", {})["arch"]
        self.assertIn('name="tu_list_approve"', view)
        self.assertNotIn('name="invoice_open"', view)
        invoice_id = self.invoice("2027-01-10")
        action = self.invoice_obj.tu_list_approve(self.cr, self.uid, [invoice_id], {"lang": "it_IT"})
        self.assertEqual(self.invoice_obj.browse(self.cr, self.uid, invoice_id).state, "draft")
        self.registry("l10n_it_tu.check.wizard").action_confirm(self.cr, self.uid, [action["res_id"]], {"lang": "it_IT"})
        invoice = self.invoice_obj.browse(self.cr, self.uid, invoice_id)
        self.assertEqual((invoice.state, invoice.l10n_it_tu_checked_uid.id), ("open", self.uid))
        supplier_id = self.invoice("2027-01-10", "in_invoice", supplier_invoice_number="8")
        self.assertTrue(self.invoice_obj.tu_list_approve(self.cr, self.uid, [supplier_id], {}) is True)
        self.assertEqual(self.invoice_obj.browse(self.cr, self.uid, supplier_id).state, "open")

    def reasons(self, invoice_id):
        return [line["reason"] for line in self.invoice_obj.tu_check_lines(self.cr, self.uid, [invoice_id], {"lang": "it_IT"})]

    def test_reasons(self):
        self.set_today("2027-01-10")
        self.assertEqual(self.reasons(self.invoice("2027-01-10")), ["old_reference"])
        self.convert([self.tax_id])
        self.assertEqual(self.reasons(self.invoice("2027-01-10")), ["reference"])
        self.assertEqual(self.reasons(self.invoice("2027-01-10", l10n_it_tu_effected_before=True, l10n_it_tu_effective_date="2026-12-20")), ["effected_before"])
        origin = self.confirm(self.invoice("2026-12-10"))
        self.assertEqual(self.reasons(self.invoice("2027-01-10", "out_refund", l10n_it_tu_origin_id=origin.id)), ["cross_refund"])
        self.registry("l10n_it_tu.nature.default").write(self.cr, self.uid, self.registry("l10n_it_tu.nature.default").search(self.cr, self.uid, [("nature", "=", "N3.5")]), {"expiring": True})
        self.assertEqual(self.reasons(self.invoice("2027-01-10")), ["reference"])

    def test_outside_the_window(self):
        self.convert([self.tax_id])
        for day in ("2026-12-31", "2027-04-01"):
            self.set_today(day)
            self.assertEqual(self.reasons(self.invoice(day)), [])
        self.set_today("2027-01-10")
        self.assertEqual(self.reasons(self.invoice("2027-01-10", "in_invoice", supplier_invoice_number="9")), [])
        self.company.write({"l10n_it_tu_check_until": False})
        self.assertEqual(self.reasons(self.invoice("2027-01-10")), [])

    def test_bulk(self):
        self.convert([self.tax_id])
        self.set_today("2027-01-10")
        plain = self.make_tax("TU22", "Iva 22 TU", None, None, False, "sale", 0.22)
        ids = [self.invoice("2027-01-10"), self.make_invoice([plain], "2027-01-10")]
        action = self.registry("account.invoice.confirm").invoice_confirm(self.cr, self.uid, [], {"active_ids": ids, "lang": "it_IT"})
        wizard_obj = self.registry("l10n_it_tu.check.wizard")
        self.assertEqual(wizard_obj.browse(self.cr, self.uid, action["res_id"]).other_count, 1)
        wizard_obj.action_confirm(self.cr, self.uid, [action["res_id"]], {})
        self.assertEqual([row.state for row in self.invoice_obj.browse(self.cr, self.uid, ids)], ["open", "open"])

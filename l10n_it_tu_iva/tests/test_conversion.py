# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from __future__ import unicode_literals

import base64

from .common import ART8C, TuCase


class TestConversion(TuCase):
    def setUp(self):
        super(TestConversion, self).setUp()
        self.art8 = self.make_tax("TU8C", "Non imponibile Art.8 1c Lett c DPR 633/72 (deb prv)", "NI Art.8 1c lett c DPR 633/72 dich intento prv", "N3.5 art 8 1c lett c DPR 633/72")

    def test_proposal_and_conversion(self):
        line = self.line_of(self.open_wizard(), self.art8)
        self.assertTrue(line.to_convert)
        self.assertEqual(line.proposed_reference, ART8C)
        self.assertEqual(line.proposed_name, "NI Art. 45 c.1 lett. d TU dich intento prv")
        action = self.convert([self.art8])
        # the user is shown what has been converted
        self.assertEqual((action["res_model"], action["domain"]), ("account.tax", [("id", "in", [self.art8])]))
        tax = self.tax(self.art8, lang="it_IT")
        self.assertTrue(tax.l10n_it_tu_converted)
        # nothing moves before the switch
        self.assertEqual(tax.name, "NI Art.8 1c lett c DPR 633/72 dich intento prv")
        self.assertEqual(tax.law_reference, "N3.5 art 8 1c lett c DPR 633/72")
        self.assertEqual(self.tax(self.art8).l10n_it_tu_name_after, "Non imponibile Art. 45 c.1 lett. d TU (deb prv)")
        self.assertEqual(sorted((row.origin, bool(row.follows_switch), row.date_from or "") for row in tax.l10n_it_tu_reference_ids), [("conversion", True, "2027-01-01"), ("original", False, "")])
        self.assertIn("tu_manager", tax.l10n_it_tu_log)
        # a converted tax is not proposed again
        self.assertIsNone(self.line_of(self.open_wizard(), self.art8))

    def test_texts_of_the_day(self):
        self.convert([self.art8])
        for day, name, name_it, reference in (
            ("2026-12-31", "Non imponibile Art.8 1c Lett c DPR 633/72 (deb prv)", "NI Art.8 1c lett c DPR 633/72 dich intento prv", "N3.5 art 8 1c lett c DPR 633/72"),
            ("2027-01-01", "Non imponibile Art. 45 c.1 lett. d TU (deb prv)", "NI Art. 45 c.1 lett. d TU dich intento prv", ART8C),
        ):
            texts = self.tax_obj._tu_texts(self.cr, [self.art8], day, "it_IT")[self.art8]
            self.assertEqual((texts["name"], texts["reference"]), (name_it, reference))
            self.assertEqual(self.tax(self.art8, l10n_it_tu_date=day).name, name)
            self.assertEqual(self.tax(self.art8, l10n_it_tu_date=day, lang="it_IT").law_reference, reference)
            self.set_today(day)
            self.tax_obj.cron_l10n_it_tu_sync(self.cr, self.uid)
            self.assertEqual((self.tax(self.art8).name, self.tax(self.art8, lang="it_IT").name, self.tax(self.art8).law_reference), (name, name_it, reference))

    def test_edits_of_a_converted_tax(self):
        self.convert([self.art8])
        self.tax_obj.write(self.cr, self.manager, [self.art8], {"name": "Nome nuovo"}, self.it)
        tax = self.tax(self.art8, lang="it_IT")
        self.assertEqual((tax.name, tax.l10n_it_tu_name_before), ("Nome nuovo", "Nome nuovo"))
        self.assertEqual(self.tax(self.art8).name, "Non imponibile Art.8 1c Lett c DPR 633/72 (deb prv)")
        self.set_today("2027-01-05")
        self.tax_obj.cron_l10n_it_tu_sync(self.cr, self.uid)
        self.tax_obj.write(self.cr, self.manager, [self.art8], {"name": "Dal 2027"}, self.it)
        tax = self.tax(self.art8, lang="it_IT")
        self.assertEqual((tax.name, tax.l10n_it_tu_name_before, tax.l10n_it_tu_name_after), ("Dal 2027", "Nome nuovo", "Dal 2027"))
        self.assertBlocked(self.tax_obj.write, self.cr, self.manager, [self.art8], {"law_reference": "a mano"})

    def test_copy_is_not_converted(self):
        self.convert([self.art8])
        # copy() itself stops on some databases, before and without this module: the code is emptied but required
        copy = self.tax_obj.copy_data(self.cr, self.uid, self.art8, {}, self.it)
        self.assertFalse(copy["l10n_it_tu_converted"] or copy["l10n_it_tu_name_before"] or copy["l10n_it_tu_name_after"] or copy["l10n_it_tu_reference_ids"])
        self.assertEqual(len(self.tax(self.art8).l10n_it_tu_reference_ids), 2)

    def test_nature_against_text(self):
        """Nature N3.4, text "N3.1": it says it, it does not choose."""
        tax_id = self.make_tax("TU9", "Non Impon art 9 DPR 633/72 prv", None, "N3.1 NI ART 9 C1", "N3.4")
        line = self.line_of(self.open_wizard(), tax_id)
        self.assertFalse(line.to_convert)
        self.assertIn("N3.1", line.warning)
        self.assertIn("N3.4", line.warning)

    def test_text_without_norm(self):
        tax_id = self.make_tax("TUFC", "Non imponibili prv", None, "vendita estero", "N3.1")
        line = self.line_of(self.open_wizard(), tax_id)
        self.assertEqual((line.outcome, line.to_convert), ("SOLO_NATURA", False))
        self.assertTrue(line.proposed_reference)

    def test_reference_from_the_norm_of_the_name(self):
        """Split payment: the reference says no norm, the name does. Both proposals cite art. 65, not the art. 64 of the nature."""
        tax_id = self.make_tax("TUSP", "IVA art 17ter dpr 633/72 Split Payment prv", None, "N2.1", "N6.9")
        line = self.line_of(self.open_wizard(), tax_id)
        self.assertEqual(line.proposed_name, "IVA art. 65 TU Split Payment prv")
        self.assertEqual(line.proposed_reference, "Art. 65 D.Lgs. 10/2026 (ex art. 17-ter DPR 633/72)")
        self.assertFalse(line.to_convert)

    def test_expiring_is_not_convertible(self):
        nature_obj = self.registry("l10n_it_tu.nature.default")
        natures = nature_obj.browse(self.cr, self.uid, nature_obj.search(self.cr, self.uid, [("expiring", "=", True)]))
        self.assertTrue(natures)
        tax_id = self.make_tax("TUEX", "Scade TU", None, "scade", natures[0].nature)
        line = self.line_of(self.open_wizard(), tax_id)
        self.assertEqual((line.outcome, line.selectable, line.to_convert), ("IN_SCADENZA_31_12_2026", False, False))
        # ticked by a client all the same: skipped
        self.convert([self.art8, tax_id])
        self.assertFalse(self.tax(tax_id).l10n_it_tu_converted)

    def test_name_to_write_by_hand(self):
        tax_id = self.make_tax("TUH", "Escl Iva art01 c. 54e89 legge 190/2014 prv", None, "art. 8 c. 1 lett. c) DPR 633/72")
        line = self.line_of(self.open_wizard(), tax_id)
        self.assertFalse(line.to_convert or line.proposed_name)
        self.assertBlocked(self.convert, [tax_id])
        self.convert([tax_id], proposed_name="Scritto a mano")
        self.assertEqual(self.tax(tax_id).l10n_it_tu_name_after, "Scritto a mano")

    def test_purchase_tax_name_only(self):
        tax_id = self.make_tax("TUA", "Imponibile Escluso Art.15 DPR 633/72 (cred prv)", None, None, "N1", "purchase")
        line = self.line_of(self.open_wizard(), tax_id)
        self.assertFalse(line.proposed_reference)
        self.assertIn("TU (cred prv)", line.proposed_name)
        self.convert([tax_id])
        self.set_today("2027-01-01")
        self.tax_obj.cron_l10n_it_tu_sync(self.cr, self.uid)
        self.assertIn(" TU (cred prv)", self.tax(tax_id).name)
        self.assertFalse(self.tax(tax_id).law_reference)

    def test_same_name_is_refused(self):
        other = self.make_tax("TU8D", "Altro nome TU", None, "art. 8 c. 1 lett. c) DPR 633/72")
        self.assertBlocked(self.convert, [other], proposed_name="NI Art.8 1c lett c DPR 633/72 dich intento prv")

    def test_wrong_source_name_takes_the_text_of_the_user(self):
        """Italian name on art. 26, English one still on art. 15."""
        tax_id = self.make_tax("TU26", "Imponibile Escluso Art.15 DPR 633/72 (Copia prv)", "Imponibile Escluso Art.26 DPR 633/72 (deb prv)", "N. 2.2 art. 26 dpr 633/72", "N2.2")
        line = self.line_of(self.open_wizard(), tax_id)
        self.convert([tax_id])
        self.assertEqual(self.tax(tax_id).l10n_it_tu_name_after, line.proposed_name)
        self.assertNotIn("15", line.proposed_name)

    def test_tax_code(self):
        code_id = self.code_obj.create(self.cr, self.uid, {"name": "NI art. 41 D.L. 331/93 (deb prv)", "code": "TU41", "company_id": self.company.id})
        line = self.line_of(self.open_wizard(), code_id=code_id)
        self.assertTrue(line.proposed_name)
        self.assertNotIn("331", line.proposed_name)
        self.convert(code_ids=[code_id])
        before = self.code_obj.browse(self.cr, self.uid, code_id, {"l10n_it_tu_date": "2026-12-31"}).name
        after = self.code_obj.browse(self.cr, self.uid, code_id, {"l10n_it_tu_date": "2027-01-01"}).name
        self.assertEqual((before, after), ("NI art. 41 D.L. 331/93 (deb prv)", line.proposed_name))

    def test_tax_code_with_another_article_in_english(self):
        """Italian name on art. 58, English one on art. 38."""
        code_id = self.code_obj.create(self.cr, self.uid, {"name": "NI art. 38 D.L. 331/93 (deb prv)", "code": "TU58", "company_id": self.company.id})
        self.code_obj.write(self.cr, self.uid, [code_id], {"name": "NI art. 58 CO1 D.L. 331/93 (deb prv)"}, self.it)
        self.convert(code_ids=[code_id])
        self.assertEqual(self.code_obj.browse(self.cr, self.uid, code_id).l10n_it_tu_name_after, "NI art. 43 c.1 TU (deb prv)")

    def test_number_of_the_old_norm_left_behind(self):
        """The norm without its label stays out of the citation."""
        code_id = self.code_obj.create(self.cr, self.uid, {"name": "NI art. 58 CO1 331/93 (cred prv)", "code": "TU58C", "company_id": self.company.id})
        line = self.line_of(self.open_wizard(), code_id=code_id)
        self.assertFalse(line.proposed_name or line.to_convert)

    def test_export_of_the_warnings(self):
        self.make_tax("=TUF", "=1+1 prv", None, "non soggette", "N2.2")
        wizard = self.open_wizard()
        self.registry("l10n_it_tu.convert.wizard").action_export_warnings(self.cr, self.manager, [wizard.id], self.it)
        content = base64.b64decode(self.registry("l10n_it_tu.convert.wizard").read(self.cr, self.manager, wizard.id, ["export_file"], {})["export_file"]).decode("utf-8")
        self.assertIn("\"'=1+1 prv\"", content)
        self.assertNotIn("dich intento prv", content)

    def test_rights(self):
        wizard = self.open_wizard(self.accountant)
        line = self.line_of(wizard, self.art8)
        self.assertTrue(line)
        self.assertBlocked(self.registry("l10n_it_tu.convert.wizard").action_convert, self.cr, self.accountant, [wizard.id], self.it)
        self.convert([self.art8])
        row_id = self.tax(self.art8).l10n_it_tu_reference_ids[0].id
        self.assertBlocked(self.registry("l10n_it_tu.tax.reference").write, self.cr, self.accountant, [row_id], {"reference": "x"})
        self.assertBlocked(self.registry("l10n_it_tu.concordance").write, self.cr, self.manager, [line.concordance_id.id], {"reference_text": "x"})


class TestDates(TuCase):
    def setUp(self):
        super(TestDates, self).setUp()
        self.tax_id = self.make_tax("TU8C", "NI Art.8 c.1 lett. c DPR 633/72 (deb prv)", None, "art. 8 c. 1 lett. c) DPR 633/72")
        self.convert([self.tax_id])
        self.reference_obj = self.registry("l10n_it_tu.tax.reference")

    def reference(self, day):
        return self.tax_obj._tu_texts(self.cr, [self.tax_id], day)[self.tax_id]["reference"]

    def test_manual_row(self):
        self.reference_obj.create(self.cr, self.manager, {"tax_id": self.tax_id, "date_from": "2027-07-01", "reference": "Testo di luglio"})
        self.assertEqual([self.reference(day) for day in ("2026-12-31", "2027-06-30", "2027-07-01")], ["art. 8 c. 1 lett. c) DPR 633/72", ART8C, "Testo di luglio"])
        self.assertBlocked(self.reference_obj.create, self.cr, self.manager, {"tax_id": self.tax_id, "date_from": "2027-08-01", "reference": "x" * 101})
        self.assertInvalid(self.reference_obj.create, self.cr, self.manager, {"tax_id": self.tax_id, "date_from": "2027-07-01", "reference": "Due"})

    def test_switch_date_moves(self):
        self.company.write({"l10n_it_tu_switch_date": "2027-02-01"})
        self.assertEqual([self.reference(day) for day in ("2027-01-31", "2027-02-01")], ["art. 8 c. 1 lett. c) DPR 633/72", ART8C])
        self.company.write({"l10n_it_tu_switch_date": False})
        self.assertEqual(self.reference("2030-01-01"), "art. 8 c. 1 lett. c) DPR 633/72")
        self.assertEqual(self.tax(self.tax_id, l10n_it_tu_date="2030-01-01").name, "NI Art.8 c.1 lett. c DPR 633/72 (deb prv)")
        self.set_today("2027-01-10")
        self.company.write({"l10n_it_tu_switch_date": "2027-01-01"})
        self.assertEqual(self.tax(self.tax_id).law_reference, ART8C)
        self.assertInvalid(self.company.write, {"l10n_it_tu_check_until": "2026-12-01"})

    def test_a_used_row_is_locked(self):
        self.set_today("2027-01-10")
        self.confirm(self.make_invoice([self.tax_id], "2027-01-10"))
        row = [row for row in self.tax(self.tax_id).l10n_it_tu_reference_ids if row.follows_switch][0]
        self.assertBlocked(self.reference_obj.write, self.cr, self.manager, [row.id], {"reference": "Altro"})
        self.assertBlocked(self.reference_obj.unlink, self.cr, self.manager, [row.id])
        self.assertBlocked(self.company.write, {"l10n_it_tu_switch_date": "2027-02-01"})
        self.assertBlocked(self.company.write, {"l10n_it_tu_switch_date": False})
        self.reference_obj.create(self.cr, self.manager, {"tax_id": self.tax_id, "date_from": "2027-07-01", "reference": "Testo di luglio"})

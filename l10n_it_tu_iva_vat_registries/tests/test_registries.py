# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp.addons.l10n_it_tu_iva.tests.common import TuCase
from openerp.addons.l10n_it_vat_registries.models.invoice import Parser

OLD, NEW = "NI art. 41 D.L. 331/93 (deb prv)", "NI art. 39 TU (deb prv)"


class TestRegistries(TuCase):
    def test_names_of_the_period(self):
        tax_id = self.make_tax("TU41", "NI Art.41 DL 331/93 (deb prv)", None, "Art. 41 DL 331/93", "N3.2")
        code = self.tax_obj.browse(self.cr, self.uid, tax_id).base_code_id
        code.write({"name": OLD})
        self.convert(code_ids=[code.id])
        period_obj = self.registry("account.period")
        for day, name in (("2026-12-20", OLD), ("2027-01-20", NEW)):
            invoice = self.confirm(self.make_invoice([tax_id], day))
            period_ids = period_obj.search(self.cr, self.uid, [("date_start", "<=", day), ("date_stop", ">=", day), ("special", "=", False), ("company_id", "=", self.company.id)])
            # the same day of printing for both
            parser = Parser(self.cr, self.uid, "registro_iva_vendite", {"lang": "it_IT"})
            data = {"period_ids": period_ids, "journal_ids": [invoice.journal_id.id], "tax_sign": 1, "fiscal_page_base": 0}
            parser.set_context([invoice.move_id], data, [invoice.move_id.id])
            self.assertEqual(sorted(row["tax_code_name"] for row in parser._get_tax_lines(invoice.move_id)), [name, "TU vat TU41"])

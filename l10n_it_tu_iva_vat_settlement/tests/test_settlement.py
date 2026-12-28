# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp.addons.account_vat_period_end_statement.report.vat_period_end_statement import print_vat_period_end_statement as Parser
from openerp.addons.l10n_it_tu_iva.tests.common import TuCase

OLD, NEW = "NI art. 41 D.L. 331/93 (deb prv)", "NI art. 39 TU (deb prv)"


class TestSettlement(TuCase):
    def setUp(self):
        super(TestSettlement, self).setUp()
        self.code_id = self.code_obj.create(self.cr, self.uid, {"name": OLD, "code": "TU41", "company_id": self.company.id})
        base_id = self.code_obj.create(self.cr, self.uid, {"name": OLD + " base", "code": "TU41B", "company_id": self.company.id})
        tax_id = self.make_tax("TU41", "Imposta prv", None, None, False)
        self.tax_obj.write(self.cr, self.uid, [tax_id], {"tax_code_id": self.code_id, "base_code_id": base_id})
        self.convert(code_ids=[self.code_id])

    def period(self, day):
        return self.registry("account.period").search(
            self.cr, self.uid, [("date_start", "<=", day), ("date_stop", ">=", day), ("special", "=", False), ("company_id", "=", self.company.id)]
        )[0]

    def test_names_of_the_period(self):
        parser = Parser(self.cr, self.uid, "statement", {})
        for day, name in (("2026-12-20", OLD), ("2027-01-20", NEW)):
            self.assertEqual(parser._get_tax_codes_amounts(self.period(day), [self.code_id]).keys(), [name])

    def test_summary_lines(self):
        statement_obj = self.registry("account.vat.period.end.statement")
        parser = Parser(self.cr, self.uid, "statement", {})
        for day, name in (("2026-12-20", OLD), ("2027-01-20", NEW)):
            statement_id = statement_obj.create(self.cr, self.uid, {"date": day, "company_id": self.company.id})
            self.registry("account.period").write(self.cr, self.uid, [self.period(day)], {"vat_statement_id": statement_id})
            parser.set_context(statement_obj.browse(self.cr, self.uid, [statement_id]), {}, [statement_id])
            statement = parser.localcontext["objects"][0]
            self.assertEqual(statement.id, statement_id)
            code = statement._table.pool.get("account.tax.code").browse(self.cr, self.uid, self.code_id, statement._context)
            self.assertEqual(code.name, name)

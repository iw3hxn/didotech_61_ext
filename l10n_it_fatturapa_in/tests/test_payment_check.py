# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2026 Didotech srl
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
##############################################################################

import base64
import tempfile
import unittest2
import openerp.tests.common as common
from openerp import addons


class TestComparePayment(unittest2.TestCase):
    """Pure function: no database."""

    def compare(self, *args):
        from openerp.addons.l10n_it_fatturapa_in.models.account import (
            compare_fatturapa_payment)
        return compare_fatturapa_payment(*args)

    def test_equal_dates_same_method_no_mismatch(self):
        # nothing to report when XML and invoice agree
        res = self.compare(
            [('2026-10-31', 'MP05')], '2026-10-31', 'MP05', 5)
        self.assertEqual(res, (False, []))

    def test_due_date_far_apart_is_mismatch(self):
        # a due date beyond tolerance must be reported with both dates
        mismatch, lines = self.compare(
            [('2026-10-31', 'MP05')], '2026-11-30', 'MP05', 5)
        self.assertTrue(mismatch)
        text = u'\n'.join(lines)
        self.assertIn(u'31/10/2026', text)
        self.assertIn(u'30/11/2026', text)

    def test_due_date_within_tolerance(self):
        # a 3 days gap is tolerated with 5 days of tolerance
        mismatch, lines = self.compare(
            [('2026-10-31', 'MP05')], '2026-11-03', 'MP05', 5)
        self.assertFalse(mismatch)

    def test_due_date_gap_with_zero_tolerance(self):
        # the same 3 days gap is a mismatch with tolerance 0
        mismatch, lines = self.compare(
            [('2026-10-31', 'MP05')], '2026-11-03', 'MP05', 0)
        self.assertTrue(mismatch)

    def test_payer_class_differs_is_mismatch(self):
        # bonifico vs riba changes who pays: must be reported
        mismatch, lines = self.compare(
            [('2026-10-31', 'MP05')], '2026-10-31', 'MP12', 5)
        self.assertTrue(mismatch)
        text = u'\n'.join(lines)
        self.assertIn(u'MP05', text)
        self.assertIn(u'MP12', text)

    def test_unclassified_method_not_compared(self):
        # MP08 (card) has no payer class: not compared
        mismatch, lines = self.compare(
            [('2026-10-31', 'MP08')], '2026-10-31', 'MP05', 5)
        self.assertFalse(mismatch)

    def test_same_class_different_code_not_mismatch(self):
        # MP10 and MP20 are both 'addebito'
        mismatch, lines = self.compare(
            [('2026-10-31', 'MP10')], '2026-10-31', 'MP20', 5)
        self.assertFalse(mismatch)

    def test_nothing_comparable(self):
        # no date and unclassified method in XML: nothing to compare
        res = self.compare([(False, 'MP08')], '2026-10-31', 'MP05', 5)
        self.assertEqual(res, (False, []))
        res = self.compare([(False, False)], '2026-10-31', 'MP05', 5)
        self.assertEqual(res, (False, []))

    def test_no_expected_due_skips_date_check(self):
        # without an expected due date the dates are not compared
        res = self.compare(
            [('2026-10-31', 'MP05')], False, 'MP05', 5)
        self.assertEqual(res, (False, []))

    def test_multiple_installments_use_latest(self):
        # only the latest XML due date is compared with the invoice's
        res = self.compare(
            [('2026-09-30', 'MP05'), ('2026-10-31', 'MP05')],
            '2026-10-31', 'MP05', 5)
        self.assertEqual(res, (False, []))


class TestPaymentCheckInvoice(common.TransactionCase):
    """Integration: stored mismatch flag and check text on the invoice."""

    def getFile(self, filename):
        path = addons.get_module_resource(
            'l10n_it_fatturapa_in', 'tests', 'data', filename)
        with open(path) as test_data:
            with tempfile.TemporaryFile() as out:
                base64.encode(test_data, out)
                out.seek(0)
                return path, out.read()

    def setUp(self):
        super(TestPaymentCheckInvoice, self).setUp()
        self.wizard_model = self.registry('wizard.import.fatturapa')
        self.attach_model = self.registry('fatturapa.attachment.in')
        self.invoice_model = self.registry('account.invoice')
        self.term_model = self.registry('account.payment.term')
        self.pm_model = self.registry('fatturapa.payment_method')

    def import_invoice(self):
        # XML: invoice date 2015-03-16, one installment MP18 due 2015-06-03
        cr, uid = self.cr, self.uid
        file_name = 'IT05979361218_009.xml'
        attach_id = self.attach_model.create(cr, uid, {
            'name': 'IT05979361218_09P.xml',
            'datas': self.getFile(file_name)[1],
            'datas_fname': file_name,
        })
        ctx = {'active_ids': [attach_id]}
        wizard_id = self.wizard_model.create(cr, uid, {}, context=ctx)
        res = self.wizard_model.importFatturaPA(
            cr, uid, [wizard_id], context=ctx)
        return res['res_id']

    def make_term(self):
        # 15 days term, bank transfer (MP05)
        cr, uid = self.cr, self.uid
        pm_ids = self.pm_model.search(cr, uid, [('code', '=', 'MP05')])
        self.assertTrue(pm_ids)
        return self.term_model.create(cr, uid, {
            'name': 'Test 15 gg fatturapa check',
            'fatturapa_pm_id': pm_ids[0],
            'line_ids': [(0, 0, {
                'name': 'Test line',
                'sequence': 10,
                'value': 'balance',
                'days': 15,
                'days2': 0,
            })],
        })

    def set_mismatching_term(self, inv_id):
        # expected due 2015-03-31 vs 2015-06-03 in XML
        self.invoice_model.write(self.cr, self.uid, [inv_id], {
            'payment_term': self.make_term(),
            'date_invoice': '2015-03-16',
            'date_due': False,
        })

    def test_stored_mismatch_recomputed_on_write(self):
        # changing term/dates on a draft invoice recomputes the stored flag
        cr, uid = self.cr, self.uid
        inv_id = self.import_invoice()
        self.set_mismatching_term(inv_id)
        data = self.invoice_model.read(
            cr, uid, [inv_id],
            ['fatturapa_payment_mismatch', 'fatturapa_payment_check'])[0]
        self.assertTrue(data['fatturapa_payment_mismatch'])
        self.assertIn('03/06/2015', data['fatturapa_payment_check'])
        self.invoice_model.write(
            cr, uid, [inv_id], {'date_due': '2015-06-03'})
        data = self.invoice_model.read(
            cr, uid, [inv_id],
            ['fatturapa_payment_mismatch', 'fatturapa_payment_check'])[0]
        self.assertFalse(data['fatturapa_payment_mismatch'])
        self.assertFalse(data['fatturapa_payment_check'])

    def test_search_on_mismatch_finds_invoice(self):
        # the search filter on the stored flag must find the invoice
        cr, uid = self.cr, self.uid
        inv_id = self.import_invoice()
        self.set_mismatching_term(inv_id)
        found = self.invoice_model.search(cr, uid, [
            ('fatturapa_payment_mismatch', '=', True),
            ('id', '=', inv_id)])
        self.assertEqual(found, [inv_id])

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:

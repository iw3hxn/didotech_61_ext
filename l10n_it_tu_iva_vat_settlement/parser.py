# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp.addons.account_vat_period_end_statement.report.vat_period_end_statement import print_vat_period_end_statement as Parser

from openerp.addons.l10n_it_tu_iva.models.common import DATE_KEY

_amounts = Parser._get_tax_codes_amounts
_set_context = Parser.set_context


def _installed(parser):
    # why: the class is shared by the databases of the server, nothing changes where the module is not installed
    return "l10n_it_tu_converted" in parser.pool.get("account.tax.code")._columns


def _get_tax_codes_amounts(self, period_id, tax_code_ids=None, context=None):
    context = dict(context or {})
    if _installed(self):
        context[DATE_KEY] = self.pool.get("account.period").read(self.cr, self.uid, period_id, ["date_start"])["date_start"]
    return _amounts(self, period_id, tax_code_ids, context)


def set_context(self, objects, data, ids, report_type=None):
    """The summary lines read the names from the statement: each one is read again at the date of its periods."""
    if _installed(self) and objects:
        dated = []
        for statement in objects:
            dates = [period.date_start for period in statement.period_ids or statement.e_period_ids]
            context = dict(statement._context or {})
            context[DATE_KEY] = min(dates) if dates else statement.date
            dated.append(statement._table.browse(self.cr, self.uid, statement.id, context=context))
        objects = dated
    return _set_context(self, objects, data, ids, report_type=report_type)


Parser._get_tax_codes_amounts = _get_tax_codes_amounts
Parser.set_context = set_context

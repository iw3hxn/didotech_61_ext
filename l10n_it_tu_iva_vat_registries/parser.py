# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp.addons.l10n_it_vat_registries.models.invoice import Parser

from openerp.addons.l10n_it_tu_iva.models.common import DATE_KEY

_set_context = Parser.set_context


def set_context(self, objects, data, ids, report_type=None):
    """The names of the tax codes are the ones of the first day of the printed periods."""
    # why: a patch, the report service keeps the class it was registered with; the class is shared by the databases
    # of the server, so nothing changes where the module is not installed
    code_obj = self.pool.get("account.tax.code")
    period_ids = (data or {}).get("period_ids")
    if period_ids and "l10n_it_tu_converted" in code_obj._columns:
        periods = self.pool.get("account.period").read(self.cr, self.uid, period_ids, ["date_start"])
        self.context = dict(self.context or {})
        self.context[DATE_KEY] = min(period["date_start"] for period in periods)
    return _set_context(self, objects, data, ids, report_type=report_type)


Parser.set_context = set_context

# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp.osv import orm

from .tu_names import TuNames, tu_name_columns


class AccountTaxCode(TuNames, orm.Model):
    _inherit = "account.tax.code"

    _columns = tu_name_columns()

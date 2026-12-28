# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp.osv import orm

from ..models.common import INVOICE_KEY


class WizardExportFatturapa(orm.TransientModel):
    _inherit = "wizard.export.fatturapa"

    def setDatiRiepilogo(self, cr, uid, invoice, body, context=None):
        """The law reference is the one of the document, not the one the tax has today."""
        # why: the same dictionary, the export writes in it values the next steps read
        context = context or self.pool.get("res.users").context_get(cr, uid)
        context[INVOICE_KEY] = invoice.id
        try:
            return super(WizardExportFatturapa, self).setDatiRiepilogo(cr, uid, invoice, body, context=context)
        finally:
            del context[INVOICE_KEY]

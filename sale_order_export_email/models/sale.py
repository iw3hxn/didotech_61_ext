# -*- encoding: utf-8 -*-
#    Copyright (C) 2022 Didotech srl (<https://www.didotech.com>).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from openerp.osv import orm, fields
from openerp.tools.translate import _

import logging

_logger = logging.getLogger(__name__)
_logger.setLevel(logging.DEBUG)


class sale_order(orm.Model):
    _inherit = "sale.order"

    _columns = {
        'city': fields.related('partner_id', 'address', 'province', type='many2one', relation='res.province',
                               string=_('Provincia'), store=False),
        'region': fields.related('partner_id', 'region', type='many2one', relation='res.region',
                                 string=_('Regione'), store=False),
    }

    def search(self, cr, uid, args, offset=0, limit=0, order=None, context=None, count=False):
        new_args = []

        for arg in args:
            if arg[0] == 'category_ids':
                categories = arg[2].split(',')
                if len(categories) > 1:
                    cat_id = self.pool['res.partner.category'].search(cr, uid, [('name', 'in', categories)])
                    new_args.append([arg[0], 'ilike', cat_id])
                else:
                    new_args.append(arg)
            else:
                new_args.append(arg)
        return super(sale_order, self).search(cr, uid, new_args, offset=offset, limit=limit, order=order,
                                              context=context, count=count)

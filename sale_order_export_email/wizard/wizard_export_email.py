# -*- encoding: utf-8 -*-
#    Copyright (C) 2022 Didotech srl (<https://www.didotech.com>).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from openerp.osv import orm, fields
from openerp.tools import DEFAULT_SERVER_DATE_FORMAT

import datetime
import logging
import csv
from cStringIO import StringIO
import base64

_logger = logging.getLogger(__name__)
_logger.setLevel(logging.DEBUG)


class wizard_download_attachments(orm.TransientModel):
    _name = "wizard.export.email"
    _description = 'Download products attachments'

    _columns = {
        'data': fields.binary("File", readonly=True),
        'name': fields.char('Filename', 32, readonly=True),
        'state': fields.selection((
            ('choose', 'choose'),  # choose
            ('get', 'get'),  # get the file
        )),
    }

    _defaults = {
        'state': lambda *a: 'choose',
    }

    def export_email(self, cr, uid, ids, context={}):

        name = context.get('name', 'SO')
        file_name = '{0}_{1}.csv'.format(name, datetime.datetime.now().strftime(DEFAULT_SERVER_DATE_FORMAT))
        file_data = StringIO()

        order_ids = context.get('active_ids', False)
        orders = self.pool['sale.order'].browse(cr, uid, order_ids, context)

        writer = csv.writer(file_data, delimiter=';')
        writer.writerow(['Nome Cliente', 'Email Generale', 'Email Contatti'])

        for order in orders:
            partner = self.pool['res.partner'].browse(cr, uid, order.partner_id.id, context)
            email = ''
            csv_data = [[partner.name.encode('utf-8'), None, None]]
            for address in partner.address:
                if address.email:
                    email += (',' if email else '') + address.email.encode('utf-8')
            csv_data[0][1] = email
            for idx, contact in enumerate(partner.contact_ids):
                if not csv_data[0][2] and contact.email:
                    csv_data[0][2] = contact.email.encode('utf-8')
                else:
                    if contact.email:
                        csv_data.append(['', '', contact.email.encode('utf-8')])
            writer.writerows(csv_data)

        out = base64.b64encode(file_data.getvalue())

        return self.write(cr, uid, ids, {'state': 'get', 'data': out, 'name': file_name}, context=context)

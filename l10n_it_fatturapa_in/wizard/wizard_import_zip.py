# -*- coding: utf-8 -*-

import logging
import zipfile
from openerp.osv import fields
from openerp.osv import orm
from io import BytesIO
import base64
try:
    from cStringIO import StringIO
except ImportError:
    from StringIO import StringIO

_logger = logging.getLogger(__name__)


class WizardImportZIP(orm.TransientModel):
    _name = "wizard.import.zip"
    _description = "Import FatturaPA"

    _columns = {
        'content_base64': fields.binary("File", required=True),
        'file_name': fields.char('Filename', 32, readonly=False),
        'state': fields.selection((
            ('import', 'import'),  # choose
            ('end', 'end'),  # get the file
        ), string="State"),
    }

    _defaults = {
        'state': 'import',
    }

    def default_get(self, cr, uid, fields, context=None):
        context = context or {}
        res = super(WizardImportZIP, self).default_get(cr, uid, fields, context)
        return res

    def actionCheckEncoding(self, cr, uid, ids, context):
        action = self.browse(cr, uid, ids[0], context)
        attachment_model = self.pool['fatturapa.attachment.in']
        in_memory_zip = BytesIO(action.content_base64.decode('base64'))

        context = self.pool['res.users'].context_get(cr, uid)

        with zipfile.ZipFile(in_memory_zip, "r", zipfile.ZIP_STORED, False) as thezip:
            for zipinfo in thezip.infolist():

                with thezip.open(zipinfo) as thefile:
                    filename = zipinfo.filename.split('/')[-1]
                    if not (filename.endswith('.xml') or filename.endswith('.xml.p7m')):
                        _logger.error("No xml file")
                        continue
                    attachment_ids = attachment_model.search(cr, uid, [('name', '=', filename)], context=context)
                    if attachment_ids:
                        _logger.error("Just exist")
                        continue
                    text = thefile.read()
                    values = {
                        'name': filename,
                        'datas_fname': filename,
                        'datas': base64.b64encode(text),
                    }
                    try:
                        attachment_model.create(cr, uid, values, context)
                    except Exception as e:
                        _logger.error(e)

        return {'type': 'ir.actions.act_window_close'}

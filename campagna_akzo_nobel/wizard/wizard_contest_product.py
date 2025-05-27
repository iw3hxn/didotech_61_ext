# -*- encoding: utf-8 -*-
import logging
import datetime
import decimal_precision as dp
from openerp.osv import orm, fields
_logger = logging.getLogger(__name__)

CATEGORIES_EXCLUDED = '39,66,67,69,70,109,115,134,159,222,289,290,310,312,' \
                      '313,315,326,339,342'
ACZO_CATEGORIES = '255,256,206,316,253,211,213,207,208,209,221,185,218,216,' \
                  '204,203,220,202,153,154,152,219,217,215,186,190,191,196,' \
                  '194,192,200,195,199,193,198,210,212,254,188'

PRODUCT_EXCLUDED_ID = 67913
PRODUCT_INCLUDED_ID = 77327

ACZO_NOBEL_ID = 13193


class WizardGioloContestProduct(orm.TransientModel):

    _name = "wizard.giolo.contest.product"

    _columns = {
        'date_from': fields.date('Dal'),
        'date_to': fields.date('Al'),
        'partner_id': fields.many2one('res.partner', 'Cliente'),
        'lines': fields.one2many('wizard.giolo.contest.product.lines',
                                 'wizard_id',
                                 'Products')
    }

    _defaults = {
        'date_to': fields.date.context_today,
        'date_from': fields.date.context_today,
        'partner_id': None,
    }

    def view_init(self, cr, uid, fields, context=None):
        """
        This function checks for precondition before wizard executes
        @param self: The object pointer
        @param cr: the current row, from the database cursor,
        @param uid: the current user’s ID for security checks,
        @param fields: List of fields for default value
        @param context: A standard dictionary for contextual values
        """
        return {
                'value': {
                    'lines': list()
                    }
        }

    def onchange_partner_id(self, cr, uid, ids, partner_id, context=None):
        return {'value': {'lines': list()}}

    def onchange_date_to(self, cr, uid, ids, date_to, context=None):
        return {'value': {'lines': list()}}

    def onchange_date_from(self, cr, uid, ids, date_from, context=None):
        return {'value': {'lines': list()}}

    def action_get(self, cr, uid, ids, context=None):
        if not ids:
            return False

        date_from = context.get('date_from', fields.date.context_today)
        date_to = context.get('date_to', fields.date.context_today)
        partner_id = context.get('partner_id')

        partner = self.pool['res.partner'].browse(cr, uid, [partner_id],
                                                  context=context)[0]
        partner_name = partner.name

        wizard_data = self.browse(cr, uid, ids, context=context)[0]
        if not wizard_data:
            return False

        wizard_id = wizard_data.id
        wizard_data.write({
            'date_from': date_from,
            'date_to': date_to,
            'partner_id': partner_id,
        })

        if (wizard_data.date_to == date_to) and (
                wizard_data.date_from == date_from) \
                and wizard_data.partner_id.id == partner_id:
            lines_ids = self.pool['wizard.giolo.contest.product.lines'].search(
                cr, uid, [('wizard_id', '=', wizard_data.id)], context=context)
            if lines_ids:
                cr.execute("delete from wizard_giolo_contest_product_lines")
        #
        #
        # prodotti che sono stati fatturati nel periodo per cliente
        # e compresi in tutte le categorie non escluse
        # e il prodotto diverso da quello escluso

        query = """
            SELECT pt.name, il.quantity, il.price_subtotal 
            FROM public.account_invoice_line as il inner join 
            account_invoice as ai 
            on il.invoice_id = ai.id
            inner join product_template as pt on
            il.product_id = pt.id
            inner join product_product as pp on 
            pt.id = pp.product_tmpl_id
            where 
            ai.date_invoice >= '{date_from}'
            and ai.date_invoice <= '{date_to}'
            and il.partner_id = {partner}
            and pt.id = {prodotto_incluso}  
            
            UNION
                   
            SELECT pt.name, il.quantity, il.price_subtotal 
            FROM public.account_invoice_line as il inner join 
            account_invoice as ai 
            on il.invoice_id = ai.id
            inner join product_template as pt on
            il.product_id = pt.id
            inner join product_product as pp on 
            pt.id = pp.product_tmpl_id
            where 
            ai.date_invoice >= '{date_from}'
            and ai.date_invoice <= '{date_to}'
            and il.partner_id = {partner}
            and pt.id <> {prodotto_escluso}  
            and pt.categ_id in (
                {categorie_aczo}
            )
      
        """.format(
            date_from=date_from,
            date_to=date_to,
            partner=partner_id,
            prodotto_escluso=PRODUCT_EXCLUDED_ID,
            prodotto_incluso=PRODUCT_INCLUDED_ID,
            categorie_aczo=ACZO_CATEGORIES,
        )
        # _logger.info(query)
        cr.execute(query)
        line_value = []
        for row in cr.dictfetchall():
            vals = {
                'wizard_id': wizard_id,
                # 'date_real': real_date,
                'customer': partner_name,
                'product': row['name'],
                'quantity': row['quantity'],
                'price_subtotal': row['price_subtotal'],
            }
            ln = self.pool['wizard.giolo.contest.product.lines'].create(cr, uid, vals)
            line_value.append(ln)

        return {
            'value': {'lines': line_value},
        }


class WizardGioloContestProductLines(orm.TransientModel):
    _name = "wizard.giolo.contest.product.lines"

    _columns = {
        'wizard_id': fields.many2one('wizard.giolo.contest.product',
                                              'Search'),
        # 'date_real': fields.date(string="Data"),
        'customer': fields.char(string='Cliente'),
        'product':  fields.char(string='Prodotto'),
        'quantity': fields.float(string='Quantità', digits_compute=dp.get_precision(
                                       'Product UoS')),
        'price_subtotal': fields.float(
            string='Imponibile',
            digits_compute=dp.get_precision('Product UoS')),
    }


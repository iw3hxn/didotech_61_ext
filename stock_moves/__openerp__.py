# -*- encoding: utf-8 -*-
##############################################################################
#
#    ServerPLM, Open Source Product Lifcycle Management System    
#    Copyright (C) 2016-2017 TechSpell srl (<http://techspell.eu>). All Rights Reserved
#
#    Created on: 2022-08-27
#    Author : Fabio Colognesi
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
#    THERE IS NO WARRANTY FOR THE PROGRAM, TO THE EXTENT PERMITTED BY 
#    APPLICABLE LAW. EXCEPT WHEN OTHERWISE STATED IN WRITING 
#    THE COPYRIGHT HOLDERS AND/OR OTHER PARTIES PROVIDE THE PROGRAM 
#    “AS IS” WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESSED OR IMPLIED, 
#    INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF 
#    MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE. 
#    THE ENTIRE RISK AS TO THE QUALITY AND PERFORMANCE OF THE 
#    PROGRAM IS WITH YOU. SHOULD THE PROGRAM PROVE DEFECTIVE, 
#    YOU ASSUME THE COST OF ALL NECESSARY SERVICING, REPAIR OR CORRECTION.
#    
#    IN NO EVENT UNLESS REQUIRED BY APPLICABLE LAW OR AGREED TO IN 
#    WRITING WILL ANY COPYRIGHT HOLDER, OR ANY OTHER PARTY WHO MODIFIES 
#    AND/OR CONVEYS THE PROGRAM AS PERMITTED ABOVE, BE LIABLE TO YOU FOR 
#    DAMAGES, INCLUDING ANY GENERAL, SPECIAL, INCIDENTAL OR CONSEQUENTIAL
#    DAMAGES ARISING OUT OF THE USE OR INABILITY TO USE THE PROGRAM 
#    (INCLUDING BUT NOT LIMITED TO LOSS OF DATA OR DATA BEING RENDERED 
#    INACCURATE OR LOSSES SUSTAINED BY YOU OR THIRD PARTIES OR A FAILURE
#    OF THE PROGRAM TO OPERATE WITH ANY OTHER PROGRAMS), EVEN IF SUCH 
#    HOLDER OR OTHER PARTY HAS BEEN ADVISED OF THE POSSIBILITY OF SUCH 
#    DAMAGES.
#
#    See the GNU General Public License for more details.
#    You should have received a copy of the GNU General Public License
#    along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
##############################################################################

{
    'name': 'Stock Evaluation Views',
    'version': '2.0',
    "category" : "Warehouse Management",
    'description': """
This module allows to manage materialized views to be queried from external sustems.
====================================================================================
    """,
    'author': 'Didotech srl',
    'depends': ['stock'],
    'images': [],
    'update_xml': [
        'data/scheduled_action.xml',
        ],
    'demo_xml': [],
    'test': [],
    'installable': True,
    'auto_install': False,
}
# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:

# -*- encoding: utf-8 -*-
#    Copyright (C) 2022 Didotech srl (<https://www.didotech.com>).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

{
    "name": "Sales order Export Partner Email ",
    "description": """
    Module to export emails as csv file also adds new filters specifically: city, region and category
        """,
    "version": "6.1.1.2.2",
    "author": "Didotech SRL",
    "website": "https://www.didotech.com",
    "category": "Sales",
    "depends": [
        'base',
        'sale',
    ],
    "init": [],
    "demo": [],
    "data": [
        'views/sale_view.xml',
        'wizard/wizard_export_email.xml',
    ],
    "installable": True,
    'active': False
}

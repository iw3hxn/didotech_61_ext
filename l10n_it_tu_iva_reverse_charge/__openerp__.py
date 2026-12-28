# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
{
    "name": "TU IVA - Reverse charge self-invoices",
    "version": "6.1.1.0.0",
    "category": "Localization/Italy",
    "summary": "The self-invoice of a purchase made before the switch keeps the 2026 articles",
    "author": "EsseTech by DueEsseTi",
    "website": "https://www.dueesseti.it",
    "license": "LGPL-3",
    "description": """The self-invoice cites the articles of its purchase: a purchase of December booked in January,
or a credit note that keeps the texts of an earlier purchase, gives a self-invoice with the 2026 articles.""",
    "depends": ["l10n_it_tu_iva", "l10n_it_invoice_intra_cee"],
    "data": [],
    "installable": True,
    "auto_install": True,
}

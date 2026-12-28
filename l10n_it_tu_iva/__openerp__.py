# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
{
    "name": "Italian Localization - TU IVA (D.Lgs. 10/2026)",
    "version": "6.1.1.0.0",
    "category": "Localization/Italy",
    "summary": "Law references of the taxes from DPR 633/72 to the TU IVA, by document date",
    "author": "EsseTech by DueEsseTi",
    "website": "https://www.dueesseti.it",
    "license": "LGPL-3",
    "description": """
From 01/01/2027 the invoices must cite the articles of the D.Lgs. 10/2026 (Testo unico IVA).

* concordance between the old articles and the new ones, read from the law;
* wizard that proposes name and law reference of every tax and tax code, with what must be checked by hand;
* two texts per tax, until and from the switch date: the one of the document date is used;
* texts fixed on the document at confirmation: an XML of 2026 exported again keeps the 2026 articles;
* credit notes and operations made before the switch;
* check of the references before confirming, in the first months.
""",
    "depends": ["account", "l10n_it_ade", "l10n_it_account", "l10n_it_fatturapa_out"],
    "data": [
        "security/ir.model.access.csv",
        "security/ir_rule.xml",
        "data/l10n_it_tu.concordance.csv",
        "data/l10n_it_tu.nature.default.csv",
        "data/ir_cron.xml",
        "views/concordance_view.xml",
        "views/account_tax_view.xml",
        "views/account_invoice_view.xml",
        "views/res_company_view.xml",
        "views/check_view.xml",
        "views/convert_view.xml",
    ],
    "installable": True,
    "auto_install": False,
}

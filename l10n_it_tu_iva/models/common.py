# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from datetime import datetime

import pytz

ROME = pytz.timezone("Europe/Rome")
# context keys
DATE_KEY = "l10n_it_tu_date"  # texts of the taxes valid at this date
INVOICE_KEY = "l10n_it_tu_invoice_id"  # law references of this document
SYNC_KEY = "l10n_it_tu_sync"  # the write carries the values of today, it is not an edit by hand


def today():
    """Calendar day in Rome, as an ORM date string."""
    return datetime.now(ROME).strftime("%Y-%m-%d")


def date_it(value):
    """dd/mm/yyyy, the format of the user messages."""
    return "/".join(reversed(value[:10].split("-"))) if value else ""


def unique(items):
    out = []
    for item in items:
        if item not in out:
            out.append(item)
    return out

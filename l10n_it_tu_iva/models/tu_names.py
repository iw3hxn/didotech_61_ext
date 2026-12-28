# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from openerp import SUPERUSER_ID
from openerp.osv import fields

from . import common
from .common import DATE_KEY, INVOICE_KEY, SYNC_KEY

TU_FIELDS = ("l10n_it_tu_name_before", "l10n_it_tu_name_after", "l10n_it_tu_converted")


def tu_name_columns():
    return {
        "l10n_it_tu_converted": fields.boolean("Converted to TU IVA", readonly=True),
        "l10n_it_tu_name_before": fields.char("Name until the switch", size=64, translate=True),
        "l10n_it_tu_name_after": fields.char("Name from the switch", size=64, translate=True),
        "l10n_it_tu_log": fields.text("Conversion log", readonly=True),
    }


class TuNames(object):
    """Two names, until and from the switch date, for taxes and tax codes; ``name`` holds the one valid today.

    A plain class put before ``orm.Model``: the ORM of 6.1 keeps it in the method resolution order of the model.
    """

    _tu_dated_fields = ("name",)

    # ------------------------------------------------------------------ service
    def _tu_langs(self, cr):
        """Installed languages; ``en_US`` first, because it is the source every other language falls back to."""
        cr.execute("SELECT code FROM res_lang WHERE active AND code != 'en_US' ORDER BY code")
        return ["en_US"] + [code for (code,) in cr.fetchall()]

    def _tu_raw(self, cr, ids, names, lang=None):
        """Stored values, without the texts of a date."""
        if not ids:
            return []
        return super(TuNames, self).read(cr, SUPERUSER_ID, list(ids), names, {"lang": lang or "en_US"})

    def _tu_switches(self, cr):
        cr.execute("SELECT id, l10n_it_tu_switch_date FROM res_company")
        return dict(cr.fetchall())

    def _tu_names(self, cr, ids, on_date, lang):
        """``{id: name}`` of the converted records at the date, in one language."""
        switches = self._tu_switches(cr)
        res = {}
        for row in self._tu_raw(cr, ids, ["name", "company_id"] + list(TU_FIELDS), lang):
            if row["l10n_it_tu_converted"]:
                switch = switches.get(row["company_id"] and row["company_id"][0])
                switched = bool(switch) and on_date >= switch
                res[row["id"]] = (switched and row["l10n_it_tu_name_after"]) or row["l10n_it_tu_name_before"] or row["name"]
        return res

    def _tu_context_texts(self, cr, ids, context):
        """``{id: {field: value}}`` to put over the stored values for the date asked in the context."""
        if not context.get(DATE_KEY):
            return {}
        names = self._tu_names(cr, ids, context[DATE_KEY], context.get("lang"))
        return dict((record_id, {"name": name}) for record_id, name in names.items())

    # ------------------------------------------------------------------ sync
    def _tu_today_values(self, cr, ids, today, lang):
        return dict((record_id, {"name": name}) for record_id, name in self._tu_names(cr, ids, today, lang).items())

    def _tu_sync(self, cr, ids):
        """Rewrite the stored texts, in every language, with the ones valid today."""
        today = common.today()
        for lang in self._tu_langs(cr):
            values = self._tu_today_values(cr, ids, today, lang)
            for row in self._tu_raw(cr, values.keys(), list(self._tu_dated_fields), lang):
                vals = dict((key, value) for key, value in values[row["id"]].items() if (value or False) != (row[key] or False))
                if vals:
                    self.write(cr, SUPERUSER_ID, [row["id"]], vals, {"lang": lang, SYNC_KEY: True})

    def _tu_sync_companies(self, cr, company_ids=None):
        domain = [("l10n_it_tu_converted", "=", True)]
        if company_ids:
            domain.append(("company_id", "in", company_ids))
        self._tu_sync(cr, self.search(cr, SUPERUSER_ID, domain, context={"active_test": False}))

    # ------------------------------------------------------------------ ORM
    def read(self, cr, user, ids, fields=None, context=None, load="_classic_read"):
        res = super(TuNames, self).read(cr, user, ids, fields, context, load)
        if not res or not context or not (context.get(DATE_KEY) or context.get(INVOICE_KEY)):
            return res
        if fields and not set(fields) & set(self._tu_dated_fields):
            return res
        rows = res if isinstance(res, list) else [res]
        texts = self._tu_context_texts(cr, [row["id"] for row in rows], context)
        for row in rows:
            for key, value in texts.get(row["id"], {}).items():
                if key in row:
                    row[key] = value or False
        return res

    def write(self, cr, uid, ids, vals, context=None):
        if uid == SUPERUSER_ID and (context or {}).get(SYNC_KEY):
            return super(TuNames, self).write(cr, uid, ids, vals, context)
        if isinstance(ids, (int, long)):
            ids = [ids]
        if "name" in vals:
            # why: the name of a converted record is the one of today, the sync rewrites it: an edit goes to the
            # field valid today, or it would be lost overnight
            rows = [row for row in self._tu_raw(cr, ids, ["company_id", "l10n_it_tu_converted"]) if row["l10n_it_tu_converted"]]
            if rows:
                switches, today = self._tu_switches(cr), common.today()
                converted = [row["id"] for row in rows]
                others = [record_id for record_id in ids if record_id not in converted]
                if others:
                    self.write(cr, uid, others, vals, context)
                for row in rows:
                    switch = switches.get(row["company_id"] and row["company_id"][0])
                    field = "l10n_it_tu_name_after" if switch and today >= switch else "l10n_it_tu_name_before"
                    routed = dict(vals)
                    routed[field] = routed.pop("name")
                    self.write(cr, uid, [row["id"]], routed, context)
                return True
        res = super(TuNames, self).write(cr, uid, ids, vals, context)
        if set(TU_FIELDS) & set(vals):
            self._tu_sync(cr, ids)
        return res

    def copy_data(self, cr, uid, record_id, default=None, context=None):
        # why: a copy is a new record, its conversion is decided again
        default = dict(default or {}, l10n_it_tu_converted=False, l10n_it_tu_name_before=False, l10n_it_tu_name_after=False, l10n_it_tu_log=False)
        return super(TuNames, self).copy_data(cr, uid, record_id, default, context)

    def copy_translations(self, cr, uid, old_id, new_id, context=None):
        res = super(TuNames, self).copy_translations(cr, uid, old_id, new_id, context=context)
        cr.execute(
            "DELETE FROM ir_translation WHERE res_id = %s AND type = 'model' AND name IN %s",
            (new_id, tuple("%s,%s" % (self._name, field) for field in TU_FIELDS[:2])),
        )
        return res

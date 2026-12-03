from datetime import timedelta

from odoo import api, fields, models

KEEP_DAYS = 180


class AiVisit(models.Model):
    _name = "mrj.ai.visit"
    _description = "Visits by AI bots and from AI assistants, per page per day"
    _order = "day desc, hits desc"
    _rec_name = "path"

    website_id = fields.Many2one("website", required=True, ondelete="cascade", index=True, readonly=True)
    bot_id = fields.Many2one("mrj.ai.bot", "Bot or assistant", required=True, ondelete="cascade", index=True,
                             readonly=True)
    kind = fields.Selection(related="bot_id.kind", store=True, string="Type")
    company = fields.Char(related="bot_id.company")
    path = fields.Char("Page", required=True, readonly=True)
    day = fields.Date(required=True, readonly=True, index=True)
    hits = fields.Integer("Requests", readonly=True, default=1)
    last_status = fields.Integer("Status", readonly=True, aggregator=False,
                                 help="The HTTP status the site answered with: 200 is a page, 404 does not exist.")
    last_seen = fields.Datetime(readonly=True, aggregator="max")

    def init(self):
        # ON CONFLICT in _mrj_record needs this: one row per site, bot, page and day.
        self.env.cr.execute("""CREATE UNIQUE INDEX IF NOT EXISTS mrj_ai_visit_key
                               ON mrj_ai_visit (website_id, bot_id, path, day)""")

    @api.model
    def _mrj_record(self, website_id, bot_id, path, status):
        kind = self.env["mrj.ai.bot"].browse(bot_id).kind
        self.env.cr.execute("""
            INSERT INTO mrj_ai_visit (website_id, bot_id, kind, path, day, hits, last_status, last_seen,
                                      create_uid, write_uid, create_date, write_date)
            VALUES (%s, %s, %s, %s, (now() at time zone 'utc')::date, 1, %s, now() at time zone 'utc',
                    %s, %s, now() at time zone 'utc', now() at time zone 'utc')
            ON CONFLICT (website_id, bot_id, path, day) DO UPDATE
               SET hits = mrj_ai_visit.hits + 1,
                   last_status = EXCLUDED.last_status,
                   last_seen = EXCLUDED.last_seen,
                   write_date = EXCLUDED.write_date
        """, (website_id, bot_id, kind, path, status, self.env.uid, self.env.uid))

    @api.model
    def _mrj_purge(self):
        self.search([("day", "<", fields.Date.today() - timedelta(days=KEEP_DAYS))]).unlink()

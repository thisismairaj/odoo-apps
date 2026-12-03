from odoo import fields, models


class Website(models.Model):
    _inherit = "website"

    mrj_ai_enabled = fields.Boolean("AI crawler monitor", default=True)
    mrj_ai_blocked_bot_ids = fields.Many2many(
        "mrj.ai.bot", "mrj_ai_bot_blocked_rel", "website_id", "bot_id", string="Blocked AI bots",
        domain=[("robots_token", "!=", False)],
        help="Each bot listed here gets its own 'Disallow: /' rule in robots.txt. Well-behaved bots stop "
             "reading the site; robots.txt is a request, not a lock.")

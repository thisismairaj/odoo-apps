from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    mrj_ai_enabled = fields.Boolean(related="website_id.mrj_ai_enabled", readonly=False)
    mrj_ai_blocked_bot_ids = fields.Many2many(related="website_id.mrj_ai_blocked_bot_ids", readonly=False)

    def action_mrj_ai_open(self):
        action = self.env["ir.actions.act_window"]._for_xml_id("mrj_website_ai_crawlers.ai_visit_action")
        action["domain"] = [("website_id", "=", self.website_id.id)]
        return action

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    mrj_404_enabled = fields.Boolean(related="website_id.mrj_404_enabled", readonly=False)
    mrj_404_ignore = fields.Text(related="website_id.mrj_404_ignore", readonly=False)

    def action_mrj_404_open(self):
        action = self.env["ir.actions.act_window"]._for_xml_id("mrj_website_404_monitor.website_404_action")
        action["domain"] = [("website_id", "=", self.website_id.id)]
        return action

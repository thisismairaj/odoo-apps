from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    mrj_wa_enabled = fields.Boolean(related="website_id.mrj_wa_enabled", readonly=False)
    mrj_wa_message = fields.Char(related="website_id.mrj_wa_message", readonly=False)
    mrj_wa_product_message = fields.Char(related="website_id.mrj_wa_product_message", readonly=False)
    mrj_wa_label = fields.Char(related="website_id.mrj_wa_label", readonly=False)
    mrj_wa_position = fields.Selection(related="website_id.mrj_wa_position", readonly=False)

    def action_mrj_wa_agents(self):
        return {
            "type": "ir.actions.act_window", "name": "WhatsApp agents", "res_model": "mrj.whatsapp.agent",
            "view_mode": "list,form", "domain": [("website_id", "=", self.website_id.id)],
            "context": {"default_website_id": self.website_id.id},
        }

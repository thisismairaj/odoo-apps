from odoo import fields, models


class Website(models.Model):
    _inherit = "website"

    mrj_wa_enabled = fields.Boolean("WhatsApp chat button")
    mrj_wa_message = fields.Char(
        "Pre-filled message", translate=True, default="Hello, I have a question about {page}",
        help="Text placed in the visitor's WhatsApp. {page} is replaced by the page title, {url} by the page address.",
    )
    mrj_wa_product_message = fields.Char(
        "Message on product pages", translate=True, default="Hello, I'm interested in {product}: {url}",
        help="Used on shop product pages. {product} is the product name, {url} the page address.",
    )
    mrj_wa_label = fields.Char("Button text", translate=True, help="Optional text next to the icon, e.g. 'Chat with us'. Leave empty for the icon only.")
    mrj_wa_position = fields.Selection([("right", "Bottom right"), ("left", "Bottom left")], "Position", default="right")
    mrj_wa_agent_ids = fields.One2many("mrj.whatsapp.agent", "website_id", "WhatsApp agents")

    def write(self, vals):
        if any(key.startswith("mrj_wa_") for key in vals):
            from .whatsapp import clear_page_cache
            clear_page_cache(self.env)
        return super().write(vals)

    def _mrj_wa_agents_data(self):
        self.ensure_one()
        from .whatsapp import clean_phone
        return [{"id": a.id, "name": a.name, "phone": clean_phone(a.phone)} for a in self.sudo().mrj_wa_agent_ids.filtered("active")]

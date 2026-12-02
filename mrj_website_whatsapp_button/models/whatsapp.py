import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


def current_website(env):
    """Odoo 20 exposes env.website; 18 and 19 use website.get_current_website()."""
    website = getattr(env, "website", None)
    if website is None:
        website = env["website"].get_current_website()
    # In the backend of Odoo 20 env.website can be empty: fall back to the first website.
    return website or env["website"].search([], order="sequence, id", limit=1)


def clear_page_cache(env):
    """Public pages can be served from a cache; clear it so the button change shows at once."""
    transaction = getattr(env, "transaction", None)
    if transaction is not None and hasattr(transaction, "invalidate_ormcache"):
        transaction.invalidate_ormcache("templates")
    else:
        env.registry.clear_cache("templates")


def clean_phone(value):
    """Keep digits only: wa.me wants the full international number without +, spaces or dashes."""
    return re.sub(r"\D", "", value or "")


class WhatsappAgent(models.Model):
    _name = "mrj.whatsapp.agent"
    _description = "WhatsApp chat button: agent"
    _order = "sequence, id"

    name = fields.Char("Label", required=True, help="Shown to visitors when there is more than one agent, e.g. Sales or Support.")
    phone = fields.Char("WhatsApp number", required=True, help="International format with country code, e.g. +92 300 1234567.")
    website_id = fields.Many2one("website", required=True, ondelete="cascade", default=lambda self: current_website(self.env))
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    click_count = fields.Integer("Clicks", compute="_compute_click_count")

    @api.model_create_multi
    def create(self, vals_list):
        clear_page_cache(self.env)
        return super().create(vals_list)

    def write(self, vals):
        clear_page_cache(self.env)
        return super().write(vals)

    def unlink(self):
        clear_page_cache(self.env)
        return super().unlink()

    @api.constrains("phone")
    def _check_phone(self):
        for agent in self:
            if not 8 <= len(clean_phone(agent.phone)) <= 15:
                raise ValidationError(_("The WhatsApp number needs the country code and 8 to 15 digits, e.g. +92 300 1234567."))

    def _compute_click_count(self):
        counts = dict(self.env["mrj.whatsapp.click"]._read_group([("agent_id", "in", self.ids)], ["agent_id"], ["__count"]))
        for agent in self:
            agent.click_count = counts.get(agent, 0)


class WhatsappClick(models.Model):
    _name = "mrj.whatsapp.click"
    _description = "WhatsApp chat button: click"
    _order = "id desc"

    website_id = fields.Many2one("website", ondelete="cascade", index=True)
    agent_id = fields.Many2one("mrj.whatsapp.agent", ondelete="set null", index=True)
    page = fields.Char("Page", help="The path of the page where the button was clicked.")
    product = fields.Char("Product", help="The product name, when the click came from a product page.")

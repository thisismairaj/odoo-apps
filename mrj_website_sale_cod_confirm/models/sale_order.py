import re
import secrets
from datetime import timedelta
from urllib.parse import quote

from odoo import fields, models

STATES = [
    ("pending", "Waiting for the customer"),
    ("confirmed", "Confirmed"),
    ("declined", "Declined by the customer"),
]


class SaleOrder(models.Model):
    _inherit = "sale.order"

    mrj_cod_state = fields.Selection(STATES, "COD confirmation", copy=False, index=True, tracking=True)
    mrj_cod_token = fields.Char(copy=False, index=True, groups="base.group_system")
    mrj_cod_provider_id = fields.Many2one("payment.provider", "COD payment method", copy=False)
    mrj_cod_requested_at = fields.Datetime("Confirmation asked on", copy=False, readonly=True)
    mrj_cod_answered_at = fields.Datetime("Answered on", copy=False, readonly=True)
    mrj_cod_answered_via = fields.Selection(
        [("link", "Link"), ("team", "Your team (phone or WhatsApp)")], "Answered via", copy=False, readonly=True
    )
    mrj_cod_reminded = fields.Boolean(copy=False, readonly=True)

    # ------------------------------------------------------------------ helpers

    def _mrj_cod_url(self):
        self.ensure_one()
        return f"{self.get_base_url()}/cod/{self.sudo().mrj_cod_token}"

    def _mrj_cod_whatsapp_url(self):
        """wa.me link with a ready-made "CONFIRM <order>" message, or "" when no number is set."""
        self.ensure_one()
        digits = re.sub(r"\D", "", self.mrj_cod_provider_id.mrj_cod_whatsapp or "")
        if not digits:
            return ""
        text = self.env._("CONFIRM %(order)s", order=self.name)
        return f"https://wa.me/{digits}?text={quote(text)}"

    def _mrj_cod_send(self, template_xmlid):
        template = self.env.ref(template_xmlid, raise_if_not_found=False)
        for order in self.filtered("partner_id.email"):
            if template:
                template.sudo().send_mail(order.id)

    # ------------------------------------------------------------------ flow

    def _mrj_cod_request(self, provider):
        """Ask the customer to confirm. Called when a cash on delivery payment is placed."""
        for order in self:
            order.sudo().write({
                "mrj_cod_state": "pending",
                "mrj_cod_token": secrets.token_urlsafe(24),
                "mrj_cod_provider_id": provider.id,
                "mrj_cod_requested_at": fields.Datetime.now(),
                "mrj_cod_answered_at": False,
                "mrj_cod_answered_via": False,
                "mrj_cod_reminded": False,
            })
        self._mrj_cod_send("mrj_website_sale_cod_confirm.mail_template_cod_request")

    def _mrj_cod_answer(self, confirm, via="link"):
        """Record the customer's answer. Returns False when the order was not waiting."""
        self.ensure_one()
        order = self.sudo()
        if order.mrj_cod_state != "pending":
            return False
        order.write({
            "mrj_cod_state": "confirmed" if confirm else "declined",
            "mrj_cod_answered_at": fields.Datetime.now(),
            "mrj_cod_answered_via": via,
        })
        if confirm:
            body = self.env._("The customer confirmed this cash on delivery order. It can ship.")
        else:
            body = self.env._("The customer declined this cash on delivery order. Do not ship it.")
        order.message_post(body=body)
        if not confirm and order.user_id:
            order.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=order.user_id.id,
                summary=self.env._("Customer declined the COD order: cancel it or call them"),
            )
        return True

    def action_mrj_cod_confirm(self):
        """Button for the team, after the customer confirmed by phone or WhatsApp."""
        for order in self:
            order._mrj_cod_answer(True, via="team")
        return True

    def action_mrj_cod_resend(self):
        pending = self.filtered(lambda o: o.mrj_cod_state == "pending")
        pending._mrj_cod_send("mrj_website_sale_cod_confirm.mail_template_cod_request")
        for order in pending:
            order.message_post(body=self.env._("Confirmation email sent again to %(email)s.", email=order.partner_id.email or "-"))
        return True

    def _mrj_cod_send_reminders(self):
        """Cron: one reminder per order once the provider's waiting time has passed."""
        now = fields.Datetime.now()
        orders = self.sudo().search([
            ("mrj_cod_state", "=", "pending"),
            ("mrj_cod_reminded", "=", False),
            ("mrj_cod_provider_id.mrj_cod_reminder_hours", ">", 0),
        ])
        due = orders.filtered(
            lambda o: o.mrj_cod_requested_at
            and o.mrj_cod_requested_at <= now - timedelta(hours=o.mrj_cod_provider_id.mrj_cod_reminder_hours)
        )
        due._mrj_cod_send("mrj_website_sale_cod_confirm.mail_template_cod_reminder")
        due.write({"mrj_cod_reminded": True})
        return len(due)

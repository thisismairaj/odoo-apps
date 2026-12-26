from odoo import fields, models


class PaymentProvider(models.Model):
    _inherit = "payment.provider"

    mrj_cod_confirm = fields.Boolean(
        "Ask customers to confirm",
        help="Orders paid with this method wait for the customer to confirm them (email link, thank-you page "
        "or WhatsApp) before they ship. Use it on your Cash on Delivery method.",
    )
    mrj_cod_whatsapp = fields.Char(
        "WhatsApp number",
        help="Your shop's WhatsApp number with the country code, for example +923001234567. Customers can "
        "confirm by sending you a ready-made message. Leave empty to hide the WhatsApp option.",
    )
    mrj_cod_hold_delivery = fields.Boolean(
        "Hold the delivery until confirmed",
        default=True,
        help="Nobody can validate the delivery of an order that is still waiting for the customer.",
    )
    mrj_cod_reminder_hours = fields.Integer(
        "Send a reminder after (hours)",
        default=24,
        help="One reminder email if the customer has not answered after this many hours. 0 turns it off.",
    )

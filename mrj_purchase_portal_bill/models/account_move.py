from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    mrj_portal_upload = fields.Boolean("Uploaded by vendor", copy=False, readonly=True, index=True,
                                       help="The vendor uploaded this bill on the purchase order portal page.")
    mrj_portal_order_id = fields.Many2one("purchase.order", "Uploaded on order", copy=False, readonly=True, index=True)

    def mrj_portal_status(self):
        """A short status the vendor may see for a bill they uploaded."""
        self.ensure_one()
        if self.state == "cancel":
            return "Rejected"
        if self.state == "draft":
            return "Received, being checked"
        if self.payment_state in ("paid", "in_payment", "reversed"):
            return "Paid"
        if self.payment_state == "partial":
            return "Partly paid"
        return "Approved"

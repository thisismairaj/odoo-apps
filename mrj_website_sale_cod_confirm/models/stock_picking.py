from odoo import models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def button_validate(self):
        held = self.filtered(
            lambda p: p.picking_type_code == "outgoing"
            and p.sale_id.mrj_cod_state == "pending"
            and p.sale_id.mrj_cod_provider_id.mrj_cod_hold_delivery
        )
        if held:
            raise UserError(self.env._(
                "%(orders)s: the customer has not confirmed this cash on delivery order yet. Wait for the "
                "confirmation, or click Confirmed by phone on the order after you have spoken to them.",
                orders=", ".join(held.sale_id.mapped("name")),
            ))
        return super().button_validate()

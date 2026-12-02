from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _mrj_add_cart_tracking(self, result):
        """Fill the tracking info Odoo leaves empty without Google Analytics (only for added quantities)."""
        if (self and self.website_id and not result.get("tracking_info") and result.get("line_id")
                and (result.get("added_qty") or 0) > 0 and self.website_id._mrj_pixels_need_tracking_data()):
            line_id = result["line_id"]
            result["tracking_info"] = self._get_cart_lines_tracking_info([line_id], {line_id: result["added_qty"]})
        return result

    def _cart_add(self, product_id, quantity=1.0, *, uom_id=None, **kwargs):
        return self._mrj_add_cart_tracking(super()._cart_add(product_id, quantity, uom_id=uom_id, **kwargs))

    def _cart_update_line_quantity(self, line_id, quantity, **kwargs):
        return self._mrj_add_cart_tracking(super()._cart_update_line_quantity(line_id, quantity, **kwargs))

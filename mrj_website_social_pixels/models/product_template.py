from odoo import models
from odoo.http import request


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _get_combination_info(self, combination=False, product_id=False, add_qty=1.0,
                              parent_combination=False, only_template=False):
        info = super()._get_combination_info(
            combination=combination, product_id=product_id, add_qty=add_qty,
            parent_combination=parent_combination, only_template=only_template,
        )
        website = request and getattr(request, "website", None)
        if (website and "product_tracking_info" not in info and "currency" in info
                and website._mrj_pixels_need_tracking_data()):
            product = self.env["product.product"].browse(info["product_id"]) if info.get("product_id") else False
            info["product_tracking_info"] = self._get_google_analytics_data(product, info)
        return info

from odoo import models
from odoo.http import request


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _get_combination_info(self, combination=False, product_id=False, add_qty=1.0, uom_id=False,
                              only_template=False, pricelist=None, fiscal_position=None):
        info = super()._get_combination_info(
            combination=combination, product_id=product_id, add_qty=add_qty, uom_id=uom_id,
            only_template=only_template, pricelist=pricelist, fiscal_position=fiscal_position,
        )
        website = request and getattr(request, "website", None)
        if (website and "product_tracking_info" not in info and "price" in info and "currency" in info
                and website._mrj_pixels_need_tracking_data()):
            product = self.env["product.product"].browse(info.get("product_id")) if info.get("product_id") else self
            info["product_tracking_info"] = self._get_google_analytics_data(product, info)
            info["currency_name"] = info["currency"].name
        return info

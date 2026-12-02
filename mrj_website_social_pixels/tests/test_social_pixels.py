from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestSocialPixels(HttpCase):
    def test_meta_only_when_configured(self):
        website = self.env["website"].search([], order="sequence, id", limit=1)
        website.write({"mrj_snap_pixel_id": False, "mrj_tiktok_pixel_id": False})
        self.assertNotIn("mrj-social-pixels", self.url_open("/shop").text)
        website.write({"mrj_snap_pixel_id": "1a2b3c4d-1111-2222-3333-444455556666", "mrj_tiktok_pixel_id": "C1ABCDEF2GHIJ3KL4MNO"})
        html = self.url_open("/shop").text
        self.assertIn('name="mrj-social-pixels"', html)
        self.assertIn('data-snap="1a2b3c4d-1111-2222-3333-444455556666"', html)
        self.assertIn('data-tiktok="C1ABCDEF2GHIJ3KL4MNO"', html)

    def test_rejects_unsafe_ids(self):
        website = self.env["website"].search([], order="sequence, id", limit=1)
        with self.assertRaises(ValidationError):
            website.mrj_tiktok_pixel_id = "abc'); alert(1); //"

    def test_purchase_and_cart_tracking_without_google_analytics(self):
        website = self.env["website"].search([], order="sequence, id", limit=1)
        website.write({"mrj_tiktok_pixel_id": "C1ABCDEF2GHIJ3KL4MNO", "google_analytics_key": False})
        product = self.env["product.product"].create({"name": "Pixel test shirt", "list_price": 25.0, "sale_ok": True})
        partner = self.env["res.partner"].create({"name": "Pixel buyer"})
        order = self.env["sale.order"].create({"partner_id": partner.id, "website_id": website.id})
        result = order._cart_add(product.id, 2)
        self.assertEqual(len(result["tracking_info"]), 1)
        self.assertEqual(result["tracking_info"][0]["quantity"], 2)
        html = self.env["ir.qweb"]._render(
            "website_sale.payment_confirmation_status",
            {"order": order, "order_tracking_info": {}, "website": website},
        )
        self.assertIn("Pixel test shirt", str(html))
        self.assertIn(f'"transaction_id": "{order.name}"', str(html).replace("&#34;", '"').replace("&quot;", '"'))

    def test_no_extra_data_without_pixels(self):
        website = self.env["website"].search([], order="sequence, id", limit=1)
        website.write({"mrj_snap_pixel_id": False, "mrj_tiktok_pixel_id": False, "google_analytics_key": False})
        product = self.env["product.product"].create({"name": "Plain shirt", "list_price": 10.0, "sale_ok": True})
        order = self.env["sale.order"].create({"partner_id": self.env["res.partner"].create({"name": "B"}).id,
                                               "website_id": website.id})
        self.assertEqual(order._cart_add(product.id, 1)["tracking_info"], [])

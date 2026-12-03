from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestInfluencerCodes(HttpCase):

    def setUp(self):
        super().setUp()
        self.customer = self.env["res.partner"].create({"name": "Mrj Test Shopper"})
        self.product = self.env["product.product"].create({"name": "Mrj Test Scarf", "list_price": 100.0,
                                                           "taxes_id": [(5, 0, 0)]})
        self.code = self.env["mrj.influencer.code"].create({
            "name": "Sarah Test", "code": "MRJSARAH10", "discount": 10, "commission": 20})

    def _order_with(self, code, confirm=True):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [(0, 0, {"product_id": self.product.id, "product_uom_qty": 2, "price_unit": 100.0,
                                   "tax_ids" if "tax_ids" in self.env["sale.order.line"]._fields else "tax_id": [(5, 0, 0)]})],
        })
        status = order._try_apply_code(code)
        self.assertNotIn("error", status, status)
        coupon, rewards = next(iter(status.items()))
        order._apply_program_reward(rewards[0], coupon)
        if confirm:
            order.action_confirm()
        return order

    def test_code_creates_and_follows_its_program(self):
        program = self.code.program_id
        self.assertEqual(program.program_type, "promo_code")
        self.assertEqual(program.rule_ids.code, "MRJSARAH10")
        self.assertEqual(program.reward_ids.discount, 10)
        self.code.write({"discount": 15, "code": "MRJSARAH15"})
        self.assertEqual(program.reward_ids.discount, 15)
        self.assertEqual(program.rule_ids.code, "MRJSARAH15")
        self.code.active = False
        self.assertFalse(program.active)

    def test_orders_revenue_and_commission(self):
        self._order_with("MRJSARAH10")
        self._order_with("MRJSARAH10", confirm=False)  # quotations do not count
        self.code.invalidate_recordset()
        self.assertEqual(self.code.order_count, 1)
        self.assertAlmostEqual(self.code.revenue, 180.0)
        self.assertAlmostEqual(self.code.commission_amount, 36.0)
        self.assertTrue(self.code.last_order_date)

    def test_private_report_page(self):
        self._order_with("MRJSARAH10")
        page = self.url_open(f"/influencer/{self.code.id}/{self.code.access_token}")
        self.assertEqual(page.status_code, 200)
        self.assertIn("MRJSARAH10", page.text)
        self.assertIn("noindex", page.headers.get("X-Robots-Tag", ""))
        self.assertNotIn("Mrj Test Shopper", page.text)
        self.assertEqual(self.url_open(f"/influencer/{self.code.id}/wrong-token").status_code, 404)
        old = self.code.access_token
        self.code.action_new_token()
        self.assertEqual(self.url_open(f"/influencer/{self.code.id}/{old}").status_code, 404)

    def test_rules_and_cleanup(self):
        with self.assertRaises(ValidationError):
            self.env["mrj.influencer.code"].create({"name": "Bad", "code": "has space"})
        with self.assertRaises(ValidationError):
            self.env["mrj.influencer.code"].create({"name": "Twin", "code": "MRJSARAH10"})
        other = self.env["mrj.influencer.code"].create({"name": "Unused", "code": "MRJUNUSED"})
        program = other.program_id
        other.unlink()
        self.assertFalse(program.exists())
        self._order_with("MRJSARAH10")
        program = self.code.program_id
        self.code.unlink()
        self.assertTrue(program.exists())
        self.assertFalse(program.active)

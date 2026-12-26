import re
from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestCodConfirm(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.provider = cls.make_provider("COD test-only", True)
        Method = cls.env["payment.method"].with_context(active_test=False)
        cls.method = Method.search([("code", "in", ("wire_transfer", "unknown"))], limit=1) or Method.search([], limit=1)
        cls.salesman = cls.env["res.users"].create({"name": "COD Salesman", "login": "mrj_cod_salesman"})
        cls.customer = cls.env["res.partner"].create({
            "name": "Ayesha COD", "email": "ayesha.cod-test-only@example.com", "city": "Karachi",
        })
        cls.product = cls.env["product.product"].create({
            "name": "COD Test Shirt", "list_price": 2500, "type": "consu",
            **({"is_storable": True} if "is_storable" in cls.env["product.product"]._fields else {}),
        })

    @classmethod
    def make_provider(cls, name, confirm):
        return cls.env["payment.provider"].create({
            "name": name,
            "code": "custom",
            "custom_mode": "wire_transfer",
            **({"state": "test"} if "state" in cls.env["payment.provider"]._fields else {}),
            "mrj_cod_confirm": confirm,
            "mrj_cod_whatsapp": "+92 300 1234567",
        })

    def place_order(self, provider=None):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "user_id": self.salesman.id,
            "order_line": [(0, 0, {"product_id": self.product.id, "product_uom_qty": 1})],
        })
        provider = provider or self.provider
        tx = self.env["payment.transaction"].create({
            "provider_id": provider.id,
            "payment_method_id": self.method.id,
            "amount": order.amount_total,
            "currency_id": order.currency_id.id,
            "partner_id": self.customer.id,
            "reference": f"{order.name}-codtest",
            "sale_order_ids": [(6, 0, order.ids)],
        })
        tx.with_context(payment_safe_write=True)._set_pending()
        if order.state in ("draft", "sent"):
            order.action_confirm()  # what Odoo's own COD does; wire transfer leaves it a quotation
        tx.with_context(payment_safe_write=True)._post_process()
        return order

    def token(self, order):
        return order.sudo().mrj_cod_token

    def answer(self, order, answer):
        html = self.url_open(f"/cod/{self.token(order)}").text
        found = re.search(r'name="csrf_token" value="([^"]+)"', html)
        csrf = found.group(1) if found else self.last_csrf  # answered pages have no form
        self.last_csrf = csrf
        return self.url_open(f"/cod/{self.token(order)}/answer", data={"csrf_token": csrf, "answer": answer},
                             allow_redirects=False)

    def test_placing_a_cod_order_asks_for_confirmation(self):
        order = self.place_order()
        self.assertEqual(order.mrj_cod_state, "pending")
        self.assertGreaterEqual(len(self.token(order)), 20)
        mail = self.env["mail.mail"].search([("model", "=", "sale.order"), ("res_id", "=", order.id)])
        self.assertTrue(mail, "confirmation email queued")
        self.assertIn(f"/cod/{self.token(order)}", mail[0].body_html)
        self.assertIn("wa.me/923001234567", order._mrj_cod_whatsapp_url())

    def test_other_providers_are_left_alone(self):
        self.provider.mrj_cod_confirm = False
        self.assertFalse(self.place_order().mrj_cod_state)

    def test_customer_confirms_from_the_link(self):
        order = self.place_order()
        self.opener.cookies.clear()
        page = self.url_open(f"/cod/{self.token(order)}")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Confirm my order", page.text)
        response = self.answer(order, "yes")
        self.assertEqual(response.status_code, 303)
        self.assertEqual(order.mrj_cod_state, "confirmed")
        self.assertEqual(order.mrj_cod_answered_via, "link")
        self.assertIn("Your order is confirmed", self.url_open(f"/cod/{self.token(order)}?done=1").text)
        # A second answer changes nothing.
        self.answer(order, "no")
        self.assertEqual(order.mrj_cod_state, "confirmed")

    def test_customer_declines_and_salesman_gets_a_todo(self):
        order = self.place_order()
        self.opener.cookies.clear()
        self.answer(order, "no")
        self.assertEqual(order.mrj_cod_state, "declined")
        self.assertEqual(order.activity_ids.user_id, self.salesman)

    def test_unknown_token_is_404(self):
        self.assertEqual(self.url_open("/cod/not-a-real-token-at-all-0000").status_code, 404)
        self.assertEqual(self.url_open("/cod/short").status_code, 404)

    def test_delivery_is_held_until_confirmed(self):
        order = self.place_order()
        picking = order.picking_ids.filtered(lambda p: p.picking_type_code == "outgoing")
        self.assertTrue(picking)
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
        with self.assertRaises(UserError):
            picking.button_validate()
        order.action_mrj_cod_confirm()
        self.assertEqual((order.mrj_cod_state, order.mrj_cod_answered_via), ("confirmed", "team"))
        picking.button_validate()
        self.assertEqual(picking.state, "done")

    def test_hold_can_be_turned_off(self):
        self.provider.mrj_cod_hold_delivery = False
        order = self.place_order()
        picking = order.picking_ids.filtered(lambda p: p.picking_type_code == "outgoing")
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
        picking.button_validate()
        self.assertEqual(picking.state, "done")

    def test_one_reminder_after_the_waiting_time(self):
        order = self.place_order()
        Sale = self.env["sale.order"]
        self.assertEqual(Sale._mrj_cod_send_reminders(), 0, "too early")
        order.sudo().mrj_cod_requested_at = fields.Datetime.now() - timedelta(hours=25)
        self.assertEqual(Sale._mrj_cod_send_reminders(), 1)
        self.assertTrue(order.mrj_cod_reminded)
        self.assertEqual(Sale._mrj_cod_send_reminders(), 0, "only one reminder")

import re

from odoo.tests import HttpCase, tagged

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@tagged("post_install", "-at_install")
class TestPortalBill(HttpCase):
    def setUp(self):
        super().setUp()
        self.vendor = self.env["res.partner"].create({"name": "Test Portal Vendor", "email": "vendor@example.com"})
        self.product = self.env["product.product"].create({"name": "Portal Test Bolt", "standard_price": 2.5})
        self.buyer = self.env["res.users"].create({
            "name": "Portal Bill Buyer", "login": "mrj_portal_bill_buyer",
            "group_ids" if "group_ids" in self.env["res.users"]._fields else "groups_id":
                [(4, self.env.ref("purchase.group_purchase_user").id)],
        })
        self.order = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "user_id": self.buyer.id,
            "order_line": [(0, 0, {"product_id": self.product.id, "product_qty": 10, "price_unit": 2.5})],
        })
        self.order.button_confirm()
        self.token = self.order._portal_ensure_token()

    def _page(self, order=None, token=None):
        order = order or self.order
        html = self.url_open(f"/my/purchase/{order.id}?access_token={token or self.token}").text
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', html)
        return html, csrf and csrf.group(1)

    def _upload(self, ref="INV-7781", data=PDF, name="bill.pdf", order=None, token=None, **extra):
        order = order or self.order
        _html, csrf = self._page()  # the RFQ page has no form, so take the token from the confirmed order
        fields = {"csrf_token": csrf, "access_token": token or self.token, "vendor_ref": ref}
        fields.update(extra)
        return self.url_open(f"/my/purchase/{order.id}/bill", data=fields,
                             files={"bill_file": (name, data, "application/pdf")}, allow_redirects=False)

    def _bills(self, order=None):
        return self.env["account.move"].search([("mrj_portal_order_id", "=", (order or self.order).id)])

    def test_page_shows_upload_form(self):
        html, csrf = self._page()
        self.assertTrue(csrf)
        self.assertIn("Upload bill", html)
        self.assertIn('name="bill_file"', html)

    def test_upload_creates_linked_draft_bill(self):
        response = self._upload(bill_date="2030-01-15", vendor_total="25.00", note="Partial delivery")
        self.assertEqual(response.status_code, 303)
        self.assertIn("bill=sent", response.headers["Location"])
        bill = self._bills()
        self.assertEqual(len(bill), 1)
        self.assertEqual(bill.state, "draft")
        self.assertEqual(bill.move_type, "in_invoice")
        self.assertEqual(bill.ref, "INV-7781")
        self.assertEqual(str(bill.invoice_date), "2030-01-15")
        self.assertTrue(bill.mrj_portal_upload)
        self.assertEqual(bill.invoice_line_ids.purchase_line_id, self.order.order_line)
        self.assertEqual(bill.invoice_line_ids.quantity, 10)
        self.assertIn(bill, self.order.invoice_ids)
        attachment = self.env["ir.attachment"].search([("res_model", "=", "account.move"), ("res_id", "=", bill.id)])
        self.assertEqual(attachment.mimetype, "application/pdf")
        self.assertEqual(attachment.file_size, len(PDF))
        self.assertTrue(bill.activity_ids.filtered(lambda a: a.user_id == self.buyer))
        self.assertIn("Partial delivery", "".join(bill.message_ids.mapped("body")))
        html, _csrf = self._page()
        self.assertIn("INV-7781", html)
        self.assertIn("Received, being checked", html)

    def test_duplicate_number_is_refused(self):
        self._upload(ref="INV-1")
        response = self._upload(ref="inv-1")
        self.assertIn("bill=duplicate", response.headers["Location"])
        self.assertEqual(len(self._bills()), 1)

    def test_wrong_token_and_bad_file(self):
        response = self.url_open(f"/my/purchase/{self.order.id}/bill",
                                 data={"access_token": "not-the-token", "vendor_ref": "X1"},
                                 files={"bill_file": ("b.pdf", PDF, "application/pdf")}, allow_redirects=False)
        self.assertFalse(self._bills())
        response = self._upload(ref="X2", data=b"just some text", name="bill.pdf")
        self.assertIn("bill=file", response.headers["Location"])
        response = self._upload(ref="", data=PDF)
        self.assertIn("bill=ref", response.headers["Location"])
        response = self._upload(ref="X3", vendor_total="twelve")
        self.assertIn("bill=total", response.headers["Location"])
        self.assertFalse(self._bills())

    def test_rfq_cannot_receive_bills(self):
        rfq = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "order_line": [(0, 0, {"product_id": self.product.id, "product_qty": 1, "price_unit": 1})],
        })
        token = rfq._portal_ensure_token()
        html, _csrf = self._page(rfq, token)
        self.assertNotIn('name="bill_file"', html)
        response = self._upload(ref="R1", order=rfq, token=token)
        self.assertIn("bill=closed", response.headers["Location"])
        self.assertFalse(self._bills(rfq))

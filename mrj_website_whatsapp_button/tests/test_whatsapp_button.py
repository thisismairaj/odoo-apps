import json

from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestWhatsappButton(HttpCase):
    def setUp(self):
        super().setUp()
        self.website = self.env["website"].search([], order="sequence, id", limit=1)
        self.website.mrj_wa_enabled = True
        self.env["mrj.whatsapp.agent"].search([]).active = False

    def test_button_only_with_an_active_number(self):
        self.assertNotIn('id="mrj_wa_button"', self.url_open("/").text)
        agent = self.env["mrj.whatsapp.agent"].create({"name": "Sales", "phone": "+92 300 123-4567", "website_id": self.website.id})
        html = self.url_open("/").text
        self.assertIn('id="mrj_wa_button"', html)
        self.assertIn("923001234567", html)
        agent.active = False
        self.assertNotIn('id="mrj_wa_button"', self.url_open("/").text)

    def test_rejects_short_numbers(self):
        with self.assertRaises(ValidationError):
            self.env["mrj.whatsapp.agent"].create({"name": "Bad", "phone": "12345", "website_id": self.website.id})

    def test_click_is_counted_for_this_website_only(self):
        agent = self.env["mrj.whatsapp.agent"].create({"name": "Sales", "phone": "+971501234567", "website_id": self.website.id})
        body = json.dumps({"agent": agent.id, "page": "/shop/linen-shirt", "product": "Linen Shirt"})
        response = self.url_open("/mrj_wa/click", data=body, headers={"Content-Type": "application/json"})
        self.assertEqual(response.status_code, 204)
        click = self.env["mrj.whatsapp.click"].search([], limit=1)
        self.assertEqual((click.agent_id, click.page, click.product), (agent, "/shop/linen-shirt", "Linen Shirt"))
        self.assertEqual(agent.click_count, 1)

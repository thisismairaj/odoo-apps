from unittest.mock import patch

from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, tagged

from ..models.ab_test import z_test
from ..models.ir_http import goal_reached

BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
IR_HTTP = "odoo.addons.mrj_website_ab_test.models.ir_http"


@tagged("post_install", "-at_install")
class TestAbTest(HttpCase):
    readonly_enabled = False  # Odoo 18 and 19
    _registry_readonly_enabled = False  # Odoo 20

    def setUp(self):
        super().setUp()
        self.website = self.env["website"].search([], order="sequence, id", limit=1)
        self.page_a = self._page("a", "Version A text", True)
        self.page_b = self._page("b", "Version B text", False)
        self._page("goal", "Thanks", True)
        self.test = self.env["mrj.ab.test"].create({
            "name": "Shorter page", "website_id": self.website.id, "page_a_id": self.page_a.id,
            "page_b_id": self.page_b.id, "goal_url": "/mrj-ab-goal"})
        self.counts = []
        patcher = patch(IR_HTTP + ".count", lambda column, test_id: self.counts.append(column))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _page(self, name, text, published):
        key = "mrj_website_ab_test.test_page_%s" % name
        view = self.env["ir.ui.view"].create({
            "name": "AB %s" % name, "type": "qweb", "key": key,
            "arch": '<t t-name="%s"><t t-call="website.layout"><div id="wrap"><p>%s</p></div></t></t>' % (key, text),
        })
        return self.env["website.page"].create({
            "view_id": view.id, "url": "/mrj-ab-%s" % name, "website_id": self.website.id, "is_published": published})

    def _open(self, url, agent=BROWSER):
        return self.url_open(url, headers={"User-Agent": agent})

    def test_group_b_sees_b_at_a_address_and_converts_once(self):
        self.test.action_start()
        self.assertFalse(self.page_b.website_indexed)
        with patch(IR_HTTP + ".random.random", return_value=0.0):
            first = self._open("/mrj-ab-a")
        self.assertIn("Version B text", first.text)
        self.assertEqual(self.opener.cookies.get("mrj_ab_%s" % self.test.id), "b")
        self.assertIn("private", first.headers.get("Cache-Control", ""))
        again = self._open("/mrj-ab-a")
        self.assertIn("Version B text", again.text)
        self.assertEqual(self.counts, ["views_b"])
        self._open("/mrj-ab-goal")
        self._open("/mrj-ab-goal")
        self.assertEqual(self.counts, ["views_b", "conversions_b"])
        self.assertIn("Version B text", self._open("/mrj-ab-a").text)

    def test_bots_team_and_stopped_tests_see_a(self):
        self.test.action_start()
        with patch(IR_HTTP + ".random.random", return_value=0.0):
            self.assertIn("Version A text", self._open("/mrj-ab-a", GOOGLEBOT).text)
            self.authenticate("admin", "admin")
            self.assertIn("Version A text", self._open("/mrj-ab-a").text)
            self.assertEqual(self.counts, [])
            self.opener.cookies.clear()
            self.test.action_stop()
            self.assertIn("Version A text", self._open("/mrj-ab-a").text)
        self.assertEqual(self.counts, [])
        self.assertEqual(self._open("/mrj-ab-b").status_code, 404)  # the unpublished copy has no public address

    def test_counts_and_result(self):
        self.test.action_start()
        for column in ["views_a"] * 3 + ["views_b"] * 2 + ["conversions_b"]:
            self.test._mrj_count(self.test.id, column)
        self.env.invalidate_all()
        self.assertEqual((self.test.views_a, self.test.views_b, self.test.conversions_b), (3, 2, 1))
        self.assertEqual(self.test.rate_b, 50.0)
        self.assertIn("Too early", self.test.result)
        self.test.write({"views_a": 1000, "conversions_a": 100, "views_b": 1000, "conversions_b": 150})
        self.assertEqual(self.test.result, "B wins")
        self.assertAlmostEqual(self.test.uplift, 50.0)
        self.assertGreater(z_test(1000, 100, 1000, 150), 0.99)
        self.assertLess(z_test(1000, 100, 1000, 104), 0.95)
        self.assertTrue(goal_reached("/shop/confirmation", "/shop/confirmation/"))
        self.assertFalse(goal_reached("/shop/cartoon", "/shop/cart"))

    def test_keep_b_and_undo(self):
        self.test.action_start()
        self.test.action_keep_b()
        self.assertEqual(self.test.state, "stopped")
        self.assertIn("Version B text", self._open("/mrj-ab-a").text)
        self.test.action_undo_keep_b()
        self.assertIn("Version A text", self._open("/mrj-ab-a").text)

    def test_rules(self):
        self.test.action_start()
        with self.assertRaises(ValidationError):
            self.test.copy({"name": "Twin"}).action_start()
        with self.assertRaises(ValidationError):
            self.test.split = 0

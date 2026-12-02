from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import HttpCase, tagged

from ..models.ir_http import is_ignored


@tagged("post_install", "-at_install")
class Test404Monitor(HttpCase):
    """The monitor writes 404s through its own database connection, so the hit survives the rollback of the failed
    request. Test cursors share one connection, so the HTTP tests check that the hook fires with the right values,
    and the recording itself is tested directly. The browser check covers the full path on a running server."""

    readonly_enabled = False  # Odoo 18 and 19: test cursors refuse a write cursor opened from a read-only request
    _registry_readonly_enabled = False  # Odoo 20, same

    def setUp(self):
        super().setUp()
        self.website = self.env["website"].search([], order="sequence, id", limit=1)
        self.website.mrj_404_enabled = True
        self.Log = self.env["mrj.website.404"]
        self.calls = []
        recorder = lambda model, website_id, url, referrer: self.calls.append((website_id, url, referrer))  # noqa: E731
        self.patcher = patch.object(type(self.Log), "_mrj_record", recorder)
        self.patcher.start()
        self.patched = True
        self.addCleanup(lambda: self.patched and self.patcher.stop())

    def _record(self, url, referrer=None):
        if self.patched:
            self.patcher.stop()
            self.patched = False
        self.Log._mrj_record(self.website.id, url, referrer)
        return self.Log.search([("url", "=", url), ("website_id", "=", self.website.id)])

    def test_hook_sends_404s_only(self):
        self.assertEqual(self.url_open("/old-linen-collection", headers={"Referer": "https://news.example/linen"}).status_code, 404)
        self.url_open("/contactus")
        self.url_open("/wp-login.php")
        self.assertEqual([c[1] for c in self.calls], ["/old-linen-collection"])
        self.assertEqual(self.calls[0][2], "https://news.example/linen")
        self.website.mrj_404_enabled = False
        self.url_open("/not-logged-when-off")
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(is_ignored("/xmlrpc.php", "*.php"))
        self.assertFalse(is_ignored("/shop/old-shirt", "*.php\n/wp-*"))

    def test_record_counts_hits(self):
        self._record("/mrj-test-old-linen", "https://news.example/linen")
        record = self._record("/mrj-test-old-linen", None)
        self.assertEqual(record.hits, 2)
        self.assertEqual(record.last_referrer, "https://news.example/linen")
        self.assertEqual(record.state, "new")

    def test_redirect_fixes_the_address(self):
        record = self._record("/contact-us-mrj-old")
        self.assertEqual(record.suggested_url, "/contactus")
        record.action_redirect()
        self.assertEqual(record.state, "redirected")
        self.assertEqual((record.rewrite_id.url_to, record.rewrite_id.redirect_type), ("/contactus", "301"))
        response = self.url_open("/contact-us-mrj-old", allow_redirects=False)
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response.headers["Location"].endswith("/contactus"))
        record.action_reopen()
        self.assertEqual(record.state, "new")
        self.assertFalse(self.env["website.rewrite"].search([("url_from", "=", "/contact-us-mrj-old")]))

    def test_old_entries_are_purged(self):
        record = self._record("/mrj-test-gone-long-ago")
        record.last_seen = fields.Datetime.now() - timedelta(days=91)
        self.Log._mrj_purge()
        self.assertFalse(record.exists())

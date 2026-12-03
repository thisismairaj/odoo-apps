from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import HttpCase, tagged

GPTBOT_UA = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.2; +https://openai.com/gptbot)"
CLAUDEBOT_UA = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)"
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"


@tagged("post_install", "-at_install")
class TestAiCrawlers(HttpCase):
    """Visits are written through their own database connection (GET requests may run on a read-only cursor).
    Test cursors share one connection, so the HTTP tests check that the hook fires with the right values, and the
    recording itself is tested directly."""

    readonly_enabled = False  # Odoo 18 and 19
    _registry_readonly_enabled = False  # Odoo 20

    def setUp(self):
        super().setUp()
        self.website = self.env["website"].search([], order="sequence, id", limit=1)
        self.website.mrj_ai_enabled = True
        self.Visit = self.env["mrj.ai.visit"]
        self.gptbot = self.env.ref("mrj_website_ai_crawlers.bot_gptbot")
        self.claudebot = self.env.ref("mrj_website_ai_crawlers.bot_claudebot")
        self.chatgpt = self.env.ref("mrj_website_ai_crawlers.ref_chatgpt")
        self.perplexity = self.env.ref("mrj_website_ai_crawlers.ref_perplexity")
        self.calls = []
        recorder = lambda model, website_id, bot_id, path, status: self.calls.append((bot_id, path, status))  # noqa: E731
        self.patcher = patch.object(type(self.Visit), "_mrj_record", recorder)
        self.patcher.start()
        self.patched = True
        self.addCleanup(lambda: self.patched and self.patcher.stop())

    def _unpatch(self):
        if self.patched:
            self.patcher.stop()
            self.patched = False

    def test_hook_counts_bots_and_ai_visitors_only(self):
        self.url_open("/contactus", headers={"User-Agent": GPTBOT_UA})
        self.url_open("/contactus", headers={"User-Agent": BROWSER_UA})
        self.url_open("/contactus", headers={"User-Agent": BROWSER_UA, "Referer": "https://chatgpt.com/"})
        self.url_open("/contactus?utm_source=chatgpt.com", headers={"User-Agent": BROWSER_UA})
        self.url_open("/contactus", headers={"User-Agent": BROWSER_UA, "Referer": "https://www.perplexity.ai/search/x"})
        self.url_open("/web/webclient/version_info", headers={"User-Agent": GPTBOT_UA})
        response = self.url_open("/mrj-made-up-by-ai", headers={"User-Agent": CLAUDEBOT_UA})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.calls, [
            (self.gptbot.id, "/contactus", 200),
            (self.chatgpt.id, "/contactus", 200),
            (self.chatgpt.id, "/contactus", 200),
            (self.perplexity.id, "/contactus", 200),
            (self.claudebot.id, "/mrj-made-up-by-ai", 404),
        ])
        self.website.mrj_ai_enabled = False
        self.url_open("/contactus", headers={"User-Agent": GPTBOT_UA})
        self.assertEqual(len(self.calls), 5)

    def test_matching(self):
        Bot = self.env["mrj.ai.bot"]
        self.assertEqual(Bot._mrj_match_agent(GPTBOT_UA), self.gptbot.id)
        self.assertFalse(Bot._mrj_match_agent(BROWSER_UA))
        self.assertEqual(Bot._mrj_match_site("www.perplexity.ai"), self.perplexity.id)
        self.assertFalse(Bot._mrj_match_site("notchatgpt.com"))
        self.gptbot.active = False
        self.assertFalse(Bot._mrj_match_agent(GPTBOT_UA))

    def test_record_counts_hits_per_day(self):
        self._unpatch()
        before = self.gptbot.hits_30
        self.Visit._mrj_record(self.website.id, self.gptbot.id, "/mrj-test-shop", 200)
        self.Visit._mrj_record(self.website.id, self.gptbot.id, "/mrj-test-shop", 304)
        self.gptbot.invalidate_recordset()
        visit = self.Visit.search([("bot_id", "=", self.gptbot.id), ("path", "=", "/mrj-test-shop")])
        self.assertEqual((visit.hits, visit.last_status, visit.kind), (2, 304, "crawler"))
        self.assertEqual(self.gptbot.hits_30, before + 2)
        self.assertTrue(self.gptbot.last_seen)
        visit.day = fields.Date.today() - timedelta(days=181)
        self.Visit._mrj_purge()
        self.assertFalse(visit.exists())

    def test_blocked_bots_go_into_robots_txt(self):
        self.website.mrj_ai_blocked_bot_ids = self.gptbot | self.env.ref("mrj_website_ai_crawlers.bot_google_extended")
        robots = self.url_open("/robots.txt").text
        self.assertIn("User-agent: GPTBot\nDisallow: /", robots)
        self.assertIn("User-agent: Google-Extended\nDisallow: /", robots)
        self.assertNotIn("User-agent: ClaudeBot", robots)

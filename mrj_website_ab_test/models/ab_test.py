import math

from lxml import etree

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

MIN_VISITORS = 100  # per version, before a winner is named
CONFIDENCE = 0.95
COUNT_QUERIES = {
    column: f"UPDATE mrj_ab_test SET {column} = COALESCE({column}, 0) + 1 WHERE id = %s"
    for column in ("views_a", "views_b", "conversions_a", "conversions_b")
}


def z_test(views_a, conv_a, views_b, conv_b):
    """Two-sided two-proportion z-test. Returns the confidence (0..1) that the two rates really differ."""
    if not views_a or not views_b:
        return 0.0
    pooled = (conv_a + conv_b) / (views_a + views_b)
    spread = math.sqrt(pooled * (1 - pooled) * (1 / views_a + 1 / views_b))
    if not spread:
        return 0.0
    z = abs(conv_b / views_b - conv_a / views_a) / spread
    return math.erf(z / math.sqrt(2))


class AbTest(models.Model):
    _name = "mrj.ab.test"
    _description = "Website A/B test"
    _order = "state_order, id desc"

    name = fields.Char(required=True)
    website_id = fields.Many2one("website", required=True, ondelete="cascade",
                                 default=lambda self: self.env["website"].get_current_website())
    page_a_id = fields.Many2one("website.page", "Page A (the one visitors open)", required=True, ondelete="cascade",
                                domain="[('website_id', 'in', (False, website_id))]")
    page_b_id = fields.Many2one(
        "website.page", "Page B (the other version)", required=True, ondelete="cascade",
        domain="[('website_id', 'in', (False, website_id)), ('id', '!=', page_a_id)]",
        help="Duplicate page A from Website > Site > Pages, change what you want to test, and pick the copy here. "
             "Visitors in group B see it at page A's address.")
    url_a = fields.Char(related="page_a_id.url", string="Address")
    url_b = fields.Char(related="page_b_id.url", string="Address of B")
    split = fields.Integer("Visitors who see B (%)", default=50)
    goal_url = fields.Char(
        "Goal page", required=True, default="/contactus-thank-you",
        help="A visitor converts when they open an address that starts with this, after seeing page A or B. "
             "Examples: /contactus-thank-you (contact form sent), /shop/cart, /shop/confirmation (order placed).")
    state = fields.Selection([("draft", "Draft"), ("running", "Running"), ("stopped", "Stopped")],
                             default="draft", required=True, readonly=True)
    state_order = fields.Integer(compute="_compute_state_order", store=True)
    date_start = fields.Datetime("Started", readonly=True)
    date_stop = fields.Datetime("Stopped", readonly=True)
    views_a = fields.Integer("Visitors A", readonly=True)
    views_b = fields.Integer("Visitors B", readonly=True)
    conversions_a = fields.Integer("Conversions A", readonly=True)
    conversions_b = fields.Integer("Conversions B", readonly=True)
    rate_a = fields.Float("Rate A (%)", compute="_compute_result", digits=(16, 1))
    rate_b = fields.Float("Rate B (%)", compute="_compute_result", digits=(16, 1))
    uplift = fields.Float("B vs A (%)", compute="_compute_result", digits=(16, 1))
    confidence = fields.Float("Confidence (%)", compute="_compute_result", digits=(16, 1))
    result = fields.Char(compute="_compute_result")
    backup_arch = fields.Text("Page A before 'Keep B'", readonly=True)

    @api.depends("state")
    def _compute_state_order(self):
        for test in self:
            test.state_order = {"running": 0, "draft": 1}.get(test.state, 2)

    @api.depends("views_a", "views_b", "conversions_a", "conversions_b")
    def _compute_result(self):
        for test in self:
            rate_a = test.conversions_a / test.views_a if test.views_a else 0.0
            rate_b = test.conversions_b / test.views_b if test.views_b else 0.0
            test.rate_a, test.rate_b = rate_a * 100, rate_b * 100
            test.uplift = (rate_b - rate_a) / rate_a * 100 if rate_a else 0.0
            confidence = z_test(test.views_a, test.conversions_a, test.views_b, test.conversions_b)
            test.confidence = confidence * 100
            if min(test.views_a, test.views_b) < MIN_VISITORS:
                test.result = _("Too early: %(n)s visitors per version needed", n=MIN_VISITORS)
            elif confidence < CONFIDENCE:
                test.result = _("No clear winner yet")
            else:
                test.result = _("B wins") if rate_b > rate_a else _("A wins")

    @api.constrains("split")
    def _check_split(self):
        for test in self:
            if not 1 <= test.split <= 99:
                raise ValidationError(_("The share of visitors who see B must be between 1 and 99%."))

    @api.constrains("page_a_id", "page_b_id", "state")
    def _check_pages(self):
        for test in self:
            if test.page_a_id == test.page_b_id:
                raise ValidationError(_("Page A and page B must be different pages."))
            if test.state == "running" and self.search_count([
                    ("id", "!=", test.id), ("state", "=", "running"), ("page_a_id", "=", test.page_a_id.id)]):
                raise ValidationError(_("Another test is already running on %s.", test.page_a_id.url))

    def action_start(self):
        for test in self:
            if not test.goal_url or not test.goal_url.startswith("/"):
                raise UserError(_("The goal page must be an address on your site, starting with /."))
            if test.goal_url.rstrip("/") == (test.page_a_id.url or "").rstrip("/"):
                raise UserError(_("The goal page cannot be the page you are testing."))
            # Keep the copy out of search engines: it is only shown at page A's address.
            test.page_b_id.website_indexed = False
            test.write({"state": "running", "date_start": test.date_start or fields.Datetime.now(), "date_stop": False})
        return True

    def action_stop(self):
        self.write({"state": "stopped", "date_stop": fields.Datetime.now()})
        return True

    def action_reset(self):
        self.write({"views_a": 0, "views_b": 0, "conversions_a": 0, "conversions_b": 0,
                    "date_start": fields.Datetime.now() if self.state == "running" else False})
        return True

    def action_keep_b(self):
        """Copy page B's content into page A (same address, SEO and menus), then stop the test."""
        self.ensure_one()
        view_a = self.page_a_id.view_id.with_context(website_id=self.website_id.id)
        view_b = self.page_b_id.view_id
        old_root = etree.fromstring(view_a.arch)
        new_root = etree.fromstring(view_b.arch)
        for attribute in ("t-name", "name"):
            if old_root.get(attribute) is not None:
                new_root.set(attribute, old_root.get(attribute))
        self.backup_arch = view_a.arch
        view_a.arch = etree.tostring(new_root, encoding="unicode")
        self.action_stop()
        return True

    def action_undo_keep_b(self):
        self.ensure_one()
        if not self.backup_arch:
            raise UserError(_("There is nothing to undo."))
        self.page_a_id.view_id.with_context(website_id=self.website_id.id).arch = self.backup_arch
        self.backup_arch = False
        return True

    @api.model
    def _mrj_running_for(self, website_id, path):
        """The running test whose page A is at this address on this website, if any."""
        tests = self.sudo().search([("state", "=", "running"), ("website_id", "=", website_id)])
        path = (path or "").rstrip("/") or "/"
        return tests.filtered(lambda t: ((t.page_a_id.url or "").rstrip("/") or "/") == path)[:1]

    @api.model
    def _mrj_count(self, test_id, column):
        query = COUNT_QUERIES[column]  # only these four columns, never user input
        self.env.cr.execute(query, (test_id,))

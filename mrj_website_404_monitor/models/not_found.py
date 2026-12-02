import difflib
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

KEEP_DAYS = 90


class Website404(models.Model):
    _name = "mrj.website.404"
    _description = "Website 404 error"
    _order = "hits desc, last_seen desc"
    _rec_name = "url"

    website_id = fields.Many2one("website", required=True, ondelete="cascade", index=True)
    url = fields.Char("Broken address", required=True, readonly=True)
    hits = fields.Integer("Hits", readonly=True, default=1)
    first_seen = fields.Datetime("First seen", readonly=True, default=fields.Datetime.now)
    last_seen = fields.Datetime("Last seen", readonly=True, default=fields.Datetime.now)
    last_referrer = fields.Char("Last came from", readonly=True,
                                help="The page or site the last visitor came from, when the browser said so.")
    state = fields.Selection([("new", "To fix"), ("redirected", "Redirected"), ("ignored", "Ignored")],
                             default="new", required=True, index=True)
    target_url = fields.Char("Redirect to", help="Where visitors should go instead, e.g. /shop or /contactus.")
    suggested_url = fields.Char("Suggestion", compute="_compute_suggested_url",
                                help="The closest existing page, product or menu address.")
    rewrite_id = fields.Many2one("website.rewrite", "Redirect rule", readonly=True, ondelete="set null")

    def init(self):
        # ON CONFLICT in _mrj_record needs this; one row per address per website.
        self.env.cr.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS mrj_website_404_site_url ON mrj_website_404 (website_id, url)")

    @api.model
    def _mrj_record(self, website_id, url, referrer):
        self.env.cr.execute("""
            INSERT INTO mrj_website_404 (website_id, url, hits, first_seen, last_seen, last_referrer, state,
                                         create_uid, write_uid, create_date, write_date)
            VALUES (%s, %s, 1, now() at time zone 'utc', now() at time zone 'utc', %s, 'new',
                    %s, %s, now() at time zone 'utc', now() at time zone 'utc')
            ON CONFLICT (website_id, url) DO UPDATE
               SET hits = mrj_website_404.hits + 1,
                   last_seen = EXCLUDED.last_seen,
                   last_referrer = COALESCE(EXCLUDED.last_referrer, mrj_website_404.last_referrer),
                   write_date = EXCLUDED.write_date
        """, (website_id, url, referrer, self.env.uid, self.env.uid))

    def _candidate_urls(self, website):
        urls = set()
        pages = self.env["website.page"].sudo().search([("website_id", "in", (False, website.id)), ("is_published", "=", True)])
        urls.update(pages.mapped("url"))
        menus = self.env["website.menu"].sudo().search([("website_id", "=", website.id)])
        urls.update(u for u in menus.mapped("url") if u and u.startswith("/"))
        if "product.template" in self.env and "website_url" in self.env["product.template"]._fields:
            products = self.env["product.template"].sudo().search(
                [("website_published", "=", True), ("website_id", "in", (False, website.id))], limit=2000)
            urls.update(u for u in products.mapped("website_url") if u)
        if "blog.post" in self.env:
            posts = self.env["blog.post"].sudo().search([("website_published", "=", True), ("website_id", "in", (False, website.id))], limit=2000)
            urls.update(u for u in posts.mapped("website_url") if u)
        urls.discard(False)
        return sorted(urls)

    @api.depends("url", "website_id")
    def _compute_suggested_url(self):
        candidates = {}
        for record in self:
            if record.website_id not in candidates:
                candidates[record.website_id] = record._candidate_urls(record.website_id)
            match = difflib.get_close_matches(record.url or "", candidates[record.website_id], n=1, cutoff=0.5)
            record.suggested_url = match[0] if match else False

    def action_redirect(self):
        for record in self:
            target = (record.target_url or record.suggested_url or "").strip()
            if not target:
                raise UserError(_("Type where %s should go in 'Redirect to', then click Redirect.", record.url))
            if target == record.url:
                raise UserError(_("%s cannot redirect to itself.", record.url))
            rewrite = self.env["website.rewrite"].create({
                "name": _("404 monitor: %s", record.url),
                "url_from": record.url,
                "url_to": target,
                "redirect_type": "301",
                "website_id": record.website_id.id,
            })
            record.write({"state": "redirected", "rewrite_id": rewrite.id, "target_url": target})
        return True

    def action_ignore(self):
        self.write({"state": "ignored"})
        return True

    def action_reopen(self):
        self.mapped("rewrite_id").unlink()
        self.write({"state": "new", "rewrite_id": False})
        return True

    @api.model
    def _mrj_purge(self):
        """Forget addresses nobody has hit for 90 days, except the ones redirected (kept as a record)."""
        limit = fields.Datetime.now() - timedelta(days=KEEP_DAYS)
        self.search([("state", "!=", "redirected"), ("last_seen", "<", limit)]).unlink()

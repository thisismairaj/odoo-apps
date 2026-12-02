from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .engine import Matcher, escape_text


SEO_FIELDS = ("website_meta_title", "website_meta_description", "website_meta_keywords")


def text_targets(records, fields, needle, label):
    """(label, record, field, "text") for plain fields that contain the needle."""
    targets = []
    for field in fields:
        if field in records._fields:
            for record in records.filtered_domain([(field, "ilike", needle)]):
                targets.append((label(record), record, field, "text"))
    return targets


def current_website(env):
    """Odoo 20 exposes env.website; 18 and 19 use website.get_current_website()."""
    website = getattr(env, "website", None)
    if website is None:
        website = env["website"].get_current_website()
    # In the backend of Odoo 20 env.website can be empty: fall back to the first website.
    return website or env["website"].search([], order="sequence, id", limit=1)


def clear_page_cache(env):
    """Public pages can be served from a cache; clear it so the new text shows at once."""
    transaction = getattr(env, "transaction", None)
    if transaction is not None and hasattr(transaction, "invalidate_ormcache"):
        transaction.invalidate_ormcache("templates")
    else:
        env.registry.clear_cache("templates")


class FindReplaceWizard(models.TransientModel):
    _name = "mrj.find.replace.wizard"
    _description = "Website find and replace"

    website_id = fields.Many2one("website", required=True, default=lambda self: current_website(self.env))
    find = fields.Char("Find", required=True)
    replace = fields.Char("Replace with", help="Leave empty to delete the text.")
    match_case = fields.Boolean("Match case")
    whole_word = fields.Boolean("Whole words only", help="Find 'art' but not 'start' or 'party'.")
    scope_pages = fields.Boolean("Pages, header and footer", default=True)
    scope_menus = fields.Boolean("Menus", default=True)
    scope_blog = fields.Boolean("Blog posts", default=True)
    scope_products = fields.Boolean("Product descriptions", default=True)
    has_blog = fields.Boolean(compute="_compute_has_apps")
    has_products = fields.Boolean(compute="_compute_has_apps")
    state = fields.Selection([("edit", "Edit"), ("preview", "Preview")], default="edit")
    line_ids = fields.One2many("mrj.find.replace.line", "wizard_id", string="Matches")
    match_count = fields.Integer(compute="_compute_match_count")

    def _compute_has_apps(self):
        for wizard in self:
            wizard.has_blog = "blog.post" in self.env
            wizard.has_products = "website_description" in self.env["product.template"]._fields if "product.template" in self.env else False

    @api.depends("line_ids.count", "line_ids.selected")
    def _compute_match_count(self):
        for wizard in self:
            wizard.match_count = sum(wizard.line_ids.filtered("selected").mapped("count"))

    def _lang(self):
        return self.website_id.default_lang_id.code or self.env.lang or "en_US"

    def _matcher(self):
        if not (self.find or "").strip():
            raise UserError(_("Type the text to find."))
        return Matcher(self.find, self.replace or "", self.match_case, self.whole_word)

    def _targets(self):
        """(label, record, field, kind) for every place this website shows text we may change."""
        env = self.env(context=dict(self.env.context, lang=self._lang(), no_cow=True, active_test=True))
        website = self.website_id
        pattern = escape_text(self.find)
        targets = []
        if self.scope_pages:
            View = env["ir.ui.view"]
            specific = View.search([("website_id", "=", website.id), ("type", "=", "qweb"), ("arch_db", "ilike", pattern)])
            specific_keys = set(View.search([("website_id", "=", website.id)]).mapped("key"))
            pages = env["website.page"].search([("website_id", "in", (False, website.id))])
            page_by_view = {page.view_id.id: page for page in pages}
            page_views = View.search([("id", "in", pages.view_id.ids), ("arch_db", "ilike", pattern)])
            page_views = page_views.filtered(lambda v: v.website_id or v.key not in specific_keys)
            for view in specific | page_views:
                page = page_by_view.get(view.id)
                label = _("Page: %s", page.name) if page else _("Template: %s", view.name)
                if not view.website_id and len(env["website"].search([])) > 1:
                    label += _(" (all websites)")
                targets.append((label, view, "arch_db", "markup"))
            targets += text_targets(pages, ("name",) + SEO_FIELDS, self.find, lambda p, label=_("Page title: %s"): label % p.name)
        if self.scope_menus:
            for field in ("name", "url"):
                menus = env["website.menu"].search([("website_id", "=", website.id), (field, "ilike", self.find)])
                for menu in menus:
                    targets.append((_("Menu: %s", menu.name), menu, field, "text"))
        if self.scope_blog and "blog.post" in env:
            Post = env["blog.post"]
            site = [("website_id", "in", (False, website.id))]
            for field, kind, needle, label in (("name", "text", self.find, _("Blog post title: %s")),
                                               ("subtitle", "text", self.find, _("Blog post subtitle: %s")),
                                               ("content", "markup", pattern, _("Blog post: %s"))):
                for post in Post.search(site + [(field, "ilike", needle)]):
                    targets.append((label % post.name, post, field, kind))
            targets += text_targets(Post.search(site), SEO_FIELDS, self.find, lambda p, label=_("Blog post SEO: %s"): label % p.name)
        if self.scope_products and "product.template" in env:
            Product = env["product.template"]
            site = [("website_id", "in", (False, website.id))] if "website_id" in Product._fields else []
            for field in ("website_description", "description_ecommerce"):
                if field in Product._fields:
                    for product in Product.search(site + [(field, "ilike", pattern)]):
                        targets.append((_("Product: %s", product.name), product, field, "markup"))
            seo = [f for f in SEO_FIELDS if f in Product._fields]
            if seo:
                found = Product.search(site + ["|"] * (len(seo) - 1) + [(f, "ilike", self.find) for f in seo])
                targets += text_targets(found, seo, self.find, lambda p, label=_("Product SEO: %s"): label % p.name)
        return targets

    def _reopen(self):
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
            "name": _("Find and replace"),
        }

    def action_preview(self):
        self.ensure_one()
        matcher = self._matcher()
        lines = []
        for label, record, field, kind in self._targets():
            value = record[field] or ""
            _new, count = matcher.apply(kind, str(value))
            if count:
                before, after = matcher.snippets(kind, str(value))
                lines.append({
                    "label": label, "res_model": record._name, "res_id": record.id, "field_name": field,
                    "kind": kind, "count": count, "before": before, "after": after,
                })
        self.line_ids.unlink()
        self.write({"line_ids": [(0, 0, vals) for vals in lines], "state": "preview"})
        return self._reopen()

    def action_back(self):
        self.line_ids.unlink()
        self.state = "edit"
        return self._reopen()

    def action_replace(self):
        self.ensure_one()
        matcher = self._matcher()
        lang = self._lang()
        changes = []
        for line in self.line_ids.filtered("selected"):
            record = self.env[line.res_model].with_context(lang=lang, no_cow=True).browse(line.res_id).exists()
            if not record:
                continue
            old = str(record[line.field_name] or "")
            new, count = matcher.apply(line.kind, old)
            if not count:
                continue
            record.write({line.field_name: new})
            changes.append({
                "label": line.label, "res_model": line.res_model, "res_id": line.res_id, "field_name": line.field_name,
                "lang": lang, "count": count, "old_value": old, "new_value": str(record[line.field_name] or ""),
            })
        if not changes:
            raise UserError(_("Nothing to replace: no ticked match was found."))
        clear_page_cache(self.env)
        log = self.env["mrj.find.replace.log"].create({
            "website_id": self.website_id.id, "find": self.find, "replace": self.replace or "",
            "change_ids": [(0, 0, vals) for vals in changes],
        })
        return {
            "type": "ir.actions.act_window",
            "res_model": log._name,
            "res_id": log.id,
            "view_mode": "form",
            "target": "current",
            "name": _("Find and replace history"),
        }


class FindReplaceLine(models.TransientModel):
    _name = "mrj.find.replace.line"
    _description = "Website find and replace: match"

    wizard_id = fields.Many2one("mrj.find.replace.wizard", required=True, ondelete="cascade")
    selected = fields.Boolean("Replace", default=True)
    label = fields.Char("Where", readonly=True)
    res_model = fields.Char(readonly=True)
    res_id = fields.Integer(readonly=True)
    field_name = fields.Char(readonly=True)
    kind = fields.Selection([("text", "Text"), ("markup", "Page code")], readonly=True)
    count = fields.Integer("Matches", readonly=True)
    before = fields.Char("Before", readonly=True)
    after = fields.Char("After", readonly=True)


class FindReplaceLog(models.Model):
    _name = "mrj.find.replace.log"
    _description = "Website find and replace: history"
    _order = "id desc"
    _rec_name = "find"

    website_id = fields.Many2one("website", ondelete="cascade")
    user_id = fields.Many2one("res.users", string="By", default=lambda self: self.env.user, readonly=True)
    find = fields.Char("Found", readonly=True)
    replace = fields.Char("Replaced with", readonly=True)
    change_ids = fields.One2many("mrj.find.replace.change", "log_id", string="Changes", readonly=True)
    change_count = fields.Integer("Places", compute="_compute_totals")
    match_count = fields.Integer("Replacements", compute="_compute_totals")
    undone = fields.Boolean("Undone", readonly=True)

    @api.depends("change_ids.count")
    def _compute_totals(self):
        for log in self:
            log.change_count = len(log.change_ids)
            log.match_count = sum(log.change_ids.mapped("count"))

    def action_undo(self):
        self.ensure_one()
        restored = skipped = 0
        for change in self.change_ids:
            record = self.env[change.res_model].with_context(lang=change.lang, no_cow=True).browse(change.res_id).exists()
            if record and str(record[change.field_name] or "") == (change.new_value or ""):
                record.write({change.field_name: change.old_value or False})
                restored += 1
            else:
                skipped += 1
        clear_page_cache(self.env)
        self.undone = True
        message = _("%(restored)s place(s) restored.", restored=restored)
        if skipped:
            message += " " + _("%(skipped)s skipped because they were edited after the replace.", skipped=skipped)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"title": _("Undo"), "message": message, "sticky": False,
                       "type": "warning" if skipped else "success", "next": {"type": "ir.actions.client", "tag": "soft_reload"}},
        }


class FindReplaceChange(models.Model):
    _name = "mrj.find.replace.change"
    _description = "Website find and replace: change"

    log_id = fields.Many2one("mrj.find.replace.log", required=True, ondelete="cascade")
    label = fields.Char("Where")
    res_model = fields.Char()
    res_id = fields.Integer()
    field_name = fields.Char()
    lang = fields.Char()
    count = fields.Integer("Replacements")
    old_value = fields.Text()
    new_value = fields.Text()

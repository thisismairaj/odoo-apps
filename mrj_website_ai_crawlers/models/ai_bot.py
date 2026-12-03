from odoo import api, fields, models, tools

ormcache = getattr(api, "ormcache", None) or tools.ormcache  # odoo.api since 20.0, odoo.tools before


class AiBot(models.Model):
    _name = "mrj.ai.bot"
    _description = "AI bot or AI assistant"
    _order = "sequence, name"

    name = fields.Char(required=True)
    company = fields.Char()
    kind = fields.Selection(
        [("crawler", "AI bot"), ("referral", "Visitors from an AI assistant")],
        required=True, default="crawler")
    purpose = fields.Selection([
        ("training", "AI training"),
        ("search", "AI search"),
        ("user", "Fetch for a user"),
        ("mixed", "Several uses"),
    ], help="AI training: collects pages to train models. AI search: builds the index an AI assistant searches. "
            "Fetch for a user: reads a page because someone asked the assistant about it.")
    ua_token = fields.Char(
        "User agent contains",
        help="Requests whose user agent contains this text (any case) are counted as this bot. "
             "Empty for names that only exist in robots.txt.")
    robots_token = fields.Char(
        "robots.txt name", help="The name this bot obeys in robots.txt. Empty if it cannot be blocked there.")
    ref_hosts = fields.Char(
        "Comes from", help="For AI assistants: comma-separated sites. A visit counts when the page it came from "
                           "(or its utm_source) is one of them.")
    note = fields.Char()
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    visit_ids = fields.One2many("mrj.ai.visit", "bot_id")
    hits_30 = fields.Integer("Requests, last 30 days", compute="_compute_stats")
    last_seen = fields.Datetime(compute="_compute_stats")

    def _compute_stats(self):
        since = fields.Date.subtract(fields.Date.today(), days=30)
        Visit = self.env["mrj.ai.visit"]
        hits = {bot.id: total for bot, total in Visit._read_group(
            [("bot_id", "in", self.ids), ("day", ">=", since)], ["bot_id"], ["hits:sum"])}
        seen = {bot.id: last for bot, last in Visit._read_group(
            [("bot_id", "in", self.ids)], ["bot_id"], ["last_seen:max"])}
        for bot in self:
            bot.hits_30 = hits.get(bot.id, 0)
            bot.last_seen = seen.get(bot.id, False)

    @api.model
    @ormcache()
    def _mrj_matchers(self):
        """(bots, assistants): ((lowercase user agent text, id), ...), ((site, id), ...). Cached; read per request."""
        records = self.sudo().search([])
        bots = tuple((b.ua_token.strip().lower(), b.id) for b in records if b.kind == "crawler" and b.ua_token
                     and b.ua_token.strip())
        sites = tuple((host.strip().lower(), b.id) for b in records if b.kind == "referral"
                      for host in (b.ref_hosts or "").split(",") if host.strip())
        return bots, sites

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        self._mrj_clear_cache()
        return records

    def write(self, vals):
        result = super().write(vals)
        self._mrj_clear_cache()
        return result

    def unlink(self):
        result = super().unlink()
        self._mrj_clear_cache()
        return result

    def _mrj_clear_cache(self):
        transaction = getattr(self.env, "transaction", None)
        if transaction is not None and hasattr(transaction, "invalidate_ormcache"):
            transaction.invalidate_ormcache()  # Odoo 20
        else:
            self.env.registry.clear_cache()  # Odoo 18 and 19

    @api.model
    def _mrj_match_agent(self, user_agent):
        agent = (user_agent or "").lower()
        if not agent:
            return False
        for token, bot_id in self._mrj_matchers()[0]:
            if token in agent:
                return bot_id
        return False

    @api.model
    def _mrj_match_site(self, *hosts):
        """The assistant one of these hosts belongs to: an exact match or a subdomain of a listed site."""
        sites = self._mrj_matchers()[1]
        for host in hosts:
            host = (host or "").lower().strip().rstrip(".")
            if not host:
                continue
            for site, bot_id in sites:
                if host == site or host.endswith("." + site):
                    return bot_id
        return False

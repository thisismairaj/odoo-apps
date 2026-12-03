import logging
from urllib.parse import urlsplit

import werkzeug.exceptions

from odoo import SUPERUSER_ID, api, models
from odoo.http import request

_logger = logging.getLogger(__name__)

MAX_PATH = 500
SKIP_PREFIXES = ("/web/", "/web_editor/", "/html_editor/", "/websocket", "/longpolling/", "/bus/", "/odoo/",
                 "/website/static/", "/mail/", "/discuss/")
SKIP_EXACT = ("/web", "/odoo", "/favicon.ico")


def request_website(env):
    """The website serving this request. Odoo 20 exposes env.website; 18 and 19 use get_current_website()."""
    website = getattr(env, "website", None)
    if website is not None:
        return (website or env["website"].browse(env.context.get("host_id"))
                or env.ref("base.default_website", raise_if_not_found=False))
    return env["website"].get_current_website()


def skipped(path):
    return path in SKIP_EXACT or path.startswith(SKIP_PREFIXES) or "/static/" in path


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _post_dispatch(cls, response):
        result = super()._post_dispatch(response)
        cls._mrj_ai_log(getattr(response, "status_code", None))
        return result

    @classmethod
    def _get_exception_code_values(cls, exception):
        if isinstance(exception, werkzeug.exceptions.NotFound):
            cls._mrj_ai_log(404)
        return super()._get_exception_code_values(exception)

    @classmethod
    def _mrj_ai_log(cls, status):
        """Count a request from an AI bot, or a visitor sent by an AI assistant. Never breaks the page."""
        try:
            httprequest = request.httprequest
            if httprequest.method not in ("GET", "HEAD") or httprequest.environ.get("mrj_ai_seen"):
                return
            httprequest.environ["mrj_ai_seen"] = True  # a 404 can pass both hooks
            path = httprequest.path
            if skipped(path):
                return
            website = request_website(request.env)
            if not website or not website.sudo().mrj_ai_enabled:
                return
            Bot = request.env["mrj.ai.bot"].sudo()
            bot_id = Bot._mrj_match_agent(httprequest.headers.get("User-Agent"))
            if not bot_id:
                referrer_host = urlsplit(httprequest.referrer or "").hostname
                if referrer_host and referrer_host == httprequest.host.split(":")[0]:
                    referrer_host = None  # moving around our own site
                bot_id = Bot._mrj_match_site(referrer_host, httprequest.args.get("utm_source"))
            if not bot_id:
                return
            # A fresh cursor: GET requests may run on a read-only cursor, and 404 pages roll theirs back.
            with request.env.registry.cursor() as cr:
                env = api.Environment(cr, SUPERUSER_ID, {})
                env["mrj.ai.visit"]._mrj_record(website.id, bot_id, path[:MAX_PATH], status)
        except Exception:  # noqa: BLE001 - counting must never break the page
            _logger.warning("AI crawler monitor: could not log %s", request.httprequest.path, exc_info=True)

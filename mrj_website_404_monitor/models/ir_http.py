import fnmatch
import logging

import werkzeug.exceptions

from odoo import SUPERUSER_ID, api, models
from odoo.http import request

_logger = logging.getLogger(__name__)

MAX_URL = 500


def request_website(env):
    """The website serving this request. Odoo 20 exposes env.website; 18 and 19 use get_current_website()."""
    website = getattr(env, "website", None)
    if website is not None:
        return (website or env["website"].browse(env.context.get("host_id"))
                or env.ref("base.default_website", raise_if_not_found=False))
    return env["website"].get_current_website()


def is_ignored(path, patterns):
    return any(fnmatch.fnmatch(path, pattern.strip()) for pattern in (patterns or "").splitlines() if pattern.strip())


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _get_exception_code_values(cls, exception):
        if isinstance(exception, werkzeug.exceptions.NotFound):
            cls._mrj_log_404()
        return super()._get_exception_code_values(exception)

    @classmethod
    def _mrj_log_404(cls):
        """Count this 404. Never lets an error here change the 404 page the visitor gets."""
        try:
            httprequest = request.httprequest
            if httprequest.method not in ("GET", "HEAD"):
                return
            website = request_website(request.env)
            if not website:
                return
            path = httprequest.path[:MAX_URL]
            referrer = (httprequest.referrer or "")[:MAX_URL] or None
            # A fresh cursor: the request's own transaction is rolled back when the error page is rendered.
            with request.env.registry.cursor() as cr:
                env = api.Environment(cr, SUPERUSER_ID, {})
                site = env["website"].browse(website.id)
                if not site.mrj_404_enabled or is_ignored(path, site.mrj_404_ignore):
                    return
                env["mrj.website.404"]._mrj_record(site.id, path, referrer)
        except Exception:  # noqa: BLE001 - logging a 404 must never break the page
            _logger.warning("404 monitor: could not log %s", request.httprequest.path, exc_info=True)

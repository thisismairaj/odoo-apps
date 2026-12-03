import logging
import random

from odoo import SUPERUSER_ID, api, models
from odoo.http import request

_logger = logging.getLogger(__name__)

COOKIE = "mrj_ab_%s"
COOKIE_AGE = 90 * 24 * 3600
BOT_WORDS = ("bot", "crawl", "spider", "slurp")


def request_website(env):
    """The website serving this request. Odoo 20 exposes env.website; 18 and 19 use get_current_website()."""
    website = getattr(env, "website", None)
    if website is not None:
        return (website or env["website"].browse(env.context.get("host_id"))
                or env.ref("base.default_website", raise_if_not_found=False))
    return env["website"].get_current_website()


def goal_reached(path, goal):
    goal = (goal or "").rstrip("/")
    return bool(goal) and (path.rstrip("/") == goal or path.startswith(goal + "/"))


def count(column, test_id):
    """Add one to a counter in its own transaction: page requests may run on a read-only cursor."""
    with request.env.registry.cursor() as cr:
        api.Environment(cr, SUPERUSER_ID, {})["mrj.ab.test"]._mrj_count(test_id, column)


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _serve_page(cls):
        try:
            test, variant, new = cls._mrj_ab_pick()
        except Exception:  # noqa: BLE001 - a broken test must never break the page
            _logger.warning("A/B test: could not pick a version", exc_info=True)
            test = None
        if not test:
            return super()._serve_page()
        if variant == "b":
            response = request.render(test.page_b_id.view_id.id, {"main_object": test.page_a_id})
        else:
            response = super()._serve_page()
        if response:
            # Shared caches (CDNs, proxies) must not hand one visitor's version to everyone.
            response.headers["Cache-Control"] = "private, no-store"
            if new:
                response.set_cookie(COOKIE % test.id, variant, max_age=COOKIE_AGE, httponly=True, samesite="Lax")
                count("views_" + variant, test.id)
        return response

    @classmethod
    def _mrj_ab_pick(cls):
        """(test, "a" or "b", newly assigned) for this request, or (None, None, False)."""
        httprequest = request.httprequest
        if httprequest.method not in ("GET", "HEAD"):
            return None, None, False
        user = request.env.user
        if user._is_internal():
            return None, None, False  # your team always sees page A, so the editor edits the real page
        agent = (httprequest.headers.get("User-Agent") or "").lower()
        if not agent or any(word in agent for word in BOT_WORDS):
            return None, None, False  # search engines always see page A and are not counted
        website = request_website(request.env)
        if not website:
            return None, None, False
        test = request.env["mrj.ab.test"].sudo()._mrj_running_for(website.id, httprequest.path)
        if not test:
            return None, None, False
        cookie = (httprequest.cookies.get(COOKIE % test.id) or "")[:1]
        if cookie in ("a", "b"):
            return test, cookie, False
        return test, "b" if random.random() * 100 < test.split else "a", True

    @classmethod
    def _post_dispatch(cls, response):
        result = super()._post_dispatch(response)
        try:
            cls._mrj_ab_convert(response)
        except Exception:  # noqa: BLE001
            _logger.warning("A/B test: could not count a conversion", exc_info=True)
        return result

    @classmethod
    def _mrj_ab_convert(cls, response):
        httprequest = request.httprequest
        assigned = {}
        for name, value in httprequest.cookies.items():
            if name.startswith("mrj_ab_") and value in ("a", "b") and name[7:].isdigit():
                assigned[int(name[7:])] = value
        if not assigned or httprequest.method not in ("GET", "HEAD") or response is None:
            return
        tests = request.env["mrj.ab.test"].sudo().browse(list(assigned)).exists()
        for test in tests:
            if test.state != "running" or not goal_reached(httprequest.path, test.goal_url):
                continue
            variant = assigned[test.id]
            count("conversions_" + variant, test.id)
            # Counted once per visitor: the cookie now says this visitor already converted.
            response.set_cookie(COOKIE % test.id, variant + "1", max_age=COOKIE_AGE, httponly=True, samesite="Lax")

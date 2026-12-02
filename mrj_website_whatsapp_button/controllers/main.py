import json

from odoo import http
from odoo.http import request

from ..models.whatsapp import current_website

MAX_LEN = 200


class WhatsappButton(http.Controller):
    @http.route("/mrj_wa/click", type="http", auth="public", methods=["POST"], csrf=False, website=True, sitemap=False)
    def click(self, **_kw):
        """Counts one click. Called with navigator.sendBeacon, so it never delays opening WhatsApp."""
        try:
            data = json.loads(request.httprequest.get_data(as_text=True) or "{}")
        except ValueError:
            return request.make_response("", status=204)
        website = current_website(request.env)
        agent = request.env["mrj.whatsapp.agent"].sudo().browse(int(data.get("agent") or 0)).exists()
        if agent and agent.website_id != website:
            agent = agent.browse()
        request.env["mrj.whatsapp.click"].sudo().create({
            "website_id": website.id,
            "agent_id": agent.id or False,
            "page": str(data.get("page") or "")[:MAX_LEN],
            "product": str(data.get("product") or "")[:MAX_LEN] or False,
        })
        return request.make_response("", status=204)

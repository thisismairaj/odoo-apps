from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request


class CodConfirm(http.Controller):

    def _order(self, token):
        if not token or len(token) < 20:
            raise NotFound()
        order = request.env["sale.order"].sudo().search([("mrj_cod_token", "=", token)], limit=1)
        if not order:
            raise NotFound()
        return order

    @http.route("/cod/<string:token>", type="http", auth="public", website=True, sitemap=False)
    def cod_page(self, token, **kw):
        order = self._order(token)
        return request.render("mrj_website_sale_cod_confirm.cod_page", {
            "order": order,
            "token": token,
            "whatsapp_url": order._mrj_cod_whatsapp_url(),
            "just_answered": kw.get("done") == "1",
        })

    @http.route("/cod/<string:token>/answer", type="http", auth="public", methods=["POST"], website=True,
                sitemap=False)
    def cod_answer(self, token, answer="", **kw):
        order = self._order(token)
        if answer in ("yes", "no"):
            order._mrj_cod_answer(answer == "yes", via="link")
        return request.redirect(f"/cod/{token}?done=1", local=True)

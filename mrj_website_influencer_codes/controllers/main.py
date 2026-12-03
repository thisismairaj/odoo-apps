from odoo import http
from odoo.http import request
from odoo.tools import consteq

MAX_ROWS = 50


class InfluencerReport(http.Controller):

    @http.route("/influencer/<int:code_id>/<string:token>", type="http", auth="public", website=True, sitemap=False)
    def influencer_report(self, code_id, token, **kwargs):
        record = request.env["mrj.influencer.code"].sudo().browse(code_id).exists()
        if not record or not record.access_token or not consteq(record.access_token, token):
            raise request.not_found()
        orders = record._mrj_orders()
        rows = [{"date": order.date_order, "amount": record._mrj_amount(order)} for order in orders[:MAX_ROWS]]
        response = request.render("mrj_website_influencer_codes.influencer_page", {
            "record": record, "rows": rows, "more": max(len(orders) - MAX_ROWS, 0),
        })
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["Cache-Control"] = "private, no-store"
        return response

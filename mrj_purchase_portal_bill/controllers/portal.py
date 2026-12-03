from datetime import date

from odoo import http
from odoo.addons.purchase.controllers.portal import CustomerPortal
from odoo.exceptions import AccessError, MissingError
from odoo.http import request
from odoo.tools.translate import LazyTranslate

from ..models.purchase_order import MAX_BILL_BYTES, MAX_UPLOADS_PER_DAY, detect_type

_lt = LazyTranslate(__name__)

# Messages shown on the order page after an upload (?bill=<code>).
MESSAGES = {
    "sent": ("success", _lt("Thank you. We received your bill and will check it against this order.")),
    "file": ("danger", _lt("Please attach your bill as a PDF, PNG or JPG file.")),
    "size": ("danger", _lt("The file is larger than 10 MB. Please send a smaller one.")),
    "ref": ("danger", _lt("Please enter your bill number.")),
    "date": ("danger", _lt("The bill date is not valid. Use the date picker or leave it empty.")),
    "total": ("danger", _lt("The bill total must be a number, for example 1250.50.")),
    "duplicate": ("warning", _lt("We already have a bill with this number from you. If it is a new bill, use its own number.")),
    "limit": ("warning", _lt("Too many uploads for this order today. Please contact your buyer directly.")),
    "closed": ("warning", _lt("Bills can be uploaded only on confirmed purchase orders.")),
}


class PurchasePortalBill(CustomerPortal):

    def _purchase_order_get_page_view_values(self, order, access_token, **kwargs):
        values = super()._purchase_order_get_page_view_values(order, access_token, **kwargs)
        found = MESSAGES.get(kwargs.get("bill") or "")
        values["mrj_bill_message"] = (found[0], str(found[1])) if found else False
        values["mrj_bill_token"] = access_token or ""
        return values

    def _back(self, order, code):
        url = order.get_portal_url(query_string=f"&bill={code}", anchor="mrj_portal_bill")
        return request.redirect(url, local=True)

    @http.route("/my/purchase/<int:order_id>/bill", type="http", auth="public", methods=["POST"], website=True,
                sitemap=False)
    def upload_bill(self, order_id, access_token=None, vendor_ref="", bill_date="", vendor_total="", note="",
                    website_url="", **kw):
        try:
            order = self._document_check_access("purchase.order", order_id, access_token=access_token)
        except (AccessError, MissingError):
            return request.redirect("/my", local=True)
        if website_url:
            return self._back(order, "sent")  # honeypot filled: a bot. Pretend it worked.
        if not order.mrj_portal_can_upload():
            return self._back(order, "closed")

        vendor_ref = (vendor_ref or "").strip()[:64]
        if not vendor_ref:
            return self._back(order, "ref")

        parsed_date = None
        if bill_date:
            try:
                parsed_date = date.fromisoformat(bill_date.strip())
            except ValueError:
                return self._back(order, "date")

        total = None
        if (vendor_total or "").strip():
            try:
                total = float(vendor_total.replace(",", "").strip())
            except ValueError:
                return self._back(order, "total")

        upload = request.httprequest.files.get("bill_file")
        if not upload or not upload.filename:
            return self._back(order, "file")
        data = upload.read(MAX_BILL_BYTES + 1)
        if len(data) > MAX_BILL_BYTES:
            return self._back(order, "size")
        mimetype = detect_type(data)
        if not mimetype:
            return self._back(order, "file")

        if order.mrj_portal_recent_uploads() >= MAX_UPLOADS_PER_DAY:
            return self._back(order, "limit")
        if order.mrj_portal_duplicate_ref(vendor_ref):
            return self._back(order, "duplicate")

        user = request.env.user
        uploader = user.partner_id.display_name if not user._is_public() else order.partner_id.display_name
        order.mrj_create_portal_bill(
            filename=upload.filename[-120:],
            data=data,
            mimetype=mimetype,
            vendor_ref=vendor_ref,
            bill_date=parsed_date,
            vendor_total=total,
            note=(note or "").strip()[:1000],
            uploader=uploader,
        )
        return self._back(order, "sent")


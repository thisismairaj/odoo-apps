from datetime import timedelta

from markupsafe import Markup, escape

from odoo import fields, http
from odoo.http import request
from odoo.tools import plaintext2html

from ..models.maintenance import open_requests_domain

MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_REPORTS_PER_HOUR = 10


class EquipmentQr(http.Controller):

    def _machine(self, token):
        if not token or len(token) < 8:
            return None
        machine = request.env["maintenance.equipment"].sudo().search([("mrj_qr_token", "=", token)], limit=1)
        return machine or None

    def _page(self, machine, **values):
        user = request.env.user
        open_reports = request.env["maintenance.request"].sudo().search(
            [("equipment_id", "=", machine.id), ("mrj_reported_via_qr", "=", True)] + open_requests_domain(request.env),
            limit=5,
        )
        values.update({
            "machine": machine,
            "open_reports": open_reports.mapped("name"),
            "backend_url": f"/web#model=maintenance.equipment&id={machine.id}&view_type=form" if user._is_internal() else False,
            "lang": request.env.lang,
            "page_title": machine.name,
        })
        values.setdefault("values", {})
        return request.render("mrj_maintenance_qr.scan_page", values)

    @http.route("/equipment/<string:token>", type="http", auth="public", methods=["GET"], sitemap=False)
    def scan_page(self, token, sent=None, **kw):
        machine = self._machine(token)
        if not machine:
            return request.render("mrj_maintenance_qr.scan_not_found", {"lang": request.env.lang, "page_title": "Unknown QR code"}, status=404)
        return self._page(machine, sent=bool(sent))

    @http.route("/equipment/<string:token>", type="http", auth="public", methods=["POST"], sitemap=False)
    def report_problem(self, token, problem="", reporter_name="", reporter_contact="", website="", **kw):
        machine = self._machine(token)
        if not machine:
            return request.render("mrj_maintenance_qr.scan_not_found", {"lang": request.env.lang, "page_title": "Unknown QR code"}, status=404)
        redirect = request.redirect(f"/equipment/{token}?sent=1", local=True)
        if website:
            return redirect  # the hidden field was filled: a bot. Pretend it worked.
        if not machine.mrj_qr_accept_reports:
            return self._page(machine)

        form = {"problem": problem, "reporter_name": reporter_name, "reporter_contact": reporter_contact}
        problem = (problem or "").strip()[:2000]
        if not problem:
            return self._page(machine, error="Please say what is wrong.", values=form)

        Request = request.env["maintenance.request"].sudo()
        since = fields.Datetime.now() - timedelta(hours=1)
        recent = Request.search_count([
            ("equipment_id", "=", machine.id), ("mrj_reported_via_qr", "=", True), ("create_date", ">=", since)])
        if recent >= MAX_REPORTS_PER_HOUR:
            return self._page(machine, error="This machine got many reports in the last hour. Please tell the maintenance team directly.", values=form)

        photo = request.httprequest.files.get("photo")
        photo_data = None
        if photo and photo.filename:
            if not (photo.mimetype or "").startswith("image/"):
                return self._page(machine, error="The photo must be an image file.", values=form)
            photo_data = photo.read(MAX_PHOTO_BYTES + 1)
            if len(photo_data) > MAX_PHOTO_BYTES:
                return self._page(machine, error="The photo is larger than 10 MB. Please send a smaller one.", values=form)

        reporter_name = (reporter_name or "").strip()[:100]
        reporter_contact = (reporter_contact or "").strip()[:120]
        first_line = problem.splitlines()[0][:80]
        description = plaintext2html(problem)
        if reporter_name or reporter_contact:
            who = ", ".join(part for part in (reporter_name, reporter_contact) if part)
            description += Markup("<p><em>Reported by %s</em></p>") % escape(who)

        Request = Request.with_company(machine.company_id)
        vals = {
            "name": f"{machine.name}: {first_line}",
            "equipment_id": machine.id,
            "company_id": machine.company_id.id,
            "maintenance_type": "corrective",
            "description": description,
            "owner_user_id": False,
            "mrj_reported_via_qr": True,
            "mrj_reporter_name": reporter_name,
            "mrj_reporter_contact": reporter_contact,
        }
        if machine.maintenance_team_id:
            vals["maintenance_team_id"] = machine.maintenance_team_id.id
        maintenance_request = Request.create(vals)

        if photo_data:
            request.env["ir.attachment"].sudo().create({
                "name": photo.filename[:120],
                "raw": photo_data,
                "res_model": "maintenance.request",
                "res_id": maintenance_request.id,
            })
        return redirect

import base64
import re

from odoo.tests import HttpCase, tagged

# A 1x1 PNG, enough to test the photo upload.
PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


@tagged("post_install", "-at_install")
class TestMaintenanceQr(HttpCase):
    def setUp(self):
        super().setUp()
        self.team = self.env["maintenance.team"].create({"name": "Plant floor team"})
        self.machine = self.env["maintenance.equipment"].create({
            "name": "Test Packing Line", "serial_no": "TST-QR-9042", "maintenance_team_id": self.team.id})

    def _form(self, machine=None):
        machine = machine or self.machine
        html = self.url_open(f"/equipment/{machine.mrj_qr_token}").text
        token = re.search(r'name="csrf_token" value="([^"]+)"', html)
        return html, token and token.group(1)

    def _post(self, data, files=None, machine=None):
        machine = machine or self.machine
        return self.url_open(f"/equipment/{machine.mrj_qr_token}", data=data, files=files, allow_redirects=False)

    def test_each_machine_gets_its_own_code_and_label(self):
        other = self.env["maintenance.equipment"].create({"name": "Forklift"})
        self.assertTrue(self.machine.mrj_qr_token)
        self.assertNotEqual(self.machine.mrj_qr_token, other.mrj_qr_token)
        self.assertTrue(self.machine.mrj_qr_url.endswith("/equipment/" + self.machine.mrj_qr_token))
        self.assertTrue(self.machine._mrj_qr_png().startswith(b"\x89PNG"))
        self.assertTrue(self.machine.mrj_qr_image)
        report = self.env.ref("mrj_maintenance_qr.action_report_qr_labels")
        html = self.env["ir.actions.report"]._render_qweb_html(report.report_name, (self.machine | other).ids)[0].decode()
        self.assertIn("Test Packing Line", html)
        self.assertIn("Forklift", html)
        self.assertEqual(html.count("data:image/png;base64,"), 2)

    def test_scan_page_and_unknown_code(self):
        html, csrf = self._form()
        self.assertIn("Test Packing Line", html)
        self.assertIn("TST-QR-9042", html)
        self.assertTrue(csrf)
        self.assertEqual(self.url_open("/equipment/notarealcode123").status_code, 404)
        old = self.machine.mrj_qr_token
        self.machine.action_mrj_qr_new_code()
        self.assertNotEqual(old, self.machine.mrj_qr_token)
        self.assertEqual(self.url_open(f"/equipment/{old}").status_code, 404)

    def test_report_creates_a_request_with_photo(self):
        _html, csrf = self._form()
        response = self._post(
            {"csrf_token": csrf, "problem": "Belt slipping\nIt started this morning", "reporter_name": "Ali",
             "reporter_contact": "+971 50 123 4567"},
            files={"photo": ("belt.png", PIXEL, "image/png")},
        )
        self.assertEqual(response.status_code, 303)
        req = self.env["maintenance.request"].search([("equipment_id", "=", self.machine.id)])
        self.assertEqual(len(req), 1)
        self.assertEqual(req.name, "Test Packing Line: Belt slipping")
        self.assertTrue(req.mrj_reported_via_qr)
        self.assertEqual(req.maintenance_team_id, self.team)
        self.assertEqual((req.mrj_reporter_name, req.mrj_reporter_contact), ("Ali", "+971 50 123 4567"))
        self.assertIn("It started this morning", req.description)
        photo = self.env["ir.attachment"].search([("res_model", "=", "maintenance.request"), ("res_id", "=", req.id)])
        self.assertEqual(photo.name, "belt.png")
        html, _csrf = self._form()
        self.assertIn("Already reported", html)
        self.assertIn("Belt slipping", html)

    def test_no_report_when_turned_off_or_from_bots(self):
        _html, csrf = self._form()
        self._post({"csrf_token": csrf, "problem": "spam", "website": "http://spam.example"})
        self.machine.mrj_qr_accept_reports = False
        html, csrf_off = self._form()
        self.assertNotIn("Send report", html)
        self._post({"csrf_token": csrf, "problem": "Leaking oil"})
        self.assertFalse(self.env["maintenance.request"].search([("equipment_id", "=", self.machine.id)]))

    def test_rejects_non_image_upload(self):
        _html, csrf = self._form()
        response = self._post({"csrf_token": csrf, "problem": "Noise"}, files={"photo": ("x.exe", b"MZ", "application/octet-stream")})
        self.assertIn("must be an image", response.text)
        self.assertFalse(self.env["maintenance.request"].search([("equipment_id", "=", self.machine.id)]))

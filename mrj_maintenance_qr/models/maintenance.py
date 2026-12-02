import base64
import secrets

from odoo import _, api, fields, models

try:  # Odoo 20 keeps raw bytes in Binary fields, wrapped in BinaryBytes
    from odoo.tools import BinaryBytes
except ImportError:  # Odoo 18 and 19 keep base64
    BinaryBytes = None


def binary_value(raw):
    return BinaryBytes(raw) if BinaryBytes else base64.b64encode(raw)


def new_token():
    """12 random URL-safe characters: the scan page cannot be guessed, only reached from the sticker."""
    return secrets.token_urlsafe(9)


def open_requests_domain(env):
    """Odoo 20 has a state field on requests; 18 and 19 mark done stages and archive requests."""
    if "state" in env["maintenance.request"]._fields:
        return [("state", "not in", ("done", "cancelled"))]
    return [("stage_id.done", "=", False), ("archive", "=", False)]


class MaintenanceEquipment(models.Model):
    _inherit = "maintenance.equipment"

    mrj_qr_token = fields.Char("QR code key", copy=False, index=True, readonly=True)
    mrj_qr_accept_reports = fields.Boolean(
        "Accept problem reports", default=True,
        help="When ticked, anyone who scans the QR code can report a problem. When not, the page only shows the machine.")
    mrj_qr_url = fields.Char("Scan page", compute="_compute_mrj_qr")
    mrj_qr_image = fields.Binary("QR code", compute="_compute_mrj_qr")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("mrj_qr_token"):
                vals["mrj_qr_token"] = new_token()
        return super().create(vals_list)

    @api.depends("mrj_qr_token")
    def _compute_mrj_qr(self):
        for machine in self:
            if machine.mrj_qr_token:
                machine.mrj_qr_url = f"{machine.get_base_url()}/equipment/{machine.mrj_qr_token}"
                machine.mrj_qr_image = binary_value(machine._mrj_qr_png())
            else:
                machine.mrj_qr_url = False
                machine.mrj_qr_image = False

    def _mrj_qr_png(self):
        """The QR code as PNG bytes, or b"" before the record has a key."""
        self.ensure_one()
        if not self.mrj_qr_token:
            return b""
        url = f"{self.get_base_url()}/equipment/{self.mrj_qr_token}"
        return self.env["ir.actions.report"].barcode("QR", url, width=360, height=360)

    def action_mrj_qr_print(self):
        return self.env.ref("mrj_maintenance_qr.action_report_qr_labels").report_action(self)

    def action_mrj_qr_open(self):
        self.ensure_one()
        return {"type": "ir.actions.act_url", "url": self.mrj_qr_url, "target": "new"}

    def action_mrj_qr_new_code(self):
        for machine in self:
            machine.mrj_qr_token = new_token()
            machine.message_post(body=_("New QR code made; the old sticker no longer works."))


class MaintenanceRequest(models.Model):
    _inherit = "maintenance.request"

    mrj_reported_via_qr = fields.Boolean("Reported by QR scan", readonly=True, copy=False)
    mrj_reporter_name = fields.Char("Reported by", copy=False)
    mrj_reporter_contact = fields.Char("Reporter contact", copy=False)

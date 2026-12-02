import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

PIXEL_ID = re.compile(r"^[A-Za-z0-9-]{6,64}$")


class Website(models.Model):
    _inherit = "website"

    mrj_snap_pixel_id = fields.Char("Snap Pixel ID", help="From Snapchat Ads Manager > Events Manager, for example 1a2b3c4d-....")
    mrj_tiktok_pixel_id = fields.Char("TikTok Pixel ID", help="From TikTok Ads Manager > Assets > Events, for example C1ABCDEF2GHIJ3KL4MNO.")

    @api.constrains("mrj_snap_pixel_id", "mrj_tiktok_pixel_id")
    def _mrj_check_pixel_ids(self):
        for website in self:
            for value in (website.mrj_snap_pixel_id, website.mrj_tiktok_pixel_id):
                if value and not PIXEL_ID.match(value.strip()):
                    raise ValidationError(_("A pixel ID may only contain letters, digits and dashes."))

    def _mrj_pixels_need_tracking_data(self):
        """Odoo only builds shop tracking data when Google Analytics is set. Build it for the pixels too."""
        self.ensure_one()
        return bool((self.mrj_snap_pixel_id or self.mrj_tiktok_pixel_id) and not self.google_analytics_key)

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    mrj_snap_pixel_id = fields.Char(related="website_id.mrj_snap_pixel_id", readonly=False)
    mrj_tiktok_pixel_id = fields.Char(related="website_id.mrj_tiktok_pixel_id", readonly=False)

from odoo import fields, models

DEFAULT_IGNORE = "\n".join([
    "*.php",
    "/wp-*",
    "/.env*",
    "/.git*",
    "/cgi-bin/*",
    "*.map",
    "/favicon.ico",
    "/apple-touch-icon*",
])


class Website(models.Model):
    _inherit = "website"

    mrj_404_enabled = fields.Boolean("404 monitor", default=True)
    mrj_404_ignore = fields.Text(
        "Ignore these addresses", default=DEFAULT_IGNORE,
        help="One pattern per line; * matches anything. The defaults skip WordPress and hacking scans "
             "(*.php, /wp-*, /.env) that hit every website.",
    )

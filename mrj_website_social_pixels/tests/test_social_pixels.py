from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestSocialPixels(HttpCase):
    def test_meta_only_when_configured(self):
        website = self.env["website"].search([], order="sequence, id", limit=1)
        website.write({"mrj_snap_pixel_id": False, "mrj_tiktok_pixel_id": False})
        self.assertNotIn("mrj-social-pixels", self.url_open("/shop").text)
        website.write({"mrj_snap_pixel_id": "1a2b3c4d-1111-2222-3333-444455556666", "mrj_tiktok_pixel_id": "C1ABCDEF2GHIJ3KL4MNO"})
        html = self.url_open("/shop").text
        self.assertIn('name="mrj-social-pixels"', html)
        self.assertIn('data-snap="1a2b3c4d-1111-2222-3333-444455556666"', html)
        self.assertIn('data-tiktok="C1ABCDEF2GHIJ3KL4MNO"', html)

    def test_rejects_unsafe_ids(self):
        website = self.env["website"].search([], order="sequence, id", limit=1)
        with self.assertRaises(ValidationError):
            website.mrj_tiktok_pixel_id = "abc'); alert(1); //"

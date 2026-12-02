from odoo.tests import TransactionCase, tagged

from ..models.engine import Matcher

PAGE = (
    '<t t-name="mrj_test_page"><t t-call="website.layout"><div id="wrap" class="oe_structure">'
    '<section class="s_text_block"><p>Call us on 0300 1234567 or <a href="tel:03001234567" title="Call 0300 1234567">'
    "tap here</a>. Tom &amp; Jerry's shop.</p><div class=\"o_div_note\">div tags stay</div></section></div></t></t>"
)


@tagged("post_install", "-at_install")
class TestFindReplace(TransactionCase):
    def setUp(self):
        super().setUp()
        self.website = self.env["website"].search([], order="sequence, id", limit=1)
        view = self.env["ir.ui.view"].create({
            "name": "MRJ test page", "type": "qweb", "key": "mrj_test.page", "arch": PAGE, "website_id": self.website.id})
        self.page = self.env["website.page"].create({"view_id": view.id, "url": "/mrj-test-page", "website_id": self.website.id})
        self.menu = self.env["website.menu"].create({
            "name": "Call 0300 1234567", "url": "/contactus", "website_id": self.website.id,
            "parent_id": self.website.menu_id.id})

    def _run(self, find, replace, **options):
        wizard = self.env["mrj.find.replace.wizard"].create(dict(find=find, replace=replace, website_id=self.website.id, **options))
        wizard.action_preview()
        return wizard

    def test_engine_keeps_markup(self):
        matcher = Matcher("div", "span")
        html = '<div class="x">a div</div>'
        self.assertEqual(matcher.markup(html), ('<div class="x">a span</div>', 1))
        self.assertEqual(Matcher("Tom & Jerry", "T&J").markup("<p>Tom &amp; Jerry</p>"), ("<p>T&amp;J</p>", 1))
        self.assertEqual(Matcher("art", "ART", whole_word=True).text("art start party art"), ("ART start party ART", 2))
        self.assertEqual(Matcher("Art", "X", match_case=True).text("art Art"), ("art X", 1))
        self.assertEqual(Matcher("old.com", "new.com").markup('<a href="https://old.com/x" class="old.com">old.com</a>'),
                         ('<a href="https://new.com/x" class="old.com">new.com</a>', 2))

    def test_preview_replace_and_undo(self):
        wizard = self._run("0300 1234567", "0311 7654321")
        labels = {line.label: line.count for line in wizard.line_ids}
        self.assertEqual(labels.get("Page: MRJ test page"), 2)  # text + title attribute
        self.assertEqual(labels.get("Menu: Call 0300 1234567"), 1)
        self.assertIn("0311 7654321", wizard.line_ids.filtered(lambda l: l.res_model == "ir.ui.view").after)

        wizard.line_ids.filtered(lambda l: l.res_model == "website.menu").selected = False
        action = wizard.action_replace()
        log = self.env["mrj.find.replace.log"].browse(action["res_id"])
        self.assertEqual((log.change_count, log.match_count), (1, 2))
        arch = self.page.view_id.arch_db
        self.assertIn("Call us on 0311 7654321", arch)
        self.assertIn('title="Call 0311 7654321"', arch)
        self.assertIn('class="o_div_note"', arch)
        self.assertEqual(self.menu.name, "Call 0300 1234567")  # unticked, left alone

        log.action_undo()
        self.assertIn("Call us on 0300 1234567", self.page.view_id.arch_db)
        self.assertTrue(log.undone)

    def test_page_title_and_seo(self):
        self.page.write({"name": "About OldBrand", "website_meta_description": "OldBrand sells linen"})
        wizard = self._run("OldBrand", "NewBrand", scope_menus=False)
        self.assertEqual(len(wizard.line_ids.filtered(lambda l: l.label.startswith("Page title"))), 2)
        wizard.action_replace()
        self.assertEqual((self.page.name, self.page.website_meta_description), ("About NewBrand", "NewBrand sells linen"))

    def test_undo_skips_places_edited_since(self):
        wizard = self._run("1234567", "7654321", scope_pages=False)
        log = self.env["mrj.find.replace.log"].browse(wizard.action_replace()["res_id"])
        self.menu.name = "Changed by hand"
        log.action_undo()
        self.assertEqual(self.menu.name, "Changed by hand")

    def test_tags_and_classes_are_never_matched(self):
        wizard = self._run("s_text_block", "broken")
        self.assertFalse(wizard.line_ids)

    def test_product_descriptions_when_shop_installed(self):
        if "website_description" not in self.env["product.template"]._fields:
            self.skipTest("website_sale not installed")
        product = self.env["product.template"].create({
            "name": "MRJ Linen Shirt", "website_description": "<p>Made by OldBrand in Lahore</p>"})
        wizard = self._run("OldBrand", "NewBrand", scope_pages=False, scope_menus=False)
        self.assertEqual(wizard.line_ids.mapped("label"), ["Product: MRJ Linen Shirt"])
        wizard.action_replace()
        self.assertIn("Made by NewBrand", product.website_description)

{
    "name": "Website A/B Test: Split Visitors Between Two Pages",
    "summary": "Free A/B testing for Odoo Community websites: show half your visitors another version of a page, count "
    "who reaches your goal page (thank-you page, cart, order confirmation) and see which version wins.",
    "version": "19.0.1.0.0",
    "category": "Website/Website",
    "author": "Softstribe Ventures",
    "website": "https://softstribe.com",
    "license": "LGPL-3",
    "depends": ["website"],
    "data": [
        "security/ir.model.access.csv",
        "views/ab_test_views.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}

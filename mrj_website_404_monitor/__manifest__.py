{
    "name": "404 Monitor: Find Broken Links and Redirect",
    "summary": "Free 404 log for your Odoo website: every address visitors hit that does not exist, with hits, where they "
    "came from and a suggested page. Fix it with a one-click 301 redirect.",
    "version": "18.0.1.0.0",
    "category": "Website/Website",
    "author": "Softstribe Ventures",
    "website": "https://softstribe.com",
    "license": "LGPL-3",
    "depends": ["website"],
    "data": [
        "security/ir.model.access.csv",
        "views/not_found_views.xml",
        "data/cron.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}

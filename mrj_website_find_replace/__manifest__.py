{
    "name": "Website Find and Replace",
    "summary": "Free find and replace across your Odoo website: pages, header, footer, menus, blog posts and product "
    "descriptions. Preview every match first, tick what to change, and undo it later if needed.",
    "version": "19.0.1.0.0",
    "category": "Website/Website",
    "author": "Softstribe Ventures",
    "website": "https://softstribe.com",
    "license": "LGPL-3",
    "depends": ["website"],
    "data": [
        "security/ir.model.access.csv",
        "views/find_replace_views.xml",
    ],
    "images": ["static/description/main_screenshot.png"],
    "installable": True,
    "application": False,
}

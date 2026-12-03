{
    "name": "Vendor Bill Upload on the Portal",
    "summary": "Free: vendors upload their bill (PDF or photo) on the purchase order page of your portal. Odoo creates "
    "the draft vendor bill, linked to the PO lines, with the file attached, and gives the buyer a to-do to check it.",
    "version": "18.0.1.0.0",
    "category": "Inventory/Purchase",
    "author": "Softstribe Ventures",
    "website": "https://softstribe.com",
    "license": "LGPL-3",
    "depends": ["purchase", "portal"],
    "data": [
        "views/portal_templates.xml",
        "views/account_move_views.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}

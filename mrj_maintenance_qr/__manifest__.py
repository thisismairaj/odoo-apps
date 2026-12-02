{
    "name": "Equipment QR Codes: Scan to Report a Problem",
    "summary": "Free QR code labels for your Maintenance equipment. Anyone scans the sticker with a phone, sees the machine "
    "and reports a breakdown (with a photo) without logging in; Odoo creates the maintenance request for the right team.",
    "version": "19.0.1.0.0",
    "category": "Manufacturing/Maintenance",
    "author": "Softstribe Ventures",
    "website": "https://softstribe.com",
    "license": "LGPL-3",
    "depends": ["maintenance"],
    "data": [
        "views/maintenance_views.xml",
        "views/scan_templates.xml",
        "report/qr_labels.xml",
    ],
    "images": ["static/description/main_screenshot.png"],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}

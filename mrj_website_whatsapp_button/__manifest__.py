{
    "name": "WhatsApp Chat Button with Click Tracking",
    "summary": "Free floating WhatsApp button for your Odoo website: one or more agents, a pre-filled message "
    "(with the product name on shop pages) and a count of clicks per page, so you see which pages bring chats.",
    "version": "19.0.1.0.0",
    "category": "Website/Website",
    "author": "Softstribe Ventures",
    "website": "https://softstribe.com",
    "license": "LGPL-3",
    "depends": ["website"],
    "data": [
        "security/ir.model.access.csv",
        "views/whatsapp_views.xml",
        "views/res_config_settings_views.xml",
        "views/templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "mrj_website_whatsapp_button/static/src/css/whatsapp_button.css",
            "mrj_website_whatsapp_button/static/src/js/whatsapp_button.js",
        ],
    },
    "images": ["static/description/main_screenshot.png"],
    "installable": True,
    "application": False,
}

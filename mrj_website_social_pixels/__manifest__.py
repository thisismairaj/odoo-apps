{
    "name": "Snapchat and TikTok Pixel with eCommerce Events",
    "summary": "Free Snap Pixel and TikTok Pixel for your Odoo website and shop: page views, product views, "
    "add to cart, checkout, payment info and purchases, from the same events Odoo sends to Google Analytics.",
    "version": "20.0.1.0.0",
    "category": "Website/eCommerce",
    "author": "Softstribe Ventures",
    "website": "https://softstribe.com",
    "license": "LGPL-3",
    "depends": ["website_sale"],
    "data": [
        "views/templates.xml",
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "mrj_website_social_pixels/static/src/js/social_pixels.js",
        ],
    },
    "images": ["static/description/main_screenshot.png"],
    "installable": True,
    "application": False,
}

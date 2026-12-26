{
    "name": "COD Order Confirmation: Confirm by Link or WhatsApp",
    "summary": "Free: customers who order with cash on delivery confirm the order from a link in their email, on the "
    "thank-you page or by WhatsApp before you ship. Unconfirmed orders are held in Inventory, with a reminder and a "
    "filter for your team. No SMS provider needed.",
    "version": "18.0.1.0.0",
    "category": "Website/eCommerce",
    "author": "Softstribe Ventures",
    "website": "https://softstribe.com",
    "license": "LGPL-3",
    "depends": ["website_sale", "sale_stock", "payment_custom"],
    "data": [
        "data/mail_template.xml",
        "data/ir_cron.xml",
        "views/payment_provider_views.xml",
        "views/sale_order_views.xml",
        "views/templates.xml",
    ],
    "post_init_hook": "post_init_hook",
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}

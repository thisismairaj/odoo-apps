{
    "name": "AI Crawler Monitor: See Which AI Bots Read Your Site",
    "summary": "Free: see which AI bots (GPTBot, ClaudeBot, PerplexityBot and more) read your Odoo website, which pages "
    "and how often, plus visitors who arrive from ChatGPT, Perplexity, Claude or Gemini. Block any bot in robots.txt.",
    "version": "18.0.1.0.0",
    "category": "Website/Website",
    "author": "Softstribe Ventures",
    "website": "https://softstribe.com",
    "license": "LGPL-3",
    "depends": ["website"],
    "data": [
        "security/ir.model.access.csv",
        "data/ai_bots.xml",
        "data/cron.xml",
        "views/ai_views.xml",
        "views/robots.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}

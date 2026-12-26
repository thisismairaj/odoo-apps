// Icons (256x256) and store banners (1120x560) for the mrj_* Odoo apps, one shared style.
// node app-art.js <outDir> [--install]   (--install also writes into the three odoo-apps branch folders)
const { chromium } = require('playwright-core');
const fs = require('fs');
const path = require('path');

const G = {
  moon: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M3 10h18M8 3v4M16 3v4"/><path d="M9 15.5l2 2 4-4"/>',
  funnel: '<path d="M3 4.5h18l-7 8v5.5l-4 2v-7.5z"/>',
  askai: '<path d="M21 11.5a8.5 8.5 0 0 1-12.3 7.6L3.5 20.5l1.4-4.6A8.5 8.5 0 1 1 21 11.5z"/><path d="M12.2 7.2l1 2.4 2.4 1-2.4 1-1 2.4-1-2.4-2.4-1 2.4-1z" fill="currentColor" stroke="none"/>',
  bag: '<path d="M5 8h14l-1.2 12.5H6.2z"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/><path d="M9.3 14.2l2 2 3.6-3.6"/>',
  target: '<circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r="3.5"/><circle cx="12" cy="12" r="1" fill="currentColor"/><path d="M12 1.8v3M12 19.2v3M1.8 12h3M19.2 12h3"/>',
  whatsapp: '<path d="M20.5 11.5a8.5 8.5 0 0 1-12.4 7.6L3.5 20.5l1.4-4.4A8.5 8.5 0 1 1 20.5 11.5z"/><path d="M8.6 8.4c.1 3.5 3.3 6.8 6.9 7l1.2-1.7-2.2-1.2-1 .9a4.6 4.6 0 0 1-2.4-2.4l.9-1-1.2-2.2z" fill="currentColor" stroke="none"/>',
  qr: '<rect x="3" y="3" width="7" height="7" rx="1.2"/><rect x="14" y="3" width="7" height="7" rx="1.2"/><rect x="3" y="14" width="7" height="7" rx="1.2"/><path d="M14 14h3v3M20.5 14v.01M14 20.5h3M20.5 18v2.5"/>',
  brokenlink: '<path d="M18.8 13.4l1.7-1.7a4.2 4.2 0 0 0-6-6l-1.7 1.7"/><path d="M5.2 10.6l-1.7 1.7a4.2 4.2 0 0 0 6 6l1.7-1.7"/><path d="M8 2v3M2 8h3M16 22v-3M22 16h-3"/>',
  findreplace: '<circle cx="10" cy="10" r="6.5"/><path d="M15 15l5.5 5.5"/><path d="M7 8.6h5.2l-1.6-1.6M13 11.4H7.8l1.6 1.6"/>',
  billupload: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M12 18v-6M9.5 14.5L12 12l2.5 2.5"/>',
  aibot: '<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 4.5V8M9 13v1.2M15 13v1.2M9.5 17h5"/><circle cx="12" cy="3.5" r="1"/><path d="M2 13v3M22 13v3"/>',
  abtest: '<rect x="2.5" y="4" width="8" height="16" rx="1.5"/><rect x="13.5" y="4" width="8" height="16" rx="1.5"/><path d="M4.8 13.5l1.7-5 1.7 5M5.4 11.8h2.2M16 8.5h1.7a1.3 1.3 0 0 1 0 2.6H16zM16 11.1h2a1.3 1.3 0 0 1 0 2.6h-2zM16 8.5v5.2"/>',
  codconfirm: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.6"/><path d="M5.5 9.5v.01M18.5 14.5v.01"/><circle cx="18.5" cy="18.5" r="4" fill="#fff"/><path d="M16.6 18.6l1.3 1.3 2.6-2.6"/>',
  influencer: '<path d="M2.5 11.3V4a1.5 1.5 0 0 1 1.5-1.5h7.3l10.2 10.2-8.8 8.8z"/><circle cx="7.5" cy="7.5" r="1.4"/><path d="M10.5 15.5l5-5M11 11.2h.01M15 15.2h.01"/>',
};

const APPS = [
  { slug: 'mrj_web_dark_mode', title: 'Dark Mode', sub: 'A dark backend for Odoo Community, switched on per user from the user menu', c1: '#1f2937', c2: '#4b5563', glyph: 'moon' },
  { slug: 'mrj_calendly_sync', title: 'Calendly to Calendar', sub: 'Every Calendly booking lands in your Odoo Calendar, with the invitee as a contact', c1: '#1d4ed8', c2: '#3b82f6', glyph: 'calendar' },
  { slug: 'mrj_crm_meta_leads', title: 'Facebook & Instagram Leads to CRM', sub: 'Lead form entries land in Odoo CRM with the campaign, ad set and ad', c1: '#1e40af', c2: '#7c3aed', glyph: 'funnel' },
  { slug: 'mrj_website_ask_ai', title: 'Ask AI About This Product', sub: 'Shoppers open ChatGPT, Perplexity, Claude or Gemini with your product and a buying question', c1: '#6d28d9', c2: '#a855f7', glyph: 'askai' },
  { slug: 'mrj_website_sales_proof', title: 'Honest Sales Popup', sub: 'Shows real recent orders on your shop. Never fake ones', c1: '#c2410c', c2: '#f97316', glyph: 'bag' },
  { slug: 'mrj_website_social_pixels', title: 'Snapchat & TikTok Pixels', sub: "Your Odoo shop's eCommerce events, sent to both ad platforms", c1: '#be185d', c2: '#ec4899', glyph: 'target' },
  { slug: 'mrj_website_whatsapp_button', title: 'WhatsApp Chat Button', sub: 'A floating chat button with a pre-filled message and a click count per page', c1: '#15803d', c2: '#22c55e', glyph: 'whatsapp' },
  { slug: 'mrj_maintenance_qr', title: 'Equipment QR Codes', sub: 'Scan the sticker, report a breakdown with a photo. No login needed', c1: '#0f766e', c2: '#14b8a6', glyph: 'qr' },
  { slug: 'mrj_website_find_replace', title: 'Website Find & Replace', sub: 'Change text on every page, menu, post and product at once. Preview and undo', c1: '#5b3553', c2: '#8f5a84', glyph: 'findreplace' },
  { slug: 'mrj_website_404_monitor', title: '404 Monitor', sub: 'See which broken addresses visitors hit, and fix each one with a one-click redirect', c1: '#991b1b', c2: '#dc2626', glyph: 'brokenlink' },
  { slug: 'mrj_purchase_portal_bill', title: 'Vendor Bill Upload', sub: 'Vendors upload their bill on the purchase order in the portal. You get a linked draft bill', c1: '#1e3a8a', c2: '#2563eb', glyph: 'billupload' },
  { slug: 'mrj_website_ai_crawlers', title: 'AI Crawler Monitor', sub: 'See which AI bots read your site and which visitors ChatGPT, Perplexity or Claude send you', c1: '#3730a3', c2: '#6366f1', glyph: 'aibot' },
  { slug: 'mrj_website_ab_test', title: 'Website A/B Test', sub: 'Show half your visitors a new version of a page and see which one gets more sign-ups', c1: '#0e7490', c2: '#06b6d4', glyph: 'abtest' },
  { slug: 'mrj_website_influencer_codes', title: 'Influencer Codes', sub: 'A discount code and share link per influencer, with the orders, sales and commission each one brings', c1: '#b45309', c2: '#f59e0b', glyph: 'influencer' },
  { slug: 'mrj_website_sale_cod_confirm', title: 'COD Order Confirmation', sub: 'Cash on delivery customers confirm by link or WhatsApp before you ship. No SMS provider needed', c1: '#065f46', c2: '#059669', glyph: 'codconfirm' },
];

const svg = (name, color, size, sw = 2) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" style="color:${color}">${G[name]}</svg>`;

const icon = (a) => `<html><body style="margin:0;background:transparent">
<div style="width:256px;height:256px;border-radius:52px;background:linear-gradient(135deg,${a.c1},${a.c2});display:flex;align-items:center;justify-content:center;position:relative;overflow:hidden">
  <div style="position:absolute;width:300px;height:300px;border-radius:50%;background:rgba(255,255,255,.07);left:-150px;top:-170px"></div>
  ${svg(a.glyph, '#ffffff', 150, 1.9)}
</div></body></html>`;

const banner = (a, tile, css = '') => `<html><head><style>
  body{margin:0;font-family:"Segoe UI",system-ui,sans-serif}
  .b{width:1120px;height:560px;position:relative;overflow:hidden;background:linear-gradient(125deg,${a.c1} 0%,${a.c2} 100%);color:#fff}
  .ring{position:absolute;border-radius:50%;border:2px solid rgba(255,255,255,.10)}
  .tag{display:inline-block;font-size:20px;font-weight:700;letter-spacing:2px;background:rgba(255,255,255,.16);padding:8px 16px;border-radius:999px}
  h1{font-size:${a.title.length > 24 ? 58 : 68}px;line-height:1.08;margin:26px 0 20px;font-weight:800;letter-spacing:-1px}
  p{font-size:27px;line-height:1.35;margin:0;opacity:.92;max-width:560px}
  .pills{position:absolute;left:72px;bottom:58px;display:flex;gap:12px}
  .pill{font-size:20px;font-weight:600;padding:9px 18px;border-radius:999px;background:#fff;color:${a.c1}}
  .pill.o{background:transparent;color:#fff;border:2px solid rgba(255,255,255,.55)}
  .tile{position:absolute;right:86px;top:50%;transform:translateY(-50%);width:300px;height:300px;border-radius:64px;background:#fff;display:flex;align-items:center;justify-content:center;box-shadow:0 30px 60px rgba(0,0,0,.25)}
${css}</style></head><body><div class="b">
  <div class="ring" style="width:620px;height:620px;right:-150px;top:-30px"></div>
  <div class="ring" style="width:440px;height:440px;right:-60px;top:60px"></div>
  <div style="position:absolute;left:72px;top:64px;width:640px">
    <span class="tag">FREE ODOO APP</span>
    <h1>${a.title}</h1>
    <p>${a.sub}</p>
  </div>
  <div class="pills"><span class="pill">Odoo 18 · 19 · 20</span><span class="pill o">Free, LGPL-3</span></div>
  ${tile || `<div class="tile">${svg(a.glyph, a.c1, 190, 1.8)}</div>`}
</div></body></html>`;

module.exports = { APPS, banner, svg };

if (require.main === module) (async () => {
  const out = process.argv[2];
  const install = process.argv.includes('--install');
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch({ executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true });
  const ip = await b.newPage({ viewport: { width: 256, height: 256 } });
  const bp = await b.newPage({ viewport: { width: 1120, height: 560 } });
  for (const a of APPS) {
    await ip.setContent(icon(a)); await ip.screenshot({ path: path.join(out, a.slug + '_icon.png'), omitBackground: true });
    await bp.setContent(banner(a)); await bp.screenshot({ path: path.join(out, a.slug + '_banner.png') });
    if (install) {
      for (const repo of ['odoo-apps', 'odoo-apps-19', 'odoo-apps-18']) {
        const d = `D:/personal/projects/${repo}/${a.slug}/static/description/`;
        if (!fs.existsSync(d)) continue;
        fs.copyFileSync(path.join(out, a.slug + '_icon.png'), d + 'icon.png');
        fs.copyFileSync(path.join(out, a.slug + '_banner.png'), d + 'banner.png');
      }
    }
  }
  // contact sheet: banners at store-card size, icons in a row
  const sheet = await b.newPage({ viewport: { width: 1260, height: 760 } });
  const img = f => 'data:image/png;base64,' + fs.readFileSync(path.join(out, f)).toString('base64');
  await sheet.setContent(`<body style="margin:20px;background:#f4f4f6;font-family:Segoe UI">
    <div style="display:grid;grid-template-columns:repeat(4,298px);gap:14px">${APPS.map(a => `<img src="${img(a.slug + '_banner.png')}" style="width:298px;border-radius:4px">`).join('')}</div>
    <div style="display:flex;gap:14px;margin-top:20px">${APPS.map(a => `<img src="${img(a.slug + '_icon.png')}" style="width:96px">`).join('')}</div></body>`);
  await sheet.screenshot({ path: path.join(out, 'sheet.png') });
  await b.close();
})().catch(e => { console.error('ERR', e.message); process.exit(1); });

// Animated store banners (GIF) for the GIF experiment. Same layout as app-art.js; only the right-hand tile moves.
// node gif-art.js <outDir> [--install]
const { chromium } = require('playwright-core');
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const { APPS, banner, svg } = require('./app-art.js');

const LOOP_MS = 4000, FPS = 12;

const win = (body) => `<div class="win"><div class="bar"><i></i><i></i><i></i></div>${body}</div>`;
const baseCss = `
  .stage{position:absolute;right:60px;top:50%;transform:translateY(-50%);width:400px;height:300px}
  .win{position:absolute;inset:0;border-radius:22px;overflow:hidden;background:#fff;box-shadow:0 30px 60px rgba(0,0,0,.28)}
  .bar{height:34px;background:#ece9ee;display:flex;gap:8px;align-items:center;padding-left:16px}
  .bar i{width:11px;height:11px;border-radius:50%;background:#c9c2c7;display:block}
  .row{height:14px;border-radius:7px;background:#e4e1e6;margin:12px 0}
`;

const ART = {
  mrj_web_dark_mode: {
    css: `
      .layer{position:absolute;inset:34px 0 0 0;display:flex}
      .side{width:96px;padding:16px 12px}.main{flex:1;padding:16px 18px}
      .light{background:#fff}.light .side{background:#f3f1f4}.light .row{background:#e4e1e6}
      .dark{background:#1f2430;animation:flip ${LOOP_MS}ms infinite}.dark .side{background:#161a23}.dark .row{background:#3a4152}
      .dark .row.hi{background:#8b6fb0}.light .row.hi{background:#c7b3d6}
      .knob{position:absolute;right:18px;top:7px;width:44px;height:22px;border-radius:11px;background:#d7d2da}
      .knob b{position:absolute;top:3px;left:3px;width:16px;height:16px;border-radius:50%;background:#fff;animation:knob ${LOOP_MS}ms infinite}
      .knob{animation:track ${LOOP_MS}ms infinite}
      @keyframes flip{0%,30%{opacity:0}40%,80%{opacity:1}90%,100%{opacity:0}}
      @keyframes knob{0%,28%{transform:translateX(0)}36%,80%{transform:translateX(22px)}88%,100%{transform:translateX(0)}}
      @keyframes track{0%,28%{background:#d7d2da}36%,80%{background:#714b67}88%,100%{background:#d7d2da}}`,
    tile: () => {
      const rows = '<div class="row hi" style="width:70%"></div><div class="row"></div><div class="row" style="width:85%"></div><div class="row"></div><div class="row" style="width:60%"></div><div class="row" style="width:90%"></div>';
      const side = '<div class="row hi"></div><div class="row"></div><div class="row"></div><div class="row"></div>';
      return `<div class="stage">${win(`
        <div class="layer light"><div class="side">${side}</div><div class="main">${rows}</div></div>
        <div class="layer dark"><div class="side">${side}</div><div class="main">${rows}</div></div>`)}
        <div class="knob"><b></b></div></div>`;
    },
  },
  mrj_website_sales_proof: {
    css: `
      .shop{position:absolute;inset:34px 0 0 0;display:flex;gap:18px;padding:20px}
      .pic{width:150px;height:170px;border-radius:12px;background:linear-gradient(160deg,#fde2cf,#f7b98f)}
      .info{flex:1}.price{width:40%;height:18px;border-radius:9px;background:#f97316;margin:14px 0}
      .cta{width:70%;height:30px;border-radius:15px;background:#c2410c;margin-top:18px}
      .toast{position:absolute;left:-26px;bottom:22px;width:300px;padding:14px 16px;border-radius:16px;background:#fff;display:flex;gap:12px;align-items:center;
             box-shadow:0 14px 34px rgba(0,0,0,.25);font-family:"Segoe UI",sans-serif;animation:toast ${LOOP_MS}ms infinite}
      .toast .ic{width:44px;height:44px;border-radius:12px;background:#ffedd5;display:flex;align-items:center;justify-content:center;flex:none}
      .toast b{display:block;font-size:16px;color:#1f2328}.toast span{font-size:13px;color:#6a737d}
      @keyframes toast{0%,15%{transform:translateY(130px);opacity:0}25%,75%{transform:translateY(0);opacity:1}85%,100%{transform:translateY(130px);opacity:0}}`,
    tile: (a) => `<div class="stage">${win(`<div class="shop"><div class="pic"></div><div class="info">
        <div class="row" style="width:90%"></div><div class="row" style="width:65%"></div><div class="price"></div>
        <div class="row" style="width:80%"></div><div class="cta"></div></div></div>`)}
        <div class="toast"><div class="ic">${svg('bag', a.c1, 28, 2)}</div><div><b>Someone in Lahore bought this</b><span>A real order, 12 minutes ago</span></div></div></div>`,
  },
};

(async () => {
  const out = process.argv[2];
  const install = process.argv.includes('--install');
  const b = await chromium.launch({ executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true });
  const page = await b.newPage({ viewport: { width: 1120, height: 560 } });
  for (const [slug, art] of Object.entries(ART)) {
    const a = APPS.find(x => x.slug === slug);
    const frames = path.join(out, slug + '_frames');
    fs.rmSync(frames, { recursive: true, force: true }); fs.mkdirSync(frames, { recursive: true });
    await page.setContent(banner(a, art.tile(a), baseCss + art.css));
    const n = Math.round(LOOP_MS / 1000 * FPS);
    for (let i = 0; i < n; i++) {
      await page.evaluate(t => document.getAnimations().forEach(x => { x.pause(); x.currentTime = t; }), i * 1000 / FPS);
      await page.screenshot({ path: path.join(frames, `f${String(i).padStart(3, '0')}.png`) });
    }
    const gif = path.join(out, slug + '_banner.gif');
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(FPS), '-i', path.join(frames, 'f%03d.png'),
      '-vf', 'scale=840:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128[p];[s1][p]paletteuse=dither=none', '-loop', '0', gif]);
    console.log(slug, Math.round(fs.statSync(gif).size / 1024) + ' KB');
    if (install) {
      for (const repo of ['odoo-apps', 'odoo-apps-19', 'odoo-apps-18']) {
        const d = `D:/personal/projects/${repo}/${slug}/static/description/`;
        if (fs.existsSync(d)) fs.copyFileSync(gif, d + 'banner.gif');
      }
    }
  }
  await b.close();
})().catch(e => { console.error('ERR', e.message); process.exit(1); });

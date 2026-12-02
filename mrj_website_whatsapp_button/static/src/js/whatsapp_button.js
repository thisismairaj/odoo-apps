// WhatsApp chat button: builds the wa.me link with a pre-filled message and counts the click.
// Plain DOM code (no framework widget), so the same file runs on Odoo 18, 19 and 20.

function productName() {
    const detail = document.querySelector("#product_detail, #product_details");
    if (!detail) {
        return "";
    }
    const title = document.querySelector("#product_details h1, #product_detail h1, h1[itemprop='name']");
    return (title?.textContent || "").trim();
}

function fill(template, values) {
    return (template || "").replace(/\{(page|url|product)\}/g, (_match, key) => values[key] || "");
}

export function buildMessage(box) {
    const product = productName();
    const values = { page: document.title, url: window.location.href, product };
    const template = product && box.dataset.productMessage ? box.dataset.productMessage : box.dataset.message;
    return { text: fill(template, values).trim(), product };
}

function openChat(box, agent) {
    const { text, product } = buildMessage(box);
    const payload = JSON.stringify({ agent: agent.id, page: window.location.pathname, product });
    try {
        navigator.sendBeacon("/mrj_wa/click", new Blob([payload], { type: "application/json" }));
    } catch {
        // Counting is a bonus; never block the chat.
    }
    const url = `https://wa.me/${agent.phone}${text ? `?text=${encodeURIComponent(text)}` : ""}`;
    window.open(url, "_blank", "noopener");
}

function setup() {
    const box = document.getElementById("mrj_wa_button");
    if (!box || box.dataset.ready) {
        return;
    }
    box.dataset.ready = "1";
    let agents = [];
    try {
        agents = JSON.parse(box.dataset.agents || "[]").filter((agent) => /^\d{8,15}$/.test(agent.phone));
    } catch {
        return;
    }
    if (!agents.length) {
        box.remove();
        return;
    }
    const menu = box.querySelector(".mrj-wa-menu");
    for (const agent of agents) {
        const item = document.createElement("button");
        item.type = "button";
        item.className = "mrj-wa-agent";
        item.textContent = agent.name;
        item.addEventListener("click", () => {
            menu.classList.add("d-none");
            openChat(box, agent);
        });
        menu.appendChild(item);
    }
    box.querySelector(".mrj-wa-btn").addEventListener("click", () => {
        if (agents.length === 1) {
            openChat(box, agents[0]);
        } else {
            menu.classList.toggle("d-none");
        }
    });
    document.addEventListener("click", (ev) => {
        if (!box.contains(ev.target)) {
            menu.classList.add("d-none");
        }
    });
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setup);
} else {
    setup();
}

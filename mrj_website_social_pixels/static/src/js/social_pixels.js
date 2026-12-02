import publicWidget from "@web/legacy/js/public/public_widget";
import "@website_sale/js/website_sale_tracking";

// Odoo's shop already describes every step for Google Analytics (view_item, add_to_cart, begin_checkout,
// add_payment_info, purchase...). We forward the same events to the Snap and TikTok pixels.

const meta = document.querySelector('meta[name="mrj-social-pixels"]');
const SAFE_ID = /^[A-Za-z0-9-]{6,64}$/;
const snapId = SAFE_ID.test(meta?.dataset.snap || "") ? meta.dataset.snap : "";
const tiktokId = SAFE_ID.test(meta?.dataset.tiktok || "") ? meta.dataset.tiktok : "";

// Every forwarded event is also kept here, so a shop owner can check it in the browser console.
window.mrjSocialPixelEvents = window.mrjSocialPixelEvents || [];

function loadSnap(id) {
    if (window.snaptr) {
        return;
    }
    const snaptr = (window.snaptr = function () {
        snaptr.handleRequest ? snaptr.handleRequest.apply(snaptr, arguments) : snaptr.queue.push(arguments);
    });
    snaptr.queue = [];
    const script = document.createElement("script");
    script.async = true;
    script.src = "https://sc-static.net/scevent.min.js";
    document.head.appendChild(script);
    snaptr("init", id, {});
    snaptr("track", "PAGE_VIEW");
}

function loadTiktok(id) {
    if (window.ttq) {
        return;
    }
    const ttq = (window.ttq = []);
    window.TiktokAnalyticsObject = "ttq";
    ttq.methods = ["page", "track", "identify", "instances", "debug", "on", "off", "once", "ready", "alias",
        "group", "enableCookie", "disableCookie", "holdConsent", "revokeConsent", "grantConsent"];
    ttq.setAndDefer = function (target, method) {
        target[method] = function () {
            target.push([method].concat(Array.prototype.slice.call(arguments, 0)));
        };
    };
    for (const method of ttq.methods) {
        ttq.setAndDefer(ttq, method);
    }
    ttq.instance = function (name) {
        const instance = ttq._i[name] || [];
        for (const method of ttq.methods) {
            ttq.setAndDefer(instance, method);
        }
        return instance;
    };
    ttq.load = function (pixelId, options) {
        const url = "https://analytics.tiktok.com/i18n/pixel/events.js";
        ttq._i = ttq._i || {};
        ttq._i[pixelId] = [];
        ttq._i[pixelId]._u = url;
        ttq._t = ttq._t || {};
        ttq._t[pixelId] = +new Date();
        ttq._o = ttq._o || {};
        ttq._o[pixelId] = options || {};
        const script = document.createElement("script");
        script.async = true;
        script.src = `${url}?sdkid=${pixelId}&lib=ttq`;
        document.head.appendChild(script);
    };
    ttq.load(id);
    ttq.page();
}

if (snapId) {
    loadSnap(snapId);
}
if (tiktokId) {
    loadTiktok(tiktokId);
}

const SNAP_EVENTS = {
    view_item: "VIEW_CONTENT",
    add_to_cart: "ADD_CART",
    begin_checkout: "START_CHECKOUT",
    add_payment_info: "ADD_BILLING",
    purchase: "PURCHASE",
    add_to_wishlist: "ADD_TO_WISHLIST",
};
const TIKTOK_EVENTS = {
    view_item: "ViewContent",
    add_to_cart: "AddToCart",
    begin_checkout: "InitiateCheckout",
    add_payment_info: "AddPaymentInfo",
    purchase: "CompletePayment",
    add_to_wishlist: "AddToWishlist",
};

function summary(params) {
    const items = Array.isArray(params?.items) ? params.items : [];
    const quantity = items.reduce((total, item) => total + (Number(item.quantity) || 1), 0);
    const value = Number(params?.value ?? items.reduce((total, item) => total + (Number(item.price) || 0), 0));
    return { items, quantity, value: Math.round(value * 100) / 100, currency: params?.currency };
}

export function forwardShopEvent(name, params) {
    const snapEvent = SNAP_EVENTS[name];
    const tiktokEvent = TIKTOK_EVENTS[name];
    if (!snapEvent && !tiktokEvent) {
        return;
    }
    const { items, quantity, value, currency } = summary(params);
    const record = { name, value, currency };
    if (snapId && snapEvent) {
        const data = { price: value, currency, item_ids: items.map((item) => String(item.item_id)), number_items: quantity };
        if (items[0]?.item_category) {
            data.item_category = items[0].item_category;
        }
        if (name === "purchase" && params?.transaction_id) {
            data.transaction_id = String(params.transaction_id);
        }
        window.snaptr("track", snapEvent, data);
        record.snap = snapEvent;
    }
    if (tiktokId && tiktokEvent) {
        const data = {
            contents: items.map((item) => ({
                content_id: String(item.item_id),
                content_name: item.item_name,
                quantity: Number(item.quantity) || 1,
                price: Number(item.price) || 0,
            })),
            content_type: "product",
            value,
            currency,
        };
        if (name === "purchase" && params?.transaction_id) {
            data.order_id = String(params.transaction_id);
        }
        window.ttq.track(tiktokEvent, data);
        record.tiktok = tiktokEvent;
    }
    window.mrjSocialPixelEvents.push(record);
}

publicWidget.registry.websiteSaleTracking.include({
    _trackGA(...args) {
        this._super(...args);
        if (args[0] === "event" && (snapId || tiktokId)) {
            try {
                forwardShopEvent(args[1], args[2]);
            } catch {
                // A pixel problem must never break the shop.
            }
        }
    },
});

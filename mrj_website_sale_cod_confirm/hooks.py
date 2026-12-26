def post_init_hook(env):
    """Turn confirmation on for Odoo's own Cash on Delivery providers (19.0 and later)."""
    Provider = env["payment.provider"]
    selection = dict(Provider._fields["custom_mode"].selection) if "custom_mode" in Provider._fields else {}
    if "cash_on_delivery" in selection:
        Provider.search([("custom_mode", "=", "cash_on_delivery")]).write({"mrj_cod_confirm": True})

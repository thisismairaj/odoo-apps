from .models.maintenance import new_token


def post_init_hook(env):
    """Give every existing machine its own QR key (a field default would give them all the same one)."""
    equipment = env["maintenance.equipment"].with_context(active_test=False).search([("mrj_qr_token", "=", False)])
    for machine in equipment:
        machine.mrj_qr_token = new_token()

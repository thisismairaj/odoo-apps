from odoo import models


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    def _post_process(self):
        result = super()._post_process()
        txs = self.filtered(lambda tx: tx.state == "pending" and tx.provider_id.mrj_cod_confirm)
        for tx in txs:
            tx.sale_order_ids.filtered(lambda so: not so.mrj_cod_state and so.state != "cancel")._mrj_cod_request(
                tx.provider_id
            )
        return result

import base64

from odoo import api, models


class ReportQrLabels(models.AbstractModel):
    _name = "report.mrj_maintenance_qr.report_qr_labels"
    _description = "Equipment QR labels"

    @api.model
    def _get_report_values(self, docids, data=None):
        machines = self.env["maintenance.equipment"].browse(docids)
        labels = [
            {"machine": machine, "qr": "data:image/png;base64," + base64.b64encode(machine._mrj_qr_png()).decode()}
            for machine in machines if machine.mrj_qr_token
        ]
        rows = [labels[i:i + 3] for i in range(0, len(labels), 3)]
        return {"doc_ids": docids, "doc_model": "maintenance.equipment", "docs": machines, "rows": rows}

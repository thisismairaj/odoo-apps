from markupsafe import Markup

from odoo import _, fields, models

ACCEPTED_TYPES = {
    "application/pdf": b"%PDF",
    "image/png": b"\x89PNG",
    "image/jpeg": b"\xff\xd8\xff",
}
MAX_BILL_BYTES = 10 * 1024 * 1024
MAX_UPLOADS_PER_DAY = 5


def detect_type(data):
    for mimetype, magic in ACCEPTED_TYPES.items():
        if data.startswith(magic):
            return mimetype
    return None


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    mrj_portal_bill_ids = fields.One2many("account.move", "mrj_portal_order_id", "Bills uploaded by the vendor")

    def mrj_portal_can_upload(self):
        self.ensure_one()
        return self.state in ("purchase", "done")

    def mrj_portal_bills(self):
        return self.sudo().mrj_portal_bill_ids.sorted("id", reverse=True)

    def _mrj_bill_line_vals(self):
        """Bill lines for the order, as Odoo's own "Create Bill" would make them.

        Lines with a quantity still to bill (by the product's control policy) are used. When
        nothing is billable yet (goods not received), the lines use the ordered quantity not yet
        billed, so the draft matches what the vendor is claiming. The lines keep their
        purchase_line_id, so the bill shows on the order and Odoo's matching works as usual.
        Returns (lines, used_ordered_qty).
        """
        product_lines = self.order_line.filtered(lambda l: not l.display_type)
        billable = product_lines.filtered(lambda l: l.qty_to_invoice > 0)
        used_ordered = not billable
        if used_ordered:
            billable = product_lines.filtered(lambda l: l.product_qty - l.qty_invoiced > 0)
        lines = []
        sequence = 10
        for line in billable:
            vals = line._prepare_account_move_line()
            if used_ordered:
                vals["quantity"] = line.product_qty - line.qty_invoiced
            vals["sequence"] = sequence
            sequence += 1
            lines.append((0, 0, vals))
        return lines, used_ordered

    def mrj_create_portal_bill(self, filename, data, mimetype, vendor_ref, bill_date=None, vendor_total=None,
                               note="", uploader=None):
        """Create a draft vendor bill from a file the vendor uploaded. Runs as superuser; callers check access."""
        self.ensure_one()
        order = self.sudo().with_company(self.company_id)
        vals = order._prepare_invoice()
        line_vals, used_ordered = order._mrj_bill_line_vals()
        vals.update({
            "move_type": "in_invoice",
            "ref": vendor_ref,
            "invoice_line_ids": line_vals,
            "mrj_portal_upload": True,
            "mrj_portal_order_id": order.id,
        })
        if bill_date:
            vals["invoice_date"] = bill_date
        bill = order.env["account.move"].with_context(default_move_type="in_invoice").create(vals)
        attachment = order.env["ir.attachment"].create({
            "name": filename,
            "raw": data,
            "mimetype": mimetype,
            "res_model": "account.move",
            "res_id": bill.id,
        })
        if "message_main_attachment_id" in bill._fields:
            bill.message_main_attachment_id = attachment

        who = uploader or order.partner_id.display_name
        details = Markup("<li>%s: %s</li>") % (_("Bill number"), vendor_ref)
        if vendor_total is not None:
            details += Markup("<li>%s: %s</li>") % (_("Total stated by the vendor"), vendor_total)
        if note:
            details += Markup("<li>%s: %s</li>") % (_("Note"), note)
        if used_ordered:
            details += Markup("<li>%s</li>") % _(
                "Nothing was received on the order yet, so the lines use the ordered quantities.")
        bill.message_post(
            body=Markup("<p>%s</p><ul>%s</ul>") % (_("Uploaded on the portal by %s for %s.", who, order.name), details),
            attachment_ids=attachment.ids,
        )
        order.message_post(
            body=Markup("<p>%s %s</p>") % (
                _("%(who)s uploaded bill %(ref)s on the portal. Draft bill:", who=who, ref=vendor_ref),
                bill._get_html_link(),
            ),
        )
        buyer = order.user_id
        if buyer and buyer.active and not buyer.share:
            bill.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=buyer.id,
                summary=_("Check the bill uploaded by the vendor"),
                note=_("Compare the vendor's file with the order and set the quantities before posting."),
            )
        return bill

    def mrj_portal_recent_uploads(self):
        since = fields.Datetime.subtract(fields.Datetime.now(), days=1)
        return self.env["account.move"].sudo().search_count([
            ("mrj_portal_order_id", "=", self.id), ("create_date", ">=", since)])

    def mrj_portal_duplicate_ref(self, vendor_ref):
        partner = self.partner_id.commercial_partner_id
        return bool(self.env["account.move"].sudo().search_count([
            ("move_type", "in", ("in_invoice", "in_refund")),
            ("commercial_partner_id", "=", partner.id),
            ("ref", "=ilike", vendor_ref),
            ("state", "!=", "cancel"),
            ("company_id", "=", self.company_id.id),
        ]))


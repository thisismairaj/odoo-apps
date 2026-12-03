import re
import uuid

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,40}$")


class InfluencerCode(models.Model):
    _name = "mrj.influencer.code"
    _description = "Influencer discount code"
    _order = "active desc, name"

    name = fields.Char("Influencer", required=True)
    partner_id = fields.Many2one("res.partner", "Contact")
    code = fields.Char(required=True, help="What shoppers type at checkout, e.g. SARAH10. Letters, digits, - and _.")
    discount = fields.Float("Discount (%)", default=10.0, required=True)
    commission = fields.Float("Commission (%)", help="Share of the revenue (untaxed, after the discount) you pay the "
                                                    "influencer. Leave 0 if you do not pay commission.")
    website_id = fields.Many2one("website", help="Leave empty to accept the code on every website.")
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related="company_id.currency_id")
    active = fields.Boolean(default=True)
    program_id = fields.Many2one("loyalty.program", "Discount program", readonly=True, copy=False,
                                 ondelete="restrict")
    access_token = fields.Char(copy=False, readonly=True, default=lambda self: uuid.uuid4().hex)
    note = fields.Text()

    order_count = fields.Integer("Orders", compute="_compute_stats")
    revenue = fields.Monetary(compute="_compute_stats", help="Untaxed total of confirmed orders that used the code.")
    commission_amount = fields.Monetary("Commission due", compute="_compute_stats")
    last_order_date = fields.Datetime("Last order", compute="_compute_stats")
    share_url = fields.Char("Share link", compute="_compute_urls",
                            help="Opening this link adds the code to the visitor's cart.")
    report_url = fields.Char("Private report link", compute="_compute_urls",
                             help="Send this to the influencer: a page with their own numbers, no login needed.")

    @api.constrains("code")
    def _check_code(self):
        for record in self:
            if not CODE_RE.match(record.code or ""):
                raise ValidationError(_("The code must be 3 to 40 letters, digits, - or _ (no spaces)."))

    @api.constrains("discount", "commission")
    def _check_percentages(self):
        for record in self:
            if not 0 < record.discount <= 100 or not 0 <= record.commission <= 100:
                raise ValidationError(_("The discount must be above 0 and at most 100%, the commission 0 to 100%."))

    def _compute_urls(self):
        for record in self:
            website = record.website_id or self.env["website"].search(
                [("company_id", "in", (record.company_id.id, False))], order="sequence, id", limit=1)
            base = (website or record).get_base_url()
            record.share_url = f"{base}/coupon/{record.code}" if record.code else False
            record.report_url = f"{base}/influencer/{record.id}/{record.access_token}" if record.id else False

    def _mrj_orders(self):
        self.ensure_one()
        if not self.program_id:
            return self.env["sale.order"]
        lines = self.env["sale.order.line"].sudo().search([
            ("reward_id", "in", self.program_id.with_context(active_test=False).reward_ids.ids),
            ("order_id.state", "=", "sale"),
        ])
        return lines.order_id.sorted("date_order", reverse=True)

    def _mrj_amount(self, order):
        return order.currency_id._convert(order.amount_untaxed, self.currency_id, self.company_id,
                                          order.date_order or fields.Date.today())

    def _compute_stats(self):
        for record in self:
            orders = record._mrj_orders()
            record.order_count = len(orders)
            record.revenue = sum(record._mrj_amount(order) for order in orders)
            record.commission_amount = record.revenue * record.commission / 100
            record.last_order_date = orders[:1].date_order

    def _mrj_program_vals(self):
        self.ensure_one()
        return {
            "name": _("Influencer: %s", self.name),
            "program_type": "promo_code",
            "applies_on": "current",
            "trigger": "with_code",
            "company_id": self.company_id.id,
            "website_id": self.website_id.id,
            "active": self.active,
        }

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for record in records:
            program = self.env["loyalty.program"].sudo().create({
                **record._mrj_program_vals(),
                "rule_ids": [(0, 0, {"mode": "with_code", "code": record.code, "minimum_qty": 0})],
                "reward_ids": [(0, 0, {"reward_type": "discount", "discount_applicability": "order",
                                       "discount_mode": "percent", "discount": record.discount})],
            })
            record.program_id = program
        return records

    def write(self, vals):
        result = super().write(vals)
        if {"name", "code", "discount", "website_id", "active", "company_id"} & set(vals):
            for record in self.filtered("program_id"):
                program = record.program_id.sudo().with_context(active_test=False)
                program.write(record._mrj_program_vals())
                program.rule_ids.write({"code": record.code, "active": record.active})
                program.reward_ids.filtered(lambda r: r.reward_type == "discount").write({"discount": record.discount})
        return result

    def unlink(self):
        programs = self.mapped("program_id").sudo()
        result = super().unlink()
        for program in programs.with_context(active_test=False):
            used = self.env["sale.order.line"].sudo().search_count([("reward_id", "in", program.reward_ids.ids)])
            program.active = False  # orders may still point at it; Odoo only deletes archived programs
            if not used:
                program.unlink()
        return result

    def action_new_token(self):
        for record in self:
            record.access_token = uuid.uuid4().hex
        return True

    def action_view_orders(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Orders with %s", self.code),
            "res_model": "sale.order",
            "view_mode": "list,form",
            "domain": [("id", "in", self._mrj_orders().ids)],
        }

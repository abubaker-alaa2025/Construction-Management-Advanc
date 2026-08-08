from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    job_cost_sheet_id = fields.Many2one(
        'job.cost.sheet', string='Job Cost Sheet',
        index=True, copy=True,
    )
    job_cost_line_id = fields.Many2one(
        'job.cost.line', string='Cost Line',
        domain="[('cost_sheet_id','=',job_cost_sheet_id)]",
        copy=True,
    )


    def _sync_actual_vendor_qty(self):
        """Recompute actual_vendor_qty for all linked cost lines."""
        cost_lines = self.mapped('job_cost_line_id').filtered('id')
        for cl in cost_lines:
            total = sum(
                self.env['account.move.line'].search([
                    ('job_cost_line_id', '=', cl.id),
                    ('move_id.state', '=', 'posted'),
                    ('move_id.move_type', 'in', ['in_invoice', 'in_refund']),
                ]).mapped('quantity')
            )
            cl.sudo().write({'actual_vendor_qty': total})

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.filtered(
            lambda l: l.job_cost_line_id and l.move_id.state == 'posted'
        )._sync_actual_vendor_qty()
        return records

    def write(self, vals):
        res = super().write(vals)
        if any(k in vals for k in ('quantity', 'job_cost_line_id')):
            self.filtered('job_cost_line_id')._sync_actual_vendor_qty()
        return res


class AccountMove(models.Model):
    _inherit = 'account.move'

    # The cost sheet's `total_invoiced_amount` field depends on the chain
    #     cost_sheet → estimation_ids.sale_order_id.invoice_ids.state
    # but Odoo's reverse-dependency tracking fails on this path because
    # `sale.order.invoice_ids` is a NON-STORED computed Many2many. As a
    # result, posting / un-posting / cancelling a customer invoice does
    # not auto-recompute the cost sheet revenue.
    #
    # Fix: explicit override of action_post / button_draft / button_cancel
    # to walk back from the move to the cost sheet and force recompute.
    def _get_construction_cost_sheets(self):
        """Return cost sheets impacted by these customer invoices.

        Tries TWO independent paths to find the linked sale orders:

        Path A (primary):
            move → invoice_line_ids.sale_line_ids.order_id
            Works when the invoice was created from an SO via the standard
            "Create Invoice" wizard, which populates sale_line_ids.

        Path B (fallback):
            move.invoice_origin → sale.order.name
            Catches edge cases where sale_line_ids is empty (manual invoice
            referencing the SO only by name, credit notes copied without the
            relation, etc.).

        Then walks: sale_orders → job.estimation (via sale_order_id)
                                → job.cost.sheet (via cost_sheet_id).
        """
        customer_moves = self.filtered(
            lambda m: m.move_type in ('out_invoice', 'out_refund')
        )
        if not customer_moves:
            return self.env['job.cost.sheet']

        sale_orders = self.env['sale.order']

        # ── Path A: through stored invoice line → SO line relation ────────
        sale_orders |= customer_moves.invoice_line_ids.sale_line_ids.order_id

        # ── Path B: through invoice_origin (SO name lookup) ───────────────
        origins = [o for o in customer_moves.mapped('invoice_origin') if o]
        if origins:
            sale_orders |= self.env['sale.order'].search(
                [('name', 'in', origins)]
            )

        if not sale_orders:
            _logger.info(
                "[CM revenue] moves=%s: no linked sale.order found via "
                "either invoice_line_ids.sale_line_ids or invoice_origin",
                customer_moves.ids,
            )
            return self.env['job.cost.sheet']

        estimations = self.env['job.estimation'].search([
            ('sale_order_id', 'in', sale_orders.ids),
        ])
        cost_sheets = estimations.mapped('cost_sheet_id')
        _logger.info(
            "[CM revenue] moves=%s → SOs=%s → estimations=%s → cost_sheets=%s",
            customer_moves.ids, sale_orders.ids,
            estimations.ids, cost_sheets.ids,
        )
        return cost_sheets

    def _trigger_construction_revenue_recompute(self):
        """Force-recompute revenue on any cost sheets these moves affect."""
        cost_sheets = self._get_construction_cost_sheets()
        if cost_sheets:
            cost_sheets._compute_profit_margin()
            # Ensure the new values are written before the transaction ends
            # so the form view reads the updated stored value on next read.
            cost_sheets.flush_recordset([
                'total_invoiced_amount', 'profit_margin',
                'has_invoiced_income', 'profit_margin_display',
            ])
            _logger.info(
                "[CM revenue] recomputed %s cost sheet(s); "
                "new totals: %s",
                len(cost_sheets),
                [(cs.id, cs.total_invoiced_amount) for cs in cost_sheets],
            )

    def action_post(self):
        res = super().action_post()
        # Existing — sync vendor bill qty into matching cost lines.
        self.mapped('invoice_line_ids').filtered(
            'job_cost_line_id'
        )._sync_actual_vendor_qty()
        # New — refresh project revenue on the linked cost sheets.
        self._trigger_construction_revenue_recompute()
        return res

    def button_draft(self):
        res = super().button_draft()
        self._trigger_construction_revenue_recompute()
        return res

    def button_cancel(self):
        res = super().button_cancel()
        self._trigger_construction_revenue_recompute()
        return res

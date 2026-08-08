from odoo import models, fields, api


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    job_cost_sheet_id = fields.Many2one(
        'job.cost.sheet', string='Job Cost Sheet',
        index=True, copy=True,
    )
    job_cost_line_id = fields.Many2one(
        'job.cost.line', string='Cost Line',
        domain="[('cost_sheet_id','=',job_cost_sheet_id)]",
        copy=True,
    )


    # ─── Copy fields to invoice lines ─────────────────────────────────────────
    def _prepare_account_move_line(self, move=False):
        vals = super()._prepare_account_move_line(move)
        vals['job_cost_sheet_id'] = self.job_cost_sheet_id.id or False
        vals['job_cost_line_id'] = self.job_cost_line_id.id or False
        return vals


    # ─── Update Actual Purchase Qty on cost line ───────────────────────────────
    def _sync_actual_purchase_qty(self):
        """Recompute actual_purchase_qty for all linked cost lines."""
        cost_lines = self.mapped('job_cost_line_id').filtered('id')
        for cl in cost_lines:
            total = sum(
                self.env['purchase.order.line'].search([
                    ('job_cost_line_id', '=', cl.id),
                    ('order_id.state', 'in', ['purchase', 'done']),
                ]).mapped('product_qty')
            )
            cl.sudo().write({'actual_purchase_qty': total})

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._sync_actual_purchase_qty()
        return records

    def write(self, vals):
        res = super().write(vals)
        if any(k in vals for k in ('product_qty', 'job_cost_line_id', 'order_id')):
            self._sync_actual_purchase_qty()
        return res

    # Mirrors the warning that already exists on material.requisition.line so
    # that Purchase Orders created MANUALLY (i.e. not via a requisition flow)
    # also surface a non-blocking dialog when the ordered quantity for a
    # given product exceeds the planned quantity on the linked Cost Sheet.
    #
    # Compares this line's product_qty against the planned_qty for the same
    # product on the Cost Sheet (summed across material lines for that
    # product), minus what's already ordered on OTHER non-cancelled PO
    # lines linked to the same Cost Sheet.
    #
    # Behaviour: WARNING dialog only — user can dismiss and continue.
    @api.onchange('product_qty', 'product_id', 'job_cost_sheet_id',
                  'job_cost_line_id')
    def _onchange_check_cost_sheet_qty(self):
        # Skip if any required input is missing.
        if (not self.job_cost_sheet_id
                or not self.product_id
                or not self.product_qty
                or self.product_qty <= 0):
            return

        # ── Planned qty on the Cost Sheet for this product ─────────────
        # Sum across every material cost line referencing the same
        # product. Labour / overhead lines are ignored because POs are
        # for purchasable goods.
        cost_lines = self.job_cost_sheet_id.cost_line_ids.filtered(
            lambda l: (
                l.line_type == 'material'
                and l.product_id
                and l.product_id.id == self.product_id.id
            )
        )
        planned_qty = sum(cost_lines.mapped('planned_qty'))

        # Product not budgeted on this Cost Sheet at all.
        if planned_qty <= 0:
            return {
                'warning': {
                    'title': 'Product Not Planned',
                    'message': (
                        f"The product '{self.product_id.display_name}' is "
                        f"not planned in cost sheet "
                        f"'{self.job_cost_sheet_id.display_name}'.\n"
                        f"You may continue, but this purchase does not "
                        f"match any line on the Cost Sheet."
                    ),
                }
            }

        # ── Already ordered on OTHER non-cancelled PO lines ────────────
        # Cancelled POs release their quantity back to the budget.
        # Exclude THIS line itself when editing an existing record.
        domain = [
            ('product_id', '=', self.product_id.id),
            ('job_cost_sheet_id', '=', self.job_cost_sheet_id.id),
            ('order_id.state', '!=', 'cancel'),
        ]
        if self._origin and self._origin.id:
            domain.append(('id', '!=', self._origin.id))

        other_lines = self.env['purchase.order.line'].search(domain)
        already_ordered = sum(other_lines.mapped('product_qty'))

        total_ordered = already_ordered + self.product_qty

        if total_ordered > planned_qty:
            excess = total_ordered - planned_qty
            uom_name = self.product_uom_id.name or ''
            return {
                'warning': {
                    'title': 'Quantity Exceeds Cost Sheet Plan',
                    'message': (
                        f"Cost Sheet plans {planned_qty:.2f} {uom_name} "
                        f"of '{self.product_id.display_name}'.\n"
                        f"Already ordered on other POs: "
                        f"{already_ordered:.2f} {uom_name}.\n"
                        f"You are ordering now: {self.product_qty:.2f} "
                        f"{uom_name}.\n"
                        f"Total: {total_ordered:.2f} {uom_name} → "
                        f"exceeds plan by {excess:.2f} {uom_name}.\n\n"
                        f"You may continue, but please verify."
                    ),
                }
            }


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def button_confirm(self):
        res = super().button_confirm()
        # Trigger qty sync after confirmation
        self.mapped('order_line')._sync_actual_purchase_qty()
        return res
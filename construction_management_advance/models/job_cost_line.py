from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError


class JobCostLine(models.Model):
    _name = 'job.cost.line'
    _description = 'Job Cost Line'
    _order = 'line_type, sequence, id'
    _rec_name = 'description'

    cost_sheet_id = fields.Many2one(
        'job.cost.sheet', string='Cost Sheet',
        required=True, ondelete='cascade', index=True,
    )

    line_type = fields.Selection([
        ('material', 'Material'),
        ('labour', 'Labour'),
        ('overhead', 'Other Costs'),
        ('replacement', 'Replacement Items'),
        ('equipment', 'Equipment'),
    ], string='Type', required=True, default='material', index=True)

    _CM_TIMESHEET_LIKE = ('labour', 'overhead')
    _CM_MATERIAL_LIKE = ('material', 'replacement', 'equipment')

    sequence = fields.Integer(default=10)

    job_type_id = fields.Many2one('construction.job.type', string='Job Type')
    product_id = fields.Many2one('product.product', string='Product')
    description = fields.Char(string='Description')
    reference = fields.Char(string='Reference')
    date = fields.Date(string='Date', default=fields.Date.today)

    subcontractor_ids = fields.Many2many(
        'construction.subcontractor', string='Subcontractors',
        relation='construction_cost_line_subcontractor_rel',
        column1='cost_line_id', column2='subcontractor_id',
    )

    uom_id = fields.Many2one('uom.uom', string='UOM')
    planned_qty = fields.Float(string='Planned Qty', default=1.0, digits=(16, 4))
    cost_per_unit = fields.Float(string='Unit Cost', digits=(16, 4))
    total_cost = fields.Monetary(
        string='Total Cost', compute='_compute_total',
        store=True, currency_field='currency_id',
    )

    actual_purchase_qty = fields.Float(
        string='Actual Purch.', digits=(16, 4), readonly=True)
    actual_vendor_qty = fields.Float(
        string='Actual Vendor', digits=(16, 4), readonly=True)

    actual_timesheet_hours = fields.Float(
        string='Actual Timesheet',
        compute='_compute_actual_timesheet_hours',
        store=True,
        digits=(16, 4),
        readonly=True,
        help="Sum of timesheet hours (account.analytic.line.unit_amount) "
             "matching this cost sheet's project and this line's product.",
    )

    cost_price_subtotal = fields.Monetary(
        string='Actual Cost', compute='_compute_total',
        store=True, currency_field='currency_id',
    )

    completion_rate = fields.Float(
        string='Completion %', compute='_compute_completion', store=True,
    )
    budget_exceeded = fields.Boolean(
        string='Over Budget', compute='_compute_completion', store=True,
    )

    cost_status = fields.Selection([
        ('on_cost', 'On Cost'),
        ('near_over_cost', 'At Risk'),
        ('over_cost', 'Over Cost'),
    ], string='Cost Status',
       compute='_compute_line_cost_status', store=True,
       help='On Cost when actual quantity is at or below 75% of planned; '
            'At Risk between 75% and 100%; Over Cost when actual exceeds planned.',
    )

    currency_id = fields.Many2one(related='cost_sheet_id.currency_id', store=True)

    attachment_count = fields.Integer(
        string='Attachments', compute='_compute_attachment_count',
    )

    @api.depends(
        'planned_qty', 'cost_per_unit',
        'actual_purchase_qty', 'actual_timesheet_hours', 'line_type',
    )
    def _compute_total(self):
        for rec in self:
            rec.total_cost = rec.planned_qty * rec.cost_per_unit
            if rec.line_type in self._CM_TIMESHEET_LIKE:
                rec.cost_price_subtotal = (
                    rec.actual_timesheet_hours * rec.cost_per_unit
                )
            else:
                rec.cost_price_subtotal = (
                    rec.actual_purchase_qty * rec.cost_per_unit
                )

    @api.depends(
        'planned_qty', 'actual_vendor_qty', 'line_type',
    )
    def _compute_completion(self):
        for rec in self:
            actual = rec.actual_vendor_qty
            if rec.planned_qty:
                rec.completion_rate = min(
                    (actual / rec.planned_qty) * 100, 999.0)
                rec.budget_exceeded = actual > rec.planned_qty
            else:
                rec.completion_rate = 0.0
                rec.budget_exceeded = False

    @api.depends(
        'planned_qty', 'actual_purchase_qty',
        'actual_timesheet_hours', 'line_type',
    )
    def _compute_line_cost_status(self):
        for rec in self:
            actual = (
                rec.actual_timesheet_hours
                if rec.line_type in self._CM_TIMESHEET_LIKE
                else rec.actual_purchase_qty
            )
            planned = rec.planned_qty
            if planned <= 0:
                rec.cost_status = 'over_cost' if actual > 0 else 'on_cost'
            elif actual > planned:
                rec.cost_status = 'over_cost'
            elif actual > planned * 0.75:
                rec.cost_status = 'near_over_cost'
            else:
                rec.cost_status = 'on_cost'

    @api.depends(
        'cost_sheet_id.project_id', 'product_id', 'line_type',
    )
    def _compute_actual_timesheet_hours(self):
        AAL = self.env['account.analytic.line']
        for rec in self:
            if rec.line_type not in self._CM_TIMESHEET_LIKE:
                rec.actual_timesheet_hours = 0.0
                continue
            project = rec.cost_sheet_id.project_id
            if not project:
                rec.actual_timesheet_hours = 0.0
                continue
            domain = [
                '|',
                ('cm_cost_sheet_id', '=', rec.cost_sheet_id.id),
                '&',
                ('project_id', '=', project.id),
                ('cm_cost_sheet_id', '=', False),
            ]
            if rec.product_id:
                domain.append(('product_id', '=', rec.product_id.id))
            rec.actual_timesheet_hours = sum(
                AAL.search(domain).mapped('unit_amount')
            )

    def _compute_attachment_count(self):
        for rec in self:
            rec.attachment_count = self.env['ir.attachment'].search_count([
                ('res_model', '=', 'job.cost.line'),
                ('res_id', '=', rec.id),
            ])

    def _product_defaults(self, product):
        if not product:
            return {}
        return {
            'cost_per_unit': product.standard_price,
            'description':   product.name,
            'uom_id':        product.uom_id.id,
        }

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            defaults = self._product_defaults(self.product_id)
            self.cost_per_unit = defaults['cost_per_unit']
            self.description = defaults['description']
            self.uom_id = defaults['uom_id']
        else:
            self.cost_per_unit = 0.0
            self.description = False
            self.uom_id = False

    @api.onchange('job_type_id')
    def _onchange_job_type_id(self):
        if self.job_type_id and self.job_type_id.type:
            self.line_type = self.job_type_id.type

    @api.constrains('job_type_id', 'line_type')
    def _check_job_type_consistency(self):
        for rec in self:
            if rec.job_type_id and rec.job_type_id.type and rec.job_type_id.type != rec.line_type:
                raise ValidationError(
                    f'Job Type "{rec.job_type_id.name}" is categorised as '
                    f'"{rec.job_type_id.type}" but this line belongs to the '
                    f'"{rec.line_type}" tab. Select a matching Job Type.'
                )

    @api.model_create_multi
    def create(self, vals_list):
        ctx_line_type = self.env.context.get('default_line_type')

        for vals in vals_list:
            if vals.get('product_id'):
                product = self.env['product.product'].browse(vals['product_id'])
                for key, value in self._product_defaults(product).items():
                    vals.setdefault(key, value)

            if not vals.get('line_type'):
                if ctx_line_type:
                    vals['line_type'] = ctx_line_type
                elif vals.get('job_type_id'):
                    jt = self.env['construction.job.type'].browse(vals['job_type_id'])
                    vals['line_type'] = jt.type or 'material'
                else:
                    vals['line_type'] = 'material'

        return super().create(vals_list)

    def write(self, vals):
        if 'line_type' in vals:
            for rec in self:
                if rec.line_type and rec.line_type != vals['line_type']:
                    raise UserError(
                        f'Cannot change Line Type of "{rec.description or rec.id}" '
                        f'from "{rec.line_type}" to "{vals["line_type"]}". '
                        f'Delete the line and recreate it in the correct tab.'
                    )
        return super().write(vals)

    def action_view_attachments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Attachments',
            'res_model': 'ir.attachment',
            'view_mode': 'list,form',
            'domain': [
                ('res_model', '=', 'job.cost.line'),
                ('res_id', '=', self.id),
            ],
            'context': {
                'default_res_model': 'job.cost.line',
                'default_res_id': self.id,
            },
        }


class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    def _cm_get_affected_cost_lines(self):
        if not self:
            return self.env['job.cost.line']
        project_ids = self.mapped('project_id').ids
        product_ids = self.mapped('product_id').ids
        sheet_ids = self.mapped('cm_cost_sheet_id').ids if 'cm_cost_sheet_id' in self._fields else []
        if not project_ids and not sheet_ids:
            return self.env['job.cost.line']
        domain = [
            ('line_type', 'in', ('labour', 'overhead')),
        ]
        if project_ids and sheet_ids:
            domain += [
                '|',
                ('cost_sheet_id.project_id', 'in', project_ids),
                ('cost_sheet_id', 'in', sheet_ids),
            ]
        elif sheet_ids:
            domain += [('cost_sheet_id', 'in', sheet_ids)]
        else:
            domain += [('cost_sheet_id.project_id', 'in', project_ids)]
        affected = self.env['job.cost.line'].sudo().search(domain)
        return affected.filtered(
            lambda l: not l.product_id or l.product_id.id in product_ids
        )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._cm_get_affected_cost_lines()._compute_actual_timesheet_hours()
        return records

    def write(self, vals):
        before = self._cm_get_affected_cost_lines()
        result = super().write(vals)
        if any(k in vals for k in (
                'project_id', 'product_id', 'unit_amount', 'cm_cost_sheet_id')):
            after = self._cm_get_affected_cost_lines()
            (before | after)._compute_actual_timesheet_hours()
        return result

    def unlink(self):
        affected = self._cm_get_affected_cost_lines()
        result = super().unlink()
        affected._compute_actual_timesheet_hours()
        return result

from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError


class JobCostSheet(models.Model):
    _name = 'job.cost.sheet'
    _description = 'Job Cost Sheet'
    _inherit = ['mail.thread', 'mail.activity.mixin',
                'construction.saudi.calendar.mixin',
                'construction.gm.approval.activity.mixin']
    _order = 'id desc'
    _check_company_auto = True

    number = fields.Char(
        string='Reference', readonly=True, copy=False, default='New',
        tracking=True,
    )
    name = fields.Char(string='Name', required=True, tracking=True)

    state = fields.Selection([
        ('draft',        'Draft'),
        ('confirmed',    'Confirmed'),
        ('pm_approved',  'PM Approved'),
        ('fm_approved',  'FM Approved'),
        ('approved',     'GM Approved'),
        ('done',         'Done'),
        ('cancelled',    'Cancelled'),
    ], string='Status', default='draft', tracking=True, index=True)

    project_id = fields.Many2one(
        'project.project', string='Project', required=True,
        tracking=True, index=True,
    )
    analytic_account_id = fields.Many2one(
        'account.analytic.account', string='Analytic Account', tracking=True,
    )
    customer_id = fields.Many2one(
        'res.partner', string='Customer', required=True,
        tracking=True, index=True,
    )

    date_start = fields.Date(string='Start Date', default=fields.Date.today)
    date_end = fields.Date(string='End Date')
    closed_date = fields.Date(string='Closed Date', readonly=True)

    remaining_months = fields.Integer(
        string='Remaining Months',
        compute='_compute_remaining_duration',
        store=True,
        help='Full calendar months between Start Date and End Date.',
    )
    remaining_days = fields.Integer(
        string='Remaining Days',
        compute='_compute_remaining_duration',
        store=True,
        help='Working days (excluding Fridays and Saudi public holidays) '
             'in the partial-month leftover period after the full months.',
    )
    remaining_months_display = fields.Char(
        string='Remaining Duration',
        compute='_compute_remaining_duration',
        store=True,
        help='Human-readable duration string, e.g. "4 months 3 days".',
    )

    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(
        'res.currency', string='Currency',
        default=lambda self: self.env.company.currency_id,
        required=True,
    )
    sale_reference = fields.Char(
        string='Sale Orders',
        compute='_compute_sale_reference',
        store=True,
        readonly=True,
        help='Sale Orders created from estimations linked to this cost sheet',
    )
    description = fields.Text(string='Notes')
    created_by = fields.Many2one(
        'res.users', string='Created By',
        default=lambda self: self.env.user, readonly=True,
    )

    pm_approved_by = fields.Many2one('res.users', string='PM Approved By', readonly=True)
    pm_approved_date = fields.Date(string='PM Approval Date', readonly=True)
    fm_approved_by = fields.Many2one('res.users', string='FM Approved By', readonly=True)
    fm_approved_date = fields.Date(string='FM Approval Date', readonly=True)
    gm_approved_by = fields.Many2one('res.users', string='GM Approved By', readonly=True)
    gm_approved_date = fields.Date(string='GM Approval Date', readonly=True)

    cost_line_ids = fields.One2many(
        'job.cost.line', 'cost_sheet_id',
        string='All Cost Lines',
    )

    material_line_ids = fields.One2many(
        'job.cost.line', 'cost_sheet_id',
        string='Material Lines',
        domain=[('line_type', '=', 'material')],
        context={'default_line_type': 'material'},
    )
    labour_line_ids = fields.One2many(
        'job.cost.line', 'cost_sheet_id',
        string='Labour Lines',
        domain=[('line_type', '=', 'labour')],
        context={'default_line_type': 'labour'},
    )
    overhead_line_ids = fields.One2many(
        'job.cost.line', 'cost_sheet_id',
        string='Other Costs Lines',
        domain=[('line_type', '=', 'overhead')],
        context={'default_line_type': 'overhead'},
    )
    replacement_line_ids = fields.One2many(
        'job.cost.line', 'cost_sheet_id',
        string='Replacement Item Lines',
        domain=[('line_type', '=', 'replacement')],
        context={'default_line_type': 'replacement'},
    )
    equipment_line_ids = fields.One2many(
        'job.cost.line', 'cost_sheet_id',
        string='Equipment Lines',
        domain=[('line_type', '=', 'equipment')],
        context={'default_line_type': 'equipment'},
    )

    estimation_ids = fields.One2many('job.estimation', 'cost_sheet_id', string='Estimations')
    purchase_line_ids = fields.One2many(
        'purchase.order.line', 'job_cost_sheet_id', string='PO Lines',
    )
    invoice_line_ids = fields.One2many(
        'account.move.line', 'job_cost_sheet_id', string='Invoice Lines',
    )

    total_material_cost = fields.Monetary(
        string='Total Material', compute='_compute_totals',
        store=True, currency_field='currency_id',
    )
    total_labour_cost = fields.Monetary(
        string='Total Labour', compute='_compute_totals',
        store=True, currency_field='currency_id',
    )
    total_overhead_cost = fields.Monetary(
        string='Total Other Costs', compute='_compute_totals',
        store=True, currency_field='currency_id',
    )
    total_replacement_cost = fields.Monetary(
        string='Total Replacement Items', compute='_compute_totals',
        store=True, currency_field='currency_id',
    )
    total_equipment_cost = fields.Monetary(
        string='Total Equipment', compute='_compute_totals',
        store=True, currency_field='currency_id',
    )
    total_cost = fields.Monetary(
        string='Total Cost', compute='_compute_totals',
        store=True, currency_field='currency_id',
    )
    cost_status = fields.Selection([
        ('on_cost', 'On Cost'),
        ('near_over_cost', 'At Risk'),
        ('over_cost', 'Over Cost'),
    ], string='Cost Status', compute='_compute_cost_status', store=True)

    total_invoiced_amount = fields.Monetary(
        string='Total Invoiced',
        compute='_compute_profit_margin',
        store=True,
        currency_field='currency_id',
        help='Sum of subtotals on POSTED customer invoices that originated '
             'from the Sale Orders linked to this Cost Sheet. Refunds (credit '
             'notes) are subtracted.',
    )
    profit_margin = fields.Float(
        string='Profit Margin (%)',
        compute='_compute_profit_margin',
        store=True,
        digits=(16, 2),
    )
    has_invoiced_income = fields.Boolean(
        string='Has Invoiced Income',
        compute='_compute_profit_margin',
        store=True,
    )
    profit_margin_display = fields.Char(
        string='Profit Margin',
        compute='_compute_profit_margin',
        store=True,
    )

    contracts_value = fields.Monetary(
        string='Contracts Value',
        compute='_compute_contracts_value',
        store=True,
        currency_field='currency_id',
        help='Total untaxed amount of all Sale Orders generated from this '
             'Cost Sheet\'s estimations (cancelled SOs excluded).',
    )

    purchase_order_count = fields.Integer(compute='_compute_counts')
    vendor_invoice_count = fields.Integer(compute='_compute_counts')
    timesheet_count = fields.Integer(compute='_compute_counts')
    cost_line_count = fields.Integer(compute='_compute_counts')
    estimation_count = fields.Integer(compute='_compute_counts')

    @api.depends('date_start', 'date_end')
    def _compute_remaining_duration(self):
        for rec in self:
            months, days = rec._calculate_duration_with_exclusions(
                rec.date_start, rec.date_end)
            rec.remaining_months = months
            rec.remaining_days = days
            rec.remaining_months_display = (
                rec._build_remaining_months_display(months, days))

    @api.depends('estimation_ids.sale_order_id')
    def _compute_sale_reference(self):
        for rec in self:
            so_names = rec.estimation_ids.mapped('sale_order_id').mapped('name')
            rec.sale_reference = ', '.join(filter(None, so_names))

    @api.depends(
        'estimation_ids.sale_order_id',
        'estimation_ids.sale_order_id.amount_untaxed',
        'estimation_ids.sale_order_id.state',
    )
    def _compute_contracts_value(self):
        for rec in self:
            sale_orders = rec.estimation_ids.mapped('sale_order_id').filtered(
                lambda so: so and so.state != 'cancel'
            )
            rec.contracts_value = sum(sale_orders.mapped('amount_untaxed'))

    @api.depends('cost_line_ids.total_cost', 'cost_line_ids.line_type')
    def _compute_totals(self):
        for rec in self:
            lines = rec.cost_line_ids
            rec.total_material_cost = sum(
                l.total_cost for l in lines if l.line_type == 'material')
            rec.total_labour_cost = sum(
                l.total_cost for l in lines if l.line_type == 'labour')
            rec.total_overhead_cost = sum(
                l.total_cost for l in lines if l.line_type == 'overhead')
            rec.total_replacement_cost = sum(
                l.total_cost for l in lines if l.line_type == 'replacement')
            rec.total_equipment_cost = sum(
                l.total_cost for l in lines if l.line_type == 'equipment')
            rec.total_cost = (rec.total_material_cost
                              + rec.total_labour_cost
                              + rec.total_overhead_cost
                              + rec.total_replacement_cost
                              + rec.total_equipment_cost)

    @api.depends(
        'cost_line_ids.planned_qty',
        'cost_line_ids.actual_purchase_qty',
        'cost_line_ids.actual_timesheet_hours',
        'cost_line_ids.line_type',
    )
    def _compute_cost_status(self):
        for rec in self:
            lines = rec.cost_line_ids
            total_planned = sum(lines.mapped('planned_qty'))
            total_actual = 0.0
            for line in lines:
                if line.line_type in ('labour', 'overhead'):
                    total_actual += line.actual_timesheet_hours
                else:
                    total_actual += line.actual_purchase_qty
            if total_planned <= 0:
                rec.cost_status = (
                    'over_cost' if total_actual > 0 else 'on_cost'
                )
            elif total_actual > total_planned:
                rec.cost_status = 'over_cost'
            elif total_actual > total_planned * 0.75:
                rec.cost_status = 'near_over_cost'
            else:
                rec.cost_status = 'on_cost'

    @api.depends(
        'total_cost',
        'estimation_ids.sale_order_id',
        'estimation_ids.sale_order_id.invoice_ids',
        'estimation_ids.sale_order_id.invoice_ids.state',
        'estimation_ids.sale_order_id.invoice_ids.amount_untaxed_signed',
    )
    def _compute_profit_margin(self):
        for rec in self:
            sale_orders = rec.estimation_ids.mapped('sale_order_id').filtered(
                lambda so: so and so.state != 'cancel'
            )
            invoices = sale_orders.mapped('invoice_ids').filtered(
                lambda m: (
                    m.state == 'posted'
                    and m.move_type in ('out_invoice', 'out_refund')
                )
            )
            invoiced_total = sum(invoices.mapped('amount_untaxed_signed'))
            rec.total_invoiced_amount = invoiced_total
            rec.has_invoiced_income = bool(invoices) and invoiced_total > 0
            if rec.has_invoiced_income:
                rec.profit_margin = (
                    (invoiced_total - rec.total_cost) / invoiced_total
                ) * 100.0
                rec.profit_margin_display = f'{rec.profit_margin:.2f}%'
            else:
                rec.profit_margin = 0.0
                rec.profit_margin_display = 'No Income Yet'

    def _compute_counts(self):
        for rec in self:
            rec.purchase_order_count = len(rec.purchase_line_ids.mapped('order_id'))
            rec.vendor_invoice_count = len(
                rec.invoice_line_ids.filtered(
                    lambda l: l.move_id.move_type in ('in_invoice', 'in_refund')
                ).mapped('move_id'))
            rec.timesheet_count = (
                self.env['account.analytic.line'].search_count([
                    ('project_id', '=', rec.project_id.id)
                ]) if rec.project_id else 0
            )
            rec.cost_line_count = len(rec.cost_line_ids)
            rec.estimation_count = len(rec.estimation_ids)

    def copy(self, default=None):
        import re as _re

        if len(self) != 1:
            result = self.env['job.cost.sheet']
            for rec in self:
                result |= rec.copy(default)
            return result

        default = dict(default or {})

        lines_data = [{
            'line_type': l.line_type,
            'sequence': l.sequence,
            'job_type_id': l.job_type_id.id,
            'product_id': l.product_id.id,
            'description': l.description,
            'reference': l.reference,
            'date': l.date,
            'uom_id': l.uom_id.id,
            'planned_qty': l.planned_qty,
            'cost_per_unit': l.cost_per_unit,
        } for l in self.cost_line_ids]

        base_name = _re.sub(r'\s*\(copy[^)]*\)\s*$', '', self.name).strip()
        existing = self.search([
            ('name', 'like', f"{base_name} (copy"),
            ('id', '!=', self.id),
        ]).mapped('name')
        candidate = f"{base_name} (copy)"
        if candidate not in existing:
            default['name'] = candidate
        else:
            i = 1
            while f"{base_name} (copy {i})" in existing:
                i += 1
            default['name'] = f"{base_name} (copy {i})"

        default['number'] = 'New'
        default['cost_line_ids'] = [(5,)]

        new_sheet = super().copy(default)

        for vals in lines_data:
            vals['cost_sheet_id'] = new_sheet.id
            self.env['job.cost.line'].create(vals)

        return new_sheet

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('number', 'New') == 'New':
                vals['number'] = (
                    self.env['ir.sequence'].next_by_code('job.cost.sheet') or 'New'
                )
        return super().create(vals_list)

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'confirmed'):
                raise UserError(
                    f'Cannot delete Cost Sheet "{rec.name}" because it has '
                    f'already been approved (state: {rec.state}). '
                    f'You can only delete sheets in Draft or Confirmed state.'
                )
        return super().unlink()

    @api.onchange('project_id')
    def _onchange_project_id(self):
        if self.project_id:
            self.analytic_account_id = self.project_id.account_id
            self.customer_id = self.project_id.partner_id

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for rec in self:
            if rec.date_end and rec.date_start and rec.date_end < rec.date_start:
                raise ValidationError('End Date must be after Start Date.')

    def _ensure_editable(self):
        for rec in self:
            if rec.state == 'done':
                raise UserError(f'Sheet "{rec.name}" is closed. Reset to Draft first.')

    def action_confirm(self):
        self._ensure_editable()
        records = self.filtered(lambda r: r.state == 'draft')
        records.write({'state': 'confirmed'})
        records._cm_create_role_activities('pm')

    def action_pm_approve(self):
        user = self.env.user
        if not self.env['res.users']._cm_user_can_role_approve('pm'):
            raise UserError(
                'Only Project Managers (or an active PM delegate) can '
                'perform PM Approval.')
        records = self.filtered(lambda r: r.state == 'confirmed')
        records.write({
            'state': 'pm_approved',
            'pm_approved_by': user.id,
            'pm_approved_date': fields.Date.today(),
        })
        records._cm_clear_role_activities('pm')
        records._cm_create_role_activities('fm')

    def action_fm_approve(self):
        user = self.env.user
        if not self.env['res.users']._cm_user_can_role_approve('fm'):
            raise UserError(
                'Only Financial Managers (or an active FM delegate) can '
                'perform FM Approval.')
        records = self.filtered(lambda r: r.state == 'pm_approved')
        records.write({
            'state': 'fm_approved',
            'fm_approved_by': user.id,
            'fm_approved_date': fields.Date.today(),
        })
        records._cm_clear_role_activities('fm')
        records._cm_create_gm_activities()

    def action_gm_approve(self):
        if not self.env['res.users']._cm_user_can_gm_approve():
            raise UserError(
                'Only the General Manager (or an active GM delegate) can '
                'perform GM Approval.')
        records = self.filtered(lambda r: r.state == 'fm_approved')
        records.write({
            'state': 'approved',
            'gm_approved_by': self.env.user.id,
            'gm_approved_date': fields.Date.today(),
        })
        records._cm_clear_gm_activities()

    def action_approve(self):
        return self.action_gm_approve()

    def action_done(self):
        self.filtered(lambda r: r.state == 'approved').write({
            'state': 'done',
            'closed_date': fields.Date.today(),
        })

    def action_cancel(self):
        self._ensure_editable()
        self.filtered(lambda r: r.state not in ('done', 'cancelled')).write(
            {'state': 'cancelled'})

    def action_reset_draft(self):
        self.filtered(lambda r: r.state in ('cancelled', 'done')).write(
            {'state': 'draft', 'closed_date': False})

    def action_view_purchase_orders(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Purchase Orders',
            'res_model': 'purchase.order',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.purchase_line_ids.mapped('order_id').ids)],
        }

    def action_view_vendor_invoices(self):
        self.ensure_one()
        inv_ids = self.invoice_line_ids.filtered(
            lambda l: l.move_id.move_type in ('in_invoice', 'in_refund')
        ).mapped('move_id').ids
        return {
            'type': 'ir.actions.act_window',
            'name': 'Vendor Bills',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', inv_ids)],
        }

    def action_view_timesheets(self):
        self.ensure_one()
        if not self.project_id:
            domain = [('id', '=', False)]
        else:
            domain = [('project_id', '=', self.project_id.id)]
        return {
            'type': 'ir.actions.act_window',
            'name': 'Timesheets',
            'res_model': 'account.analytic.line',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {
                'default_project_id': self.project_id.id if self.project_id else False,
            },
        }

    def action_view_cost_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Cost Lines',
            'res_model': 'job.cost.line',
            'view_mode': 'list,form',
            'domain': [('cost_sheet_id', '=', self.id)],
        }

    def action_view_estimations(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Job Estimations',
            'res_model': 'job.estimation',
            'view_mode': 'list,form',
            'domain': [('cost_sheet_id', '=', self.id)],
            'context': {'default_cost_sheet_id': self.id},
        }

    def action_refresh_revenue(self):
        self._compute_profit_margin()
        self._compute_contracts_value()
        self.flush_recordset([
            'total_invoiced_amount', 'profit_margin',
            'has_invoiced_income', 'profit_margin_display',
            'contracts_value',
        ])
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Income Refreshed',
                'message': (
                    f'Project Income: {self.total_invoiced_amount:,.2f} '
                    f'{self.currency_id.name or ""}\n'
                    f'Contracts Value: {self.contracts_value:,.2f} '
                    f'{self.currency_id.name or ""}'
                ),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }

    def action_create_estimation(self):
        self.ensure_one()

        if not self.cost_line_ids:
            raise UserError(
                'Cannot create an estimation from a Cost Sheet with no cost '
                'lines. Please add at least one line in Materials, Labour, '
                'Other Costs, Replacement Items, or Equipment.'
            )

        line_commands = []
        for line in self.cost_line_ids:
            sale_price = (
                line.product_id.list_price
                if line.product_id else line.cost_per_unit
            )
            line_commands.append((0, 0, {
                'line_type': line.line_type,
                'sequence': line.sequence,
                'product_id': line.product_id.id if line.product_id else False,
                'description': line.description or (
                    line.product_id.name if line.product_id else ''),
                'quantity': line.planned_qty,
                'uom_id': line.uom_id.id if line.uom_id else False,
                'unit_price': sale_price,
            }))

        estimation = self.env['job.estimation'].create({
            'cost_sheet_id': self.id,
            'customer_id': self.customer_id.id,
            'project_id': self.project_id.id,
            'analytic_account_id': (
                self.analytic_account_id.id if self.analytic_account_id else False),
            'currency_id': self.currency_id.id,
            'company_id': self.company_id.id,
            'date_start': self.date_start,
            'date_end': self.date_end,
            'all_line_ids': line_commands,
        })

        return {
            'type': 'ir.actions.act_window',
            'name': 'Job Estimation',
            'res_model': 'job.estimation',
            'res_id': estimation.id,
            'view_mode': 'form',
            'target': 'current',
        }

from odoo import models, fields, api
from odoo.exceptions import UserError


class JobEstimation(models.Model):
    _name = 'job.estimation'
    _description = 'Job Estimation'
    _inherit = ['mail.thread', 'mail.activity.mixin',
                'construction.saudi.calendar.mixin',
                'construction.gm.approval.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string='Reference', readonly=True, copy=False, default='New')

    state = fields.Selection([
        ('draft',              'Draft'),
        ('confirmed',          'Confirmed'),
        ('pm_approved',        'PM Approved'),
        ('fm_approved',        'FM Approved'),
        ('approved',           'GM Approved'),
        ('quotation_created',  'Quotation Created'),
        ('cancelled',          'Cancelled'),
    ], string='Status', default='draft', tracking=True, copy=False)

    cost_sheet_id = fields.Many2one('job.cost.sheet', string='Job Cost Sheet',
                                    index=True, copy=False)
    customer_id = fields.Many2one('res.partner', string='Customer', required=True, tracking=True)
    date = fields.Date(string='Date', default=fields.Date.today)
    project_id = fields.Many2one('project.project', string='Project')
    analytic_account_id = fields.Many2one('account.analytic.account', string='Analytic Account')

    date_start = fields.Date(string='Start Date')
    date_end = fields.Date(string='End Date')

    remaining_months = fields.Integer(
        string='Remaining Months',
        compute='_compute_remaining_duration',
        store=True,
    )
    remaining_days = fields.Integer(
        string='Remaining Days',
        compute='_compute_remaining_duration',
        store=True,
    )
    remaining_months_display = fields.Char(
        string='Remaining Duration',
        compute='_compute_remaining_duration',
        store=True,
    )

    pricelist_id = fields.Many2one('product.pricelist', string='Pricelist')
    payment_term_id = fields.Many2one('account.payment.term', string='Payment Terms')
    customer_reference = fields.Char(string='Customer Reference')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        'res.currency', default=lambda self: self.env.company.currency_id)
    salesperson_id = fields.Many2one(
        'res.users', string='Salesperson', default=lambda self: self.env.user)
    sale_order_id = fields.Many2one('sale.order', string='Sale Order',
                                    readonly=True, copy=False)

    description_of_estimate = fields.Text(string='Description')
    additional_notes = fields.Text(string='Additional Notes')

    pm_approved_by = fields.Many2one('res.users', string='PM Approved By',
                                     readonly=True, copy=False)
    pm_approved_date = fields.Date(string='PM Approval Date', readonly=True,
                                   copy=False)
    fm_approved_by = fields.Many2one('res.users', string='FM Approved By',
                                     readonly=True, copy=False)
    fm_approved_date = fields.Date(string='FM Approval Date', readonly=True,
                                   copy=False)
    gm_approved_by = fields.Many2one('res.users', string='GM Approved By',
                                     readonly=True, copy=False)
    gm_approved_date = fields.Date(string='GM Approval Date', readonly=True,
                                   copy=False)

    all_line_ids = fields.One2many(
        'job.estimation.line', 'estimation_id', string='All Lines',
        copy=True,
    )
    material_line_ids = fields.One2many(
        'job.estimation.line', 'estimation_id',
        domain=[('line_type', '=', 'material')],
        context={'default_line_type': 'material'},
        string='Materials', copy=False,
    )
    labour_line_ids = fields.One2many(
        'job.estimation.line', 'estimation_id',
        domain=[('line_type', '=', 'labour')],
        context={'default_line_type': 'labour'},
        string='Labour', copy=False,
    )
    overhead_line_ids = fields.One2many(
        'job.estimation.line', 'estimation_id',
        domain=[('line_type', '=', 'overhead')],
        context={'default_line_type': 'overhead'},
        string='Other Costs', copy=False,
    )
    replacement_line_ids = fields.One2many(
        'job.estimation.line', 'estimation_id',
        domain=[('line_type', '=', 'replacement')],
        context={'default_line_type': 'replacement'},
        string='Replacement Items', copy=False,
    )
    equipment_line_ids = fields.One2many(
        'job.estimation.line', 'estimation_id',
        domain=[('line_type', '=', 'equipment')],
        context={'default_line_type': 'equipment'},
        string='Equipment', copy=False,
    )

    total_material = fields.Monetary(
        compute='_compute_totals', store=True, currency_field='currency_id')
    total_labour = fields.Monetary(
        compute='_compute_totals', store=True, currency_field='currency_id')
    total_overhead = fields.Monetary(
        compute='_compute_totals', store=True, currency_field='currency_id')
    total_replacement = fields.Monetary(
        compute='_compute_totals', store=True, currency_field='currency_id')
    total_equipment = fields.Monetary(
        compute='_compute_totals', store=True, currency_field='currency_id')
    total_estimate = fields.Monetary(
        compute='_compute_totals', store=True, currency_field='currency_id')
    monthly_amount = fields.Monetary(
        string='Monthly Amount',
        compute='_compute_monthly_amount',
        store=True,
        currency_field='currency_id',
    )

    @api.depends('date_start', 'date_end')
    def _compute_remaining_duration(self):
        for rec in self:
            months, days = rec._calculate_duration_with_exclusions(
                rec.date_start, rec.date_end)
            rec.remaining_months = months
            rec.remaining_days = days
            rec.remaining_months_display = (
                rec._build_remaining_months_display(months, days))

    @api.depends('all_line_ids.subtotal', 'all_line_ids.line_type')
    def _compute_totals(self):
        for rec in self:
            rec.total_material = sum(
                l.subtotal for l in rec.all_line_ids if l.line_type == 'material')
            rec.total_labour = sum(
                l.subtotal for l in rec.all_line_ids if l.line_type == 'labour')
            rec.total_overhead = sum(
                l.subtotal for l in rec.all_line_ids if l.line_type == 'overhead')
            rec.total_replacement = sum(
                l.subtotal for l in rec.all_line_ids
                if l.line_type == 'replacement')
            rec.total_equipment = sum(
                l.subtotal for l in rec.all_line_ids
                if l.line_type == 'equipment')
            rec.total_estimate = (rec.total_material + rec.total_labour
                                  + rec.total_overhead + rec.total_replacement
                                  + rec.total_equipment)

    @api.depends('total_estimate', 'remaining_months', 'remaining_days')
    def _compute_monthly_amount(self):
        for rec in self:
            total_units = (rec.remaining_months or 0) + (rec.remaining_days or 0) / 30.0
            if total_units > 0:
                rec.monthly_amount = rec.total_estimate / total_units
            else:
                rec.monthly_amount = 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = (
                    self.env['ir.sequence'].next_by_code('job.estimation') or 'New'
                )
        return super().create(vals_list)

    def copy(self, default=None):
        self.ensure_one()
        default = dict(default or {})
        if 'description_of_estimate' not in default and self.description_of_estimate:
            default['description_of_estimate'] = (
                f'{self.description_of_estimate} (copy)')
        return super().copy(default)

    def unlink(self):
        for rec in self:
            if rec.cost_sheet_id:
                raise UserError(
                    f'Cannot delete Estimation "{rec.name}" because it was '
                    f'created from Cost Sheet "{rec.cost_sheet_id.name}". '
                    f'Estimations linked to a Cost Sheet cannot be deleted.'
                )
        return super().unlink()

    @api.onchange('cost_sheet_id')
    def _onchange_cost_sheet_id(self):
        if not self.cost_sheet_id:
            return
        sheet = self.cost_sheet_id

        self.customer_id = sheet.customer_id
        self.project_id = sheet.project_id
        self.analytic_account_id = sheet.analytic_account_id
        self.currency_id = sheet.currency_id
        self.date_start = sheet.date_start
        self.date_end = sheet.date_end

        buckets = {
            'material': [], 'labour': [], 'overhead': [],
            'replacement': [], 'equipment': [],
        }
        for line in sheet.cost_line_ids:
            if line.line_type not in buckets:
                continue
            sale_price = (
                line.product_id.list_price
                if line.product_id else line.cost_per_unit
            )
            buckets[line.line_type].append((0, 0, {
                'line_type': line.line_type,
                'sequence': line.sequence,
                'product_id': line.product_id.id if line.product_id else False,
                'description': line.description or (
                    line.product_id.name if line.product_id else ''),
                'quantity': line.planned_qty,
                'uom_id': line.uom_id.id if line.uom_id else False,
                'unit_price': sale_price,
            }))

        self.material_line_ids = [(5,)] + buckets['material']
        self.labour_line_ids = [(5,)] + buckets['labour']
        self.overhead_line_ids = [(5,)] + buckets['overhead']
        self.replacement_line_ids = [(5,)] + buckets['replacement']
        self.equipment_line_ids = [(5,)] + buckets['equipment']

    def action_confirm(self):
        records = self.filtered(lambda r: r.state in ('draft', 'sent'))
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

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_view_quotation(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'res_id': self.sale_order_id.id,
            'view_mode': 'form',
        }

    def action_create_quotation(self):
        self.ensure_one()
        lines = []
        analytic_id = self.analytic_account_id.id if self.analytic_account_id else False
        for line in self.all_line_ids:
            line_vals = {
                'product_id': line.product_id.id,
                'name': line.description or '',
                'product_uom_qty': line.quantity,
                'product_uom_id': line.uom_id.id,
                'price_unit': line.unit_price,
                'discount': line.discount,
            }
            if analytic_id:
                line_vals['analytic_distribution'] = {str(analytic_id): 100}
            lines.append((0, 0, line_vals))

        so_vals = {
            'partner_id': self.customer_id.id,
            'payment_term_id': self.payment_term_id.id,
            'client_order_ref': self.customer_reference,
            'order_line': lines,
            'job_order_id': self.job_order_id.id if self.job_order_id else False,
            'cm_project_id': self.project_id.id if self.project_id else False,
        }
        so = self.env['sale.order'].create(so_vals)
        self.write({'sale_order_id': so.id, 'state': 'quotation_created'})
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order',
                'res_id': so.id, 'view_mode': 'form'}


class JobEstimationLine(models.Model):
    _name = 'job.estimation.line'
    _description = 'Job Estimation Line'
    _order = 'line_type, sequence, id'

    estimation_id = fields.Many2one(
        'job.estimation', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    line_type = fields.Selection([
        ('material', 'Material'), ('labour', 'Labour'),
        ('overhead', 'Other Costs'),
        ('replacement', 'Replacement Items'), ('equipment', 'Equipment'),
    ], required=True, default='material', index=True)
    product_id = fields.Many2one('product.product', string='Product')
    description = fields.Char(string='Description')
    quantity = fields.Float(string='Qty', default=1.0)
    uom_id = fields.Many2one('uom.uom', string='UOM')
    unit_price = fields.Float(string='Unit Price')
    discount = fields.Float(string='Disc %')
    subtotal = fields.Float(compute='_compute_subtotal', store=True)
    currency_id = fields.Many2one(related='estimation_id.currency_id', store=True)

    @api.depends('quantity', 'unit_price', 'discount')
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = rec.quantity * rec.unit_price * (1 - rec.discount / 100)

    @api.model_create_multi
    def create(self, vals_list):
        ctx_line_type = self.env.context.get('default_line_type')
        for vals in vals_list:
            if vals.get('product_id'):
                product = self.env['product.product'].browse(vals['product_id'])
                vals.setdefault('description', product.name)
                vals.setdefault('uom_id', product.uom_id.id)
                vals.setdefault('unit_price', product.list_price)

            if not vals.get('line_type') and ctx_line_type:
                vals['line_type'] = ctx_line_type
        return super().create(vals_list)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.description = self.product_id.name
            self.uom_id = self.product_id.uom_id
            self.unit_price = self.product_id.list_price

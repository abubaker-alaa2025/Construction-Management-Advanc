from odoo import models, fields, api


class ConstructionJobOrder(models.Model):
    _name = 'construction.job.order'
    _description = 'Job Order'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char(string='Reference', readonly=True, copy=False, default='New')
    title = fields.Char(string='Title', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], default='draft', tracking=True)

    cost_sheet_id = fields.Many2one('job.cost.sheet', string='Cost Sheet', index=True)
    project_id = fields.Many2one('project.project', string='Project')
    customer_id = fields.Many2one('res.partner', string='Customer')
    date = fields.Date(string='Date', default=fields.Date.today)
    date_deadline = fields.Date(string='Deadline')
    assigned_to = fields.Many2one('hr.employee', string='Assigned To')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    subcontractor_ids = fields.Many2many(
        'construction.subcontractor', string='Subcontractors',
        relation='construction_job_order_subcontractor_rel',
        column1='job_order_id', column2='subcontractor_id',
    )

    description = fields.Html(string='Description')
    notes = fields.Text(string='Notes')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = (
                    self.env['ir.sequence'].next_by_code('construction.job.order') or 'New'
                )
        return super().create(vals_list)

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_start(self):
        self.write({'state': 'in_progress'})

    def action_done(self):
        self.write({'state': 'done'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})

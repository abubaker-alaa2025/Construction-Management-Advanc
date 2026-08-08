from odoo import models, fields, api
from odoo.exceptions import UserError


class CreateTimesheetWizard(models.TransientModel):
    _name = 'construction.create.timesheet.wizard'
    _description = 'Create Timesheets from Labour Lines'

    cost_sheet_id = fields.Many2one(
        'job.cost.sheet', string='Cost Sheet', required=True)
    date = fields.Date(string='Date', default=fields.Date.today, required=True)

    # Default to Worker (the legacy behaviour). Selecting Equipment hides
    # the Employee field in the view and removes the requirement at save
    # time. The available types are managed under Configuration →
    # Timesheet Entry Types so admins can add custom ones.
    entry_type_id = fields.Many2one(
        'construction.timesheet.entry.type',
        string='Entry Type',
        default=lambda self: self.env.ref(
            'construction_management_advance.timesheet_entry_type_worker',
            raise_if_not_found=False,
        ),
        required=True,
    )
    # Boolean helper — drives `invisible` and `required` on the Employee
    # field in the view. Related so the view can read it without an extra
    # onchange round-trip.
    requires_employee = fields.Boolean(
        related='entry_type_id.requires_employee',
        string='Requires Employee',
        readonly=True,
    )

    # Required only when the chosen Entry Type asks for it. The view also
    # makes the field invisible for Equipment-style types.
    employee_id = fields.Many2one('hr.employee', string='Employee')

    # NEW — project & task selectors
    project_id = fields.Many2one(
        'project.project', string='Project', required=True,
        help='Project to assign the timesheets to.',
    )
    task_id = fields.Many2one(
        'project.task', string='Task',
        help='Task to assign the timesheets to (within the selected project).',
    )

    line_ids = fields.One2many(
        'construction.create.timesheet.wizard.line',
        'wizard_id', string='Labour Lines',
    )

    # product that was already added to the selected Cost Sheet's lines.
    # The Product field on each wizard line is domained against this set so
    # the user can only pick service products that exist on the Cost Sheet.
    allowed_product_ids = fields.Many2many(
        'product.product',
        string='Allowed Products',
        compute='_compute_allowed_product_ids',
    )

    @api.depends('cost_sheet_id')
    def _compute_allowed_product_ids(self):
        for wizard in self:
            products = wizard.cost_sheet_id.cost_line_ids.mapped('product_id')
            service_products = products.filtered(
                lambda p: p.type == 'service')
            wizard.allowed_product_ids = service_products

    # ─── Onchange: cost sheet → project → labour lines ────────────────
    @api.onchange('cost_sheet_id')
    def _onchange_cost_sheet_id(self):
        if not self.cost_sheet_id:
            self.line_ids = [(5,)]
            return

        sheet = self.cost_sheet_id

        # Default project from the cost sheet (user can override)
        if sheet.project_id:
            self.project_id = sheet.project_id

        # sheet's labour lines. The user enters all lines manually.
        self.line_ids = [(5,)]

    @api.onchange('project_id')
    def _onchange_project_id(self):
        """
        Clear the selected task if it no longer belongs to the chosen project.
        The domain on task_id in the view already filters the dropdown, but
        this guard handles the case where a task is already set when project changes.
        """
        if self.task_id and self.task_id.project_id != self.project_id:
            self.task_id = False

    @api.onchange('entry_type_id')
    def _onchange_entry_type_id(self):
        """
        When the Entry Type does not require an employee (Equipment), drop
        whatever was selected so a stale value doesn't carry through to the
        created timesheet entries.
        """
        if self.entry_type_id and not self.entry_type_id.requires_employee:
            self.employee_id = False

    # ─── Create timesheets ────────────────────────────────────────────
    def action_create_timesheets(self):
        self.ensure_one()
        sheet = self.cost_sheet_id

        if not sheet.analytic_account_id:
            raise UserError(
                'Cost Sheet has no Analytic Account. Please set it first.')

        if not self.project_id:
            raise UserError('Please select a Project.')

        if self.entry_type_id.requires_employee and not self.employee_id:
            raise UserError(
                f'Entry Type "{self.entry_type_id.name}" requires an Employee.'
            )

        # Guard: if a task is selected, it must belong to the chosen project.
        if self.task_id and self.task_id.project_id != self.project_id:
            raise UserError(
                'The selected Task does not belong to the selected Project.')

        # wizard is now created. If the user wants to skip a line, they
        # delete its row before clicking Create.
        if not self.line_ids:
            raise UserError('No labour lines to create.')

        created_ids = []
        for line in self.line_ids:
            ts_vals = {
                'name': line.name or (line.product_id.name if line.product_id else 'Labour'),
                'account_id': sheet.analytic_account_id.id,
                'date': self.date,
                'unit_amount': line.unit_amount,
                'project_id': self.project_id.id,
                # Carry the product through — this is what the cost line's
                # `_compute_actual_timesheet_hours` keys off when it
                # aggregates timesheet hours into Actual Timesheet on the
                # corresponding Labour / Overhead line.
                'product_id': line.product_id.id if line.product_id else False,
                # Tag the timesheet entry with our Construction Management
                # extension fields so it shows up correctly inside the
                # Project Task Timesheets tab.
                'cm_entry_type_id': self.entry_type_id.id,
                'cm_cost_sheet_id': sheet.id,
            }
            # Employee only when the Entry Type asks for it.
            if self.entry_type_id.requires_employee and self.employee_id:
                ts_vals['employee_id'] = self.employee_id.id
            # Assign to task only if provided
            if self.task_id:
                ts_vals['task_id'] = self.task_id.id

            ts = self.env['account.analytic.line'].create(ts_vals)
            created_ids.append(ts.id)

        return {
            'type': 'ir.actions.act_window',
            'name': 'Timesheets Created',
            'res_model': 'account.analytic.line',
            'view_mode': 'list',
            'domain': [('id', 'in', created_ids)],
        }


class CreateTimesheetWizardLine(models.TransientModel):
    _name = 'construction.create.timesheet.wizard.line'
    _description = 'Timesheet Wizard Line'

    wizard_id = fields.Many2one(
        'construction.create.timesheet.wizard', ondelete='cascade')
    cost_line_id = fields.Many2one('job.cost.line', string='Cost Line')
    # can display "Product" instead of the cost-line description column.
    # This is the same product that will be written onto the resulting
    # timesheet entry, which keeps the actual-hours aggregation accurate.
    product_id = fields.Many2one(
        'product.product', string='Product',
        help='Service product attached to the corresponding Labour line. '
             'Pulled automatically from the Cost Sheet — read-only here.',
    )
    name = fields.Char(string='Description')
    unit_amount = fields.Float(string='Hours', default=1.0)
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class AccountAnalyticLineCM(models.Model):
    """
    Construction Management extension of `account.analytic.line` (timesheets).

    Adds:
      * `cm_entry_type_id`   — Worker / Equipment / configurable
      * `cm_cost_sheet_id`   — explicit link to the Job Cost Sheet whose
                                 actuals this timesheet feeds
      * `cm_requires_employee` — related boolean, drives view visibility

    Behaviour:
      * On create/write, when a project is set, automatically resolve and
        store the related Cost Sheet (the one whose `project_id` matches
        the timesheet's `project_id`).
      * Server-side guard ensures that "Worker" entries always carry an
        employee — protecting against programmatic bypass of the UI.
    """
    _inherit = 'account.analytic.line'

    cm_entry_type_id = fields.Many2one(
        'construction.timesheet.entry.type',
        string='Entry Type',
        ondelete='restrict',
        index=True,
        help='Worker, Equipment, or any custom type configured under '
             'Configuration → Timesheet Entry Types.',
    )

    # Helper: drives `invisible` / `required` attributes on the Employee
    # field in the view. Stored=False because it is purely a UI helper.
    cm_requires_employee = fields.Boolean(
        related='cm_entry_type_id.requires_employee',
        string='Entry Type Requires Employee',
        readonly=True,
    )

    # Direct link to the Cost Sheet — populated automatically from the
    # project, but the field is editable so users can override when more
    # than one Cost Sheet exists for the same project (rare but possible).
    cm_cost_sheet_id = fields.Many2one(
        'job.cost.sheet',
        string='Cost Sheet',
        index=True,
        ondelete='set null',
        help='Job Cost Sheet whose Labour / Overhead actuals will be '
             'updated by this timesheet entry. Resolved automatically '
             'from the project when left empty.',
    )


    # ─── Helpers ──────────────────────────────────────────────────────────
    def _cm_resolve_cost_sheet(self, project):
        """
        Return the Cost Sheet that belongs to the given project.

        Resolution order:
          1. The most recently created Cost Sheet for this project that is
             not in a terminal state (cancelled / done) — if any.
          2. Any Cost Sheet for this project (most recent first).
          3. False if none exist.
        """
        if not project:
            return self.env['job.cost.sheet']
        Sheet = self.env['job.cost.sheet'].sudo()
        active = Sheet.search(
            [('project_id', '=', project.id),
             ('state', 'not in', ('cancelled', 'done'))],
            order='date_start desc, id desc',
            limit=1,
        )
        if active:
            return active
        return Sheet.search(
            [('project_id', '=', project.id)],
            order='date_start desc, id desc',
            limit=1,
        )

    # ─── Onchange ─────────────────────────────────────────────────────────
    @api.onchange('cm_entry_type_id')
    def _onchange_cm_entry_type_id(self):
        """Clear the employee when the type does not require one."""
        if self.cm_entry_type_id and not self.cm_entry_type_id.requires_employee:
            self.employee_id = False

    @api.onchange('project_id')
    def _onchange_project_id_cm_sheet(self):
        """Auto-fill the Cost Sheet from the chosen project."""
        if self.project_id:
            sheet = self._cm_resolve_cost_sheet(self.project_id)
            if sheet:
                self.cm_cost_sheet_id = sheet
        else:
            self.cm_cost_sheet_id = False


    @api.onchange('task_id')
    def _onchange_task_id_cm_sheet(self):
        """
        When the user sets a task, propagate its project (standard Odoo
        behaviour) and resolve the cost sheet from that project.
        """
        if self.task_id and self.task_id.project_id:
            self.project_id = self.task_id.project_id
            sheet = self._cm_resolve_cost_sheet(self.task_id.project_id)
            if sheet:
                self.cm_cost_sheet_id = sheet

    # ─── Constraints ──────────────────────────────────────────────────────
    @api.constrains('cm_entry_type_id', 'employee_id')
    def _check_cm_entry_type_employee(self):
        """
        Worker entries must carry an employee. Other types (e.g. Equipment)
        do not. The check honours the per-type `requires_employee` flag so
        admins can add custom types with their own rules.
        """
        for rec in self:
            if (
                rec.cm_entry_type_id
                and rec.cm_entry_type_id.requires_employee
                and not rec.employee_id
            ):
                raise ValidationError(
                    f'Timesheet entry type "{rec.cm_entry_type_id.name}" '
                    f'requires an Employee.'
                )

    # ─── ORM overrides ────────────────────────────────────────────────────
    @api.model_create_multi
    def create(self, vals_list):
        """
        Two responsibilities:
          1. Auto-resolve the Cost Sheet from the project when not supplied.
          2. Fall back to a sensible Description ('name') when the field is
             left blank by the user. The base account.analytic.line model
             marks `name` as required, but the Construction Timesheets tab
             treats it as optional from the user's perspective. This keeps
             the database constraint satisfied without bothering the user.
             The fallback order is: Entry Type label → Product label →
             generic 'Timesheet entry'.
        """
        for vals in vals_list:
            if not vals.get('cm_cost_sheet_id') and vals.get('project_id'):
                project = self.env['project.project'].browse(vals['project_id'])
                sheet = self._cm_resolve_cost_sheet(project)
                if sheet:
                    vals['cm_cost_sheet_id'] = sheet.id

            # Description fallback — never overwrite explicit input.
            if not vals.get('name') or vals.get('name') == '/':
                fallback = ''
                if vals.get('cm_entry_type_id'):
                    et = self.env['construction.timesheet.entry.type'].browse(
                        vals['cm_entry_type_id'])
                    fallback = et.name or ''
                if not fallback and vals.get('product_id'):
                    product = self.env['product.product'].browse(
                        vals['product_id'])
                    fallback = product.name or ''
                vals['name'] = fallback or 'Timesheet entry'
        return super().create(vals_list)

    def write(self, vals):
        """
        If the project changes and the cost sheet is not explicitly set in
        the same write, refresh the cost sheet to match the new project.
        """
        result = super().write(vals)
        if 'project_id' in vals and 'cm_cost_sheet_id' not in vals:
            for rec in self:
                if rec.project_id:
                    sheet = self._cm_resolve_cost_sheet(rec.project_id)
                    if sheet and rec.cm_cost_sheet_id != sheet:
                        rec.cm_cost_sheet_id = sheet
                else:
                    rec.cm_cost_sheet_id = False
        return result

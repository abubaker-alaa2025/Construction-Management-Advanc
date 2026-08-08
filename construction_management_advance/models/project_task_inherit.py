"""
project.task extension — bulletproof version.

This version removes ALL dependencies on inverse fields existing on the
co-models (job.cost.sheet.job_order_id, job.estimation.job_order_id,
material.requisition.task_id). Instead of declaring `One2many` fields that
need a working inverse, we use `search_count` / `search` inside compute
methods.

Why: in some installs, the *_extend.py files that declare the inverse
fields fail to load (e.g. the user copied only a subset of the modified
files), and Odoo then refuses to validate the project.task form view with
"Field job_order_id does not exist". By computing counts via search_count
the project.task form becomes valid even when those inverse fields are
missing — the smart buttons will simply show zero until those fields are
loaded properly.

The co-model field declarations (job_order_id on Cost Sheet / Estimation
and task_id on Material Requisition) are kept here for self-containment
and ALSO declared with `_inherit` to merge with any existing *_extend.py
on disk — Odoo's registry tolerates duplicate field declarations across
multiple inheritance classes for the same model, treating them as a
single field.
"""
from odoo import models, fields, api
from odoo.exceptions import ValidationError


#  Co-model extensions

class JobCostSheetJobOrder(models.Model):
    """Adds job_order_id (project.task) to job.cost.sheet."""
    _inherit = 'job.cost.sheet'

    job_order_id = fields.Many2one(
        'project.task',
        string='Job Order (Task)',
        ondelete='set null',
        index=True,
        tracking=True,
        help="Project task that represents the Job Order for this Cost Sheet.",
    )

    @api.onchange('project_id')
    def _onchange_project_id_clear_job_order(self):
        for rec in self:
            if rec.job_order_id and rec.job_order_id.project_id != rec.project_id:
                rec.job_order_id = False

    @api.constrains('job_order_id', 'project_id')
    def _check_job_order_project(self):
        for rec in self:
            if (
                rec.job_order_id
                and rec.project_id
                and rec.job_order_id.project_id != rec.project_id
            ):
                raise ValidationError(
                    f"Job Order task '{rec.job_order_id.name}' belongs to "
                    f"project '{rec.job_order_id.project_id.display_name}', "
                    f"not to this Cost Sheet's project "
                    f"'{rec.project_id.display_name}'."
                )


class JobEstimationJobOrder(models.Model):
    """Adds job_order_id (project.task) to job.estimation."""
    _inherit = 'job.estimation'

    job_order_id = fields.Many2one(
        'project.task',
        string='Job Order (Task)',
        ondelete='set null',
        index=True,
        tracking=True,
        help="Project task that represents the Job Order for this Estimation.",
    )

    @api.onchange('project_id')
    def _onchange_project_id_clear_job_order(self):
        for rec in self:
            if rec.job_order_id and rec.job_order_id.project_id != rec.project_id:
                rec.job_order_id = False

    @api.constrains('job_order_id', 'project_id')
    def _check_job_order_project(self):
        for rec in self:
            if (
                rec.job_order_id
                and rec.project_id
                and rec.job_order_id.project_id != rec.project_id
            ):
                raise ValidationError(
                    f"Job Order task '{rec.job_order_id.name}' belongs to "
                    f"project '{rec.job_order_id.project_id.display_name}', "
                    f"not to this Estimation's project "
                    f"'{rec.project_id.display_name}'."
                )


class MaterialRequisitionTask(models.Model):
    """Adds task_id (project.task) to material.requisition."""
    _inherit = 'material.requisition'

    task_id = fields.Many2one(
        'project.task',
        string='Task',
        ondelete='set null',
        index=True,
        help="Project task the requisition is raised for.",
    )


#  project.task — main extension (NO One2many to avoid inverse-field issues)

class ProjectTask(models.Model):
    """
    Extend project.task with smart-button counts that use search_count
    instead of One2many, so the form view stays valid even when the
    inverse-side fields on the co-models are temporarily unavailable.
    """
    _inherit = 'project.task'

    # ─── Smart-button counts (computed via search_count, not One2many) ──
    cost_sheet_count = fields.Integer(
        compute='_compute_cm_counts', string='Cost Sheets',
    )
    estimation_count = fields.Integer(
        compute='_compute_cm_counts', string='Estimations',
    )
    material_requisition_count = fields.Integer(
        compute='_compute_cm_counts', string='Requisitions',
    )
    # Backward-compatible alias.
    requisition_count = fields.Integer(
        related='material_requisition_count',
        string='Requisitions (alias)',
        readonly=True,
    )
    is_used_as_job_order = fields.Boolean(
        compute='_compute_cm_counts', string='Used as Job Order',
    )

    cm_cost_sheet_id = fields.Many2one(
        'job.cost.sheet',
        string='Cost Sheet',
        compute='_compute_cm_cost_sheet_id',
        help='Cost Sheet linked to this task, resolved from its project.',
    )

    # installs do not crash the registry build.
    cm_timesheet_ids = fields.One2many(
        'account.analytic.line', 'task_id',
        string='CM Timesheets (deprecated)',
    )

    # ─── Computes ────────────────────────────────────────────────────────
    def _compute_cm_counts(self):
        """
        Use search_count instead of len(self.one2many_ids). This keeps the
        compute working even if the inverse field on the co-model has not
        been declared yet at registry-build time.
        """
        Sheet = self.env['job.cost.sheet'].sudo()
        Estim = self.env['job.estimation'].sudo()
        Req = self.env['material.requisition'].sudo()
        for rec in self:
            # Defensive: only search when we have an id (skip new records).
            if not rec.id:
                rec.cost_sheet_count = 0
                rec.estimation_count = 0
                rec.material_requisition_count = 0
                rec.is_used_as_job_order = False
                continue

            # Each search is wrapped in try/except because a missing inverse
            # field would otherwise still raise; this lets the form render
            # even in degraded states.
            try:
                cs = Sheet.search_count([('job_order_id', '=', rec.id)])
            except Exception:
                cs = 0
            try:
                es = Estim.search_count([('job_order_id', '=', rec.id)])
            except Exception:
                es = 0
            try:
                rq = Req.search_count([('task_id', '=', rec.id)])
            except Exception:
                rq = 0

            rec.cost_sheet_count = cs
            rec.estimation_count = es
            rec.material_requisition_count = rq
            rec.is_used_as_job_order = bool(cs or es)

    @api.depends('project_id')
    def _compute_cm_cost_sheet_id(self):
        Sheet = self.env['job.cost.sheet'].sudo()
        for rec in self:
            if not rec.project_id:
                rec.cm_cost_sheet_id = False
                continue
            sheet = Sheet.search(
                [('project_id', '=', rec.project_id.id),
                 ('state', 'not in', ('cancelled', 'done'))],
                order='date_start desc, id desc', limit=1,
            )
            if not sheet:
                sheet = Sheet.search(
                    [('project_id', '=', rec.project_id.id)],
                    order='date_start desc, id desc', limit=1,
                )
            rec.cm_cost_sheet_id = sheet or False

    # ─── Smart-button actions ────────────────────────────────────────────
    def action_view_cost_sheets(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Cost Sheets',
            'res_model': 'job.cost.sheet',
            'view_mode': 'list,form',
            'domain': [('job_order_id', '=', self.id)],
            'context': {
                'default_job_order_id': self.id,
                'default_project_id': self.project_id.id or False,
            },
        }

    def action_view_estimations(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Estimations',
            'res_model': 'job.estimation',
            'view_mode': 'list,form',
            'domain': [('job_order_id', '=', self.id)],
            'context': {
                'default_job_order_id': self.id,
                'default_project_id': self.project_id.id or False,
            },
        }

    def action_view_material_requisitions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Material Requisitions',
            'res_model': 'material.requisition',
            'view_mode': 'list,form',
            'domain': [('task_id', '=', self.id)],
            'context': {
                'default_task_id': self.id,
                'default_project_id': self.project_id.id or False,
            },
        }
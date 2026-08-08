from odoo import models, fields, api


class ProjectProject(models.Model):
    _inherit = 'project.project'

    # ─── Project-level relations to Cost Sheets / Estimations ────────────────
    # Both relations are keyed on project_id of the related model. This is the
    # equals this project shows up here automatically, regardless of any
    # legacy task / job-order linkage.
    cost_sheet_ids = fields.One2many(
        'job.cost.sheet', 'project_id', string='Cost Sheets')
    cost_sheet_count = fields.Integer(
        compute='_compute_cost_sheet_count', string='Cost Sheets')

    estimation_ids = fields.One2many(
        'job.estimation', 'project_id', string='Estimations')
    estimation_count = fields.Integer(
        compute='_compute_estimation_count', string='Estimations')

    @api.depends('cost_sheet_ids')
    def _compute_cost_sheet_count(self):
        for rec in self:
            rec.cost_sheet_count = len(rec.cost_sheet_ids)

    @api.depends('estimation_ids')
    def _compute_estimation_count(self):
        for rec in self:
            rec.estimation_count = len(rec.estimation_ids)

    # ─── Smart-button actions ────────────────────────────────────────────────
    def action_view_cost_sheets(self):
        """Open every Cost Sheet whose project_id is this project."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Cost Sheets',
            'res_model': 'job.cost.sheet',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }

    def action_view_estimations(self):
        """Open every Estimation whose project_id is this project."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Estimations',
            'res_model': 'job.estimation',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }

    def action_view_job_order_tasks(self):
        """
        Open this project's tasks filtered to stages flagged as Job Order
        stages. Kept for the task-based "Job Orders" workflow.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Job Order Tasks',
            'res_model': 'project.task',
            'view_mode': 'list,kanban,form',
            'domain': [
                ('project_id', '=', self.id),
                ('stage_id.is_job_order_stage', '=', True),
            ],
            'context': {
                'default_project_id': self.id,
                'search_default_project_id': self.id,
            },
        }

from odoo import models, fields, api
from odoo.exceptions import ValidationError


class JobCostSheetExtend(models.Model):
    """
    Adds a Many2one link from a Cost Sheet to a project.task record that acts
    as its "Job Order". The task is constrained to belong to the same project
    as the cost sheet (domain enforced both in the UI and as an onchange guard,
    plus a server-side @api.constrains for programmatic callers).
    """
    _inherit = 'job.cost.sheet'

    # Many2one to project.task. Domain is applied client-side in the view;
    # we keep the field permissive at the model level so that loading records
    # whose project later changes does not break anything.
    # ondelete='set null' prevents orphan cascades if the task is deleted.
    job_order_id = fields.Many2one(
        'project.task',
        string='Job Order (Task)',
        ondelete='set null',
        index=True,
        tracking=True,
        help="Project task that represents the Job Order for this Cost Sheet. "
             "Only tasks belonging to the selected Project are valid.",
    )

    @api.onchange('project_id')
    def _onchange_project_id_clear_job_order(self):
        """
        If the project is changed and the previously-picked job order task
        does not belong to the new project, clear it to avoid leaving a
        stale cross-project reference.
        """
        for rec in self:
            if rec.job_order_id and rec.job_order_id.project_id != rec.project_id:
                rec.job_order_id = False

    @api.constrains('job_order_id', 'project_id')
    def _check_job_order_project(self):
        """
        Server-side guard — blocks saving when the selected Job Order task
        does not belong to the Cost Sheet's project. Catches programmatic
        writes that bypass the UI domain.
        """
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

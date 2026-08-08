from odoo import models, fields, api
from odoo.exceptions import ValidationError


class JobEstimationExtend(models.Model):
    """
    Adds a Many2one link from an Estimation to a project.task ("Job Order").
    Mirrors the pattern applied to job.cost.sheet.
    """
    _inherit = 'job.estimation'

    job_order_id = fields.Many2one(
        'project.task',
        string='Job Order (Task)',
        ondelete='set null',
        index=True,
        tracking=True,
        help="Project task that represents the Job Order for this Estimation. "
             "Only tasks belonging to the selected Project are valid.",
    )

    @api.onchange('project_id')
    def _onchange_project_id_clear_job_order(self):
        for rec in self:
            if rec.job_order_id and rec.job_order_id.project_id != rec.project_id:
                rec.job_order_id = False

    @api.constrains('job_order_id', 'project_id')
    def _check_job_order_project(self):
        """
        Server-side guard — blocks saving when the selected Job Order task
        does not belong to the Estimation's project.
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
                    f"not to this Estimation's project "
                    f"'{rec.project_id.display_name}'."
                )

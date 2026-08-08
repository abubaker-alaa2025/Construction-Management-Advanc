from odoo import models, fields


class ProjectTaskType(models.Model):
    """
    Extend project.task.type (task stages) with a flag indicating whether
    a given stage is a "Job Order" stage.

    The "Job Order" menu/action filters tasks to only those sitting in a
    stage where is_job_order_stage = True.
    """
    _inherit = 'project.task.type'

    is_job_order_stage = fields.Boolean(
        string='Job Order Stage',
        default=False,
        help="If checked, tasks in this stage will be shown when the user "
             "clicks the Job Order menu/action.",
    )

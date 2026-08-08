from odoo import models, fields


class MaterialRequisitionExtend(models.Model):
    """
    Adds a Many2one from a Material Requisition to a project.task so that the
    project.task form can display requisitions as an embedded One2many tab.
    """
    _inherit = 'material.requisition'

    task_id = fields.Many2one(
        'project.task',
        string='Task',
        ondelete='set null',
        index=True,
        help="Project task the requisition is raised for.",
    )

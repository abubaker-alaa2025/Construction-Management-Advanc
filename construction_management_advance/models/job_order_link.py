from odoo import models, fields, api
from odoo.exceptions import ValidationError


class _JobOrderMixinFields(models.AbstractModel):
    """Reusable field set + guard for the four downstream documents."""
    _name = 'cm.job.order.link.mixin'
    _description = 'Job Order Link (shared fields)'

    cm_project_id = fields.Many2one(
        'project.project', string='Project', index=True,
        help="Project used to filter the Job Order task list.",
    )
    job_order_id = fields.Many2one(
        'project.task', string='Job Order',
        index=True, ondelete='set null', tracking=True,
        domain="[('project_id', '=', cm_project_id),"
               " ('stage_id.is_job_order_stage', '=', True)]",
        help="Project task (Job Order) this document belongs to. Only "
             "tasks in the selected project and in a Job Order stage "
             "are selectable.",
    )

    @api.constrains('job_order_id', 'cm_project_id')
    def _check_cm_job_order_project(self):
        for rec in self:
            if (rec.job_order_id and rec.cm_project_id
                    and rec.job_order_id.project_id != rec.cm_project_id):
                raise ValidationError(
                    "The selected Job Order does not belong to the "
                    "chosen project."
                )


class SaleOrderJobOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'cm.job.order.link.mixin']

    def _prepare_invoice(self):
        vals = super()._prepare_invoice()
        if self.job_order_id:
            vals['job_order_id'] = self.job_order_id.id
        if self.cm_project_id:
            vals['cm_project_id'] = self.cm_project_id.id
        return vals


class PurchaseOrderJobOrder(models.Model):
    _name = 'purchase.order'
    _inherit = ['purchase.order', 'cm.job.order.link.mixin']

    def _prepare_invoice(self):
        vals = super()._prepare_invoice()
        if self.job_order_id:
            vals['job_order_id'] = self.job_order_id.id
        if self.cm_project_id:
            vals['cm_project_id'] = self.cm_project_id.id
        return vals


class AccountMoveJobOrder(models.Model):
    _name = 'account.move'
    _inherit = ['account.move', 'cm.job.order.link.mixin']

from odoo import models, fields, api


class ConstructionTaskMaterialPlan(models.Model):
    """
    Planned materials for a project task (Material Planning tab).

    Lightweight line model. One2many from project.task.material_plan_ids.
    """
    _name = 'construction.task.material.plan'
    _description = 'Task Material Planning Line'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    task_id = fields.Many2one(
        'project.task',
        string='Task',
        required=True,
        ondelete='cascade',
        index=True,
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        domain=[('type', 'in', ['consu', 'product'])],
    )
    description = fields.Char(string='Description')
    qty = fields.Float(string='Planned Qty', default=1.0, digits=(16, 4))
    uom_id = fields.Many2one('uom.uom', string='UoM')

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.description = self.product_id.name
            self.uom_id = self.product_id.uom_id


class ConstructionTaskMaterialConsumed(models.Model):
    """
    Consumed materials for a project task (Consumed Material tab).
    Same shape as the planning line but semantically different — represents
    what was actually used on the task.
    """
    _name = 'construction.task.material.consumed'
    _description = 'Task Consumed Material Line'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    task_id = fields.Many2one(
        'project.task',
        string='Task',
        required=True,
        ondelete='cascade',
        index=True,
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        domain=[('type', 'in', ['consu', 'product'])],
    )
    description = fields.Char(string='Description')
    qty = fields.Float(string='Consumed Qty', default=1.0, digits=(16, 4))
    uom_id = fields.Many2one('uom.uom', string='UoM')

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.description = self.product_id.name
            self.uom_id = self.product_id.uom_id

from odoo import models, fields


class ConstructionJobType(models.Model):
    _name = 'construction.job.type'
    _description = 'Construction Job Type'
    _order = 'sequence, name'

    name = fields.Char(string='Name', required=True, translate=True)
    code = fields.Char(string='Code')
    sequence = fields.Integer(default=10)
    type = fields.Selection([
        ('material', 'Material'),
        ('labour', 'Labour'),
        ('overhead', 'Other Costs'),
        ('replacement', 'Replacement Items'),
        ('equipment', 'Equipment'),
    ], string='Type', required=True, default='material')
    active = fields.Boolean(default=True)
    description = fields.Text(string='Description')

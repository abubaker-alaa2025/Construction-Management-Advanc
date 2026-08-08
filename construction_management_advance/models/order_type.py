from odoo import models, fields


class OrderType(models.Model):
    """Dynamic list of Order Types used on Purchase Requisition lines.

    Values maintained here are reflected on the `order_type_id` field of
    material.requisition.line (shown next to the Vendor field on the
    requisition form).
    """
    _name = 'order.type'
    _description = 'Order Type'
    _order = 'sequence, name'

    name = fields.Char(string='Order Type', required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company', string='Company',
        default=lambda self: self.env.company)

    _sql_constraints = [
        ('name_uniq', 'unique(name, company_id)',
         'An Order Type with this name already exists.'),
    ]

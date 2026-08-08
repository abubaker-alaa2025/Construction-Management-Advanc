from odoo import models, fields, api


class ConstructionSubcontractor(models.Model):
    _name = 'construction.subcontractor'
    _description = 'Construction Subcontractor'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='Name', required=True, tracking=True)
    partner_id = fields.Many2one('res.partner', string='Contact', required=True)
    email = fields.Char(related='partner_id.email', store=True)
    phone = fields.Char(related='partner_id.phone', store=True)
    street = fields.Char(related='partner_id.street', store=True)
    city = fields.Char(related='partner_id.city', store=True)
    country_id = fields.Many2one('res.country', related='partner_id.country_id', store=True)

    specialization = fields.Char(string='Specialization')
    contractor_type = fields.Selection([
        ('civil', 'Civil'),
        ('electrical', 'Electrical'),
        ('mechanical', 'Mechanical'),
        ('finishing', 'Finishing'),
        ('other', 'Other'),
    ], string='Type', default='civil')
    active = fields.Boolean(default=True)
    notes = fields.Text(string='Notes')

    # Relations
    job_order_ids = fields.Many2many(
        'construction.job.order', string='Job Orders',
        relation='construction_job_order_subcontractor_rel',
        column1='subcontractor_id', column2='job_order_id',
    )
    cost_line_ids = fields.Many2many(
        'job.cost.line', string='Cost Lines',
        relation='construction_cost_line_subcontractor_rel',
        column1='subcontractor_id', column2='cost_line_id',
    )

    job_order_count = fields.Integer(compute='_compute_counts', string='Job Orders')
    cost_line_count = fields.Integer(compute='_compute_counts', string='Cost Lines')

    @api.depends('job_order_ids', 'cost_line_ids')
    def _compute_counts(self):
        for rec in self:
            rec.job_order_count = len(rec.job_order_ids)
            rec.cost_line_count = len(rec.cost_line_ids)

    def action_view_job_orders(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Job Orders',
            'res_model': 'construction.job.order',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.job_order_ids.ids)],
        }

    # ─── Keep res.partner.is_subcontractor in sync ───────────────────────
    # res.partner.is_subcontractor. That flag is a stored compute with no
    # automatic dependency on this model, so we refresh the affected
    # partners whenever a subcontractor is created, re-linked, or removed.
    def _cm_refresh_partner_flag(self, partners):
        partners = partners.exists()
        if partners:
            partners._compute_is_subcontractor()

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._cm_refresh_partner_flag(records.mapped('partner_id'))
        return records

    def write(self, vals):
        old_partners = self.mapped('partner_id')
        res = super().write(vals)
        self._cm_refresh_partner_flag(old_partners | self.mapped('partner_id'))
        return res

    def unlink(self):
        partners = self.mapped('partner_id')
        res = super().unlink()
        self._cm_refresh_partner_flag(partners)
        return res

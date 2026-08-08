from odoo import models, fields, api


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Subcontractor record. Used to drive the Vendor field domain on
    # Purchase Requisition lines: the field lets the user pick from ALL
    # contacts, but the dropdown is filtered to subcontractors only.
    is_subcontractor = fields.Boolean(
        string='Is Subcontractor',
        compute='_compute_is_subcontractor',
        store=True,
        index=True,
    )

    @api.depends()
    def _compute_is_subcontractor(self):
        # A partner is a subcontractor when at least one
        # construction.subcontractor record points at it.
        subs = self.env['construction.subcontractor'].search([
            ('partner_id', 'in', self.ids),
        ])
        sub_partner_ids = set(subs.mapped('partner_id').ids)
        for partner in self:
            partner.is_subcontractor = partner.id in sub_partner_ids

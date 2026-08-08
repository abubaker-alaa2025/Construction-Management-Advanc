from odoo import models, fields, api


class SaleOrder(models.Model):
    _inherit = ['sale.order', 'construction.saudi.calendar.mixin']
    _name = 'sale.order'

    om_date_start = fields.Date(string='O&M Start Date')
    om_date_end = fields.Date(string='O&M End Date')

    om_contract_months = fields.Integer(
        string='Contract Duration (Months)',
        compute='_compute_om_duration', store=True,
    )
    om_contract_days = fields.Integer(
        string='Contract Duration (Days)',
        compute='_compute_om_duration', store=True,
        help='Working days (excl. Fri & holidays) in the partial-month '
             'period after the full contract months.',
    )
    om_duration_display = fields.Char(
        string='Contract Duration',
        compute='_compute_om_duration', store=True,
    )

    om_remaining_months = fields.Integer(
        string='Remaining Months',
        compute='_compute_om_remaining', store=False)
    om_remaining_days = fields.Integer(
        string='Remaining Days',
        compute='_compute_om_remaining', store=False)
    om_remaining_display = fields.Char(
        string='Remaining Duration',
        compute='_compute_om_remaining', store=False)

    @api.depends('om_date_start', 'om_date_end')
    def _compute_om_duration(self):
        for rec in self:
            months, days = rec._calculate_duration_with_exclusions(
                rec.om_date_start, rec.om_date_end)
            rec.om_contract_months = months
            rec.om_contract_days = days
            rec.om_duration_display = (
                rec._build_remaining_months_display(months, days))

    def _compute_om_remaining(self):
        today = fields.Date.today()
        for rec in self:
            start = rec.om_date_start
            end = rec.om_date_end
            if not end or not start or today >= end:
                rec.om_remaining_months = 0
                rec.om_remaining_days = 0
                rec.om_remaining_display = rec._build_remaining_months_display(
                    0, 0)
                continue
            countdown_from = today if today > start else start
            months, days = rec._calculate_duration_with_exclusions(
                countdown_from, end)
            rec.om_remaining_months = months
            rec.om_remaining_days = days
            rec.om_remaining_display = (
                rec._build_remaining_months_display(months, days))

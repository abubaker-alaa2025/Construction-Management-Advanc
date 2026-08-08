from odoo import models, fields


class ConstructionTimesheetEntryType(models.Model):
    """
    Configurable Timesheet Entry Type — drives the dynamic Worker / Equipment
    behaviour in project task timesheet entries.

    Two records ship out of the box (Worker, Equipment) but admins can add
    new types later. Each record carries a `code` that the UI uses to apply
    type-specific behaviour:

        * code == 'worker'     → require Employee
        * code == 'equipment'  → hide Employee
        * any other code       → behaves like Worker by default

    The `requires_employee` boolean lets a configuration record opt in/out of
    the employee requirement without relying solely on the code.
    """
    _name = 'construction.timesheet.entry.type'
    _description = 'Timesheet Entry Type'
    _order = 'sequence, name'

    name = fields.Char(string='Name', required=True, translate=True)
    code = fields.Char(
        string='Code',
        required=True,
        help='Technical code — used by the UI for behaviour switching '
             '(e.g. "worker", "equipment").',
    )
    sequence = fields.Integer(default=10)
    requires_employee = fields.Boolean(
        string='Requires Employee',
        default=True,
        help='When enabled, an Employee must be selected on timesheet '
             'entries that use this type.',
    )
    active = fields.Boolean(default=True)
    description = fields.Text(string='Description')

    _sql_constraints = [
        ('code_uniq', 'unique(code)',
         'Timesheet Entry Type code must be unique.'),
    ]

from odoo import models, fields, api
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):
    """
    GM approval delegation surfaced on the Employee form.

    The delegation itself lives on res.users (see res_users.py) because
    the approval logic — construction.job.cost.sheet.action_gm_approve →
    res.users._cm_user_can_gm_approve — is user-based. Not every employee
    has a linked login, so these fields are `related` to the employee's
    user_id and are only meaningful when such a user exists.

    Surfacing them here lets the General Manager open their own employee
    record and nominate a stand-in from a dedicated "GM Delegation" tab,
    instead of needing Settings › Users access.
    """
    _inherit = 'hr.employee'

    # related (not readonly) so edits on the employee form write straight
    # through to the underlying res.users record.
    cm_gm_delegate_user_id = fields.Many2one(
        related='user_id.cm_gm_delegate_user_id',
        readonly=False,
        string='Approval Delegate',
    )
    cm_gm_delegate_from = fields.Date(
        related='user_id.cm_gm_delegate_from',
        readonly=False,
        string='Delegation From',
    )
    cm_gm_delegate_to = fields.Date(
        related='user_id.cm_gm_delegate_to',
        readonly=False,
        string='Delegation To',
    )

    cm_pm_delegate_user_id = fields.Many2one(
        related='user_id.cm_pm_delegate_user_id', readonly=False,
        string='PM Approval Delegate')
    cm_pm_delegate_from = fields.Date(
        related='user_id.cm_pm_delegate_from', readonly=False,
        string='PM Delegation From')
    cm_pm_delegate_to = fields.Date(
        related='user_id.cm_pm_delegate_to', readonly=False,
        string='PM Delegation To')

    cm_fm_delegate_user_id = fields.Many2one(
        related='user_id.cm_fm_delegate_user_id', readonly=False,
        string='FM Approval Delegate')
    cm_fm_delegate_from = fields.Date(
        related='user_id.cm_fm_delegate_from', readonly=False,
        string='FM Delegation From')
    cm_fm_delegate_to = fields.Date(
        related='user_id.cm_fm_delegate_to', readonly=False,
        string='FM Delegation To')

    # "Delegation" tab shows only if the linked user holds ANY approval
    # role; inside it, each role's section shows only for that role.
    cm_is_gm_user = fields.Boolean(
        string='Linked User is GM',
        compute='_compute_cm_approval_role_flags',
    )
    cm_is_pm_user = fields.Boolean(
        string='Linked User is PM',
        compute='_compute_cm_approval_role_flags',
    )
    cm_is_fm_user = fields.Boolean(
        string='Linked User is FM',
        compute='_compute_cm_approval_role_flags',
    )
    cm_is_any_approver = fields.Boolean(
        string='Linked User is an Approver',
        compute='_compute_cm_approval_role_flags',
    )

    @api.depends('user_id')
    def _compute_cm_approval_role_flags(self):
        for emp in self:
            u = emp.user_id
            is_gm = bool(u and u.has_group(
                'construction_management_advance.group_construction_general_manager'))
            is_pm = bool(u and u.has_group(
                'construction_management_advance.group_construction_project_manager'))
            is_fm = bool(u and u.has_group(
                'construction_management_advance.group_construction_financial_manager'))
            emp.cm_is_gm_user = is_gm
            emp.cm_is_pm_user = is_pm
            emp.cm_is_fm_user = is_fm
            emp.cm_is_any_approver = is_gm or is_pm or is_fm

    @api.constrains('cm_gm_delegate_user_id', 'cm_gm_delegate_from',
                    'cm_gm_delegate_to')
    def _check_cm_gm_delegation_requires_user(self):
        """A delegation only makes sense for an employee who has a login,
        because the approval check is user-based. Fail early with a clear
        message rather than silently writing nothing."""
        for emp in self:
            has_any = (emp.cm_gm_delegate_user_id
                       or emp.cm_gm_delegate_from
                       or emp.cm_gm_delegate_to)
            if has_any and not emp.user_id:
                raise ValidationError(
                    'This employee has no linked user account, so an '
                    'approval delegation cannot be set. Use "Create User" '
                    'first, then configure the delegation.'
                )

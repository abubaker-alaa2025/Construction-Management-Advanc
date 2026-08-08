from odoo import models, fields, api
from odoo.exceptions import ValidationError


class ResUsers(models.Model):
    """
    Construction approval-role exclusivity.

    A user must hold AT MOST ONE of the three construction approval-role
    groups (Project Manager, Financial Manager, General Manager). This
    guarantees that the approval buttons on the cost-sheet and estimation
    forms — each protected by its own `groups="..."` attribute — show up
    for exactly the role that owns that step, and never overlap.

    The `User` and `Manager` groups (privilege "Construction") are NOT
    affected by this rule: an approval-role holder is still a regular
    construction user via the implication chain, and may also be a
    Manager separately for the Cancel / Reset to Draft buttons.
    """
    _inherit = 'res.users'

    #
    # When the General Manager is absent, the final (GM) approval step on
    # Cost Sheets and Estimations would otherwise block the whole flow.
    # These fields let an administrator (or the GM themself) nominate a
    # stand-in for a bounded period. The stand-in is allowed to perform
    # the GM approval *only while today falls inside the window*.
    #
    # Scope decision: delegation applies to the GM level ONLY (per the
    # business requirement). PM and FM approvals are unchanged.
    cm_gm_delegate_user_id = fields.Many2one(
        'res.users', string='GM Approval Delegate',
        help='User allowed to perform the General Manager final approval '
             'on behalf of this GM during the delegation window below.',
    )
    cm_gm_delegate_from = fields.Date(
        string='Delegation From',
        help='First day (inclusive) the delegate may approve on the '
             'GM\'s behalf.',
    )
    cm_gm_delegate_to = fields.Date(
        string='Delegation To',
        help='Last day (inclusive) the delegate may approve on the '
             'GM\'s behalf.',
    )

    @api.constrains('cm_gm_delegate_from', 'cm_gm_delegate_to')
    def _check_cm_gm_delegation_window(self):
        for user in self:
            if (user.cm_gm_delegate_from and user.cm_gm_delegate_to
                    and user.cm_gm_delegate_to < user.cm_gm_delegate_from):
                raise ValidationError(
                    'GM delegation "From" date cannot be after the '
                    '"To" date.'
                )

    # Each approval role has its own delegate + window so the right role
    # is delegated independently.
    cm_pm_delegate_user_id = fields.Many2one(
        'res.users', string='PM Approval Delegate',
        help='User allowed to perform Project Manager approval on behalf '
             'of this PM during the delegation window below.',
    )
    cm_pm_delegate_from = fields.Date(string='PM Delegation From')
    cm_pm_delegate_to = fields.Date(string='PM Delegation To')

    cm_fm_delegate_user_id = fields.Many2one(
        'res.users', string='FM Approval Delegate',
        help='User allowed to perform Financial Manager approval on behalf '
             'of this FM during the delegation window below.',
    )
    cm_fm_delegate_from = fields.Date(string='FM Delegation From')
    cm_fm_delegate_to = fields.Date(string='FM Delegation To')

    @api.constrains('cm_pm_delegate_from', 'cm_pm_delegate_to',
                    'cm_fm_delegate_from', 'cm_fm_delegate_to')
    def _check_cm_pm_fm_delegation_window(self):
        for user in self:
            if (user.cm_pm_delegate_from and user.cm_pm_delegate_to
                    and user.cm_pm_delegate_to < user.cm_pm_delegate_from):
                raise ValidationError(
                    'PM delegation "From" date cannot be after the "To" date.')
            if (user.cm_fm_delegate_from and user.cm_fm_delegate_to
                    and user.cm_fm_delegate_to < user.cm_fm_delegate_from):
                raise ValidationError(
                    'FM delegation "From" date cannot be after the "To" date.')

    def _cm_user_can_role_approve(self, role):
        """Generic role approval check (role in 'pm','fm','gm').

        True if the current user holds the role's group OR is the active
        delegate of someone for that role (today inside the window).
        """
        group_xmlid = {
            'pm': 'construction_management_advance.group_construction_project_manager',
            'fm': 'construction_management_advance.group_construction_financial_manager',
            'gm': 'construction_management_advance.group_construction_general_manager',
        }.get(role)
        if not group_xmlid:
            return False
        user = self.env.user
        if user.has_group(group_xmlid):
            return True
        today = fields.Date.context_today(self)
        delegate_field = f'cm_{role}_delegate_user_id'
        from_field = f'cm_{role}_delegate_from'
        to_field = f'cm_{role}_delegate_to'
        delegating = self.sudo().search([
            (delegate_field, '=', user.id),
            (from_field, '<=', today),
            (to_field, '>=', today),
        ], limit=1)
        return bool(delegating)

    @api.model
    def _cm_user_can_gm_approve(self):
        """Return True if the CURRENT user may perform GM-level approval.

        Two ways to qualify:
          1. The user directly holds the General Manager group, OR
          2. The user is the active delegate of some GM whose delegation
             window includes today.
        """
        user = self.env.user
        if user.has_group(
                'construction_management_advance.group_construction_general_manager'):
            return True
        today = fields.Date.context_today(self)
        delegating_gm = self.sudo().search([
            ('cm_gm_delegate_user_id', '=', user.id),
            ('cm_gm_delegate_from', '<=', today),
            ('cm_gm_delegate_to', '>=', today),
        ], limit=1)
        return bool(delegating_gm)

    #
    # A daily scheduled action (ir.cron) calls this method. Any user whose
    # delegation window has already ended (cm_gm_delegate_to strictly
    # before today) has its three delegation fields cleared. This is a
    # visual/data cleanup step only — _cm_user_can_gm_approve already
    # blocks out-of-window delegates in real time, so security never
    # depends on the cron having run.
    # by the approval buttons). Returns the set of users allowed to
    # perform GM-level approval RIGHT NOW: every General Manager, plus
    # any user who is an active delegate of a GM (today inside window).
    @api.model
    def _cm_role_approver_users(self, role):
        """Users allowed to perform `role` approval now (role holders +
        active delegates for that role)."""
        group_xmlid = {
            'pm': 'construction_management_advance.group_construction_project_manager',
            'fm': 'construction_management_advance.group_construction_financial_manager',
            'gm': 'construction_management_advance.group_construction_general_manager',
        }.get(role)
        if not group_xmlid:
            return self.browse()
        candidates = self.sudo().search([
            ('active', '=', True),
            ('share', '=', False),
        ])
        approvers = candidates.filtered(lambda u: u.has_group(group_xmlid))
        today = fields.Date.context_today(self)
        delegate_field = f'cm_{role}_delegate_user_id'
        active_delegations = self.sudo().search([
            (delegate_field, '!=', False),
            (f'cm_{role}_delegate_from', '<=', today),
            (f'cm_{role}_delegate_to', '>=', today),
        ])
        approvers |= active_delegations.mapped(delegate_field)
        return approvers

    @api.model
    def _cm_gm_approver_users(self):
        # Backwards-compatible wrapper — GM approvers now come from the
        # generic per-role resolver.
        return self._cm_role_approver_users('gm')

    @api.model
    def _cm_cron_clear_expired_gm_delegations(self):
        """Daily cleanup — clears every expired PM/FM/GM delegation."""
        today = fields.Date.context_today(self)
        for role in ('pm', 'fm', 'gm'):
            to_field = f'cm_{role}_delegate_to'
            expired = self.sudo().search([
                (to_field, '!=', False),
                (to_field, '<', today),
            ])
            if expired:
                expired.write({
                    f'cm_{role}_delegate_user_id': False,
                    f'cm_{role}_delegate_from': False,
                    f'cm_{role}_delegate_to': False,
                })
        return True

    # Tuple of XML-IDs for the three mutually exclusive approval roles.
    # Kept as a class attribute so it's easy to extend in the future
    # (e.g. if a Sales Manager approval step is ever added).
    _CONSTRUCTION_APPROVAL_ROLE_XMLIDS = (
        'construction_management_advance.group_construction_project_manager',
        'construction_management_advance.group_construction_financial_manager',
        'construction_management_advance.group_construction_general_manager',
    )

    @api.constrains('groups_id')
    def _check_construction_approval_role_exclusive(self):
        # Resolve the three approval-role groups once for the whole batch.
        # Using sudo() because regular users may not have read access to
        # res.groups, but the constraint must still be checkable when an
        # administrator updates the user's groups.
        approval_groups = self.env['res.groups']
        for xmlid in self._CONSTRUCTION_APPROVAL_ROLE_XMLIDS:
            grp = self.env.ref(xmlid, raise_if_not_found=False)
            if grp:
                approval_groups |= grp
        if not approval_groups:
            # Module not fully loaded yet (e.g. during install) — skip.
            return

        for user in self:
            held = user.groups_id & approval_groups
            if len(held) > 1:
                names = ', '.join(held.mapped('name'))
                raise ValidationError(
                    f'User "{user.name}" cannot hold more than one '
                    f'construction approval role at the same time. '
                    f'Currently assigned: {names}. '
                    f'Please keep only one of: Project Manager, '
                    f'Financial Manager, or General Manager.'
                )

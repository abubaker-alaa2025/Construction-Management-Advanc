from odoo import models, fields, api


class ConstructionApprovalActivityMixin(models.AbstractModel):
    """
    Shared helpers to raise/close approval activities for every
    approval level (PM, FM, GM).

    When a record enters a stage that waits for a given role's approval,
    we create a To-Do activity for EVERY user who may perform that
    approval. Once the record moves past that stage, the matching
    activities are cleared.

    - PM / FM approvers -> all users holding the respective group.
    - GM approvers       -> all General Managers PLUS any currently-active
                            delegate (see res.users._cm_gm_approver_users).

    Any model inheriting this mixin must also inherit mail.activity.mixin
    (all three approval models already do).
    """
    _name = 'construction.gm.approval.activity.mixin'
    _description = 'Construction Approval Activity Helper'

    _CM_TODO_XMLID = 'mail.mail_activity_data_todo'

    _CM_ROLE_GROUPS = {
        'pm': 'construction_management_advance.group_construction_project_manager',
        'fm': 'construction_management_advance.group_construction_financial_manager',
        'gm': 'construction_management_advance.group_construction_general_manager',
    }
    _CM_ROLE_LABELS = {
        'pm': 'Project Manager approval required',
        'fm': 'Financial Manager approval required',
        'gm': 'General Manager approval required',
    }

    # --- GM button visibility (unchanged behaviour) ---
    cm_can_gm_approve = fields.Boolean(
        string='Can GM Approve',
        compute='_compute_cm_can_gm_approve',
        help='True for the current user if they may perform GM-level '
             'approval right now (General Manager, or an active delegate).',
    )
    cm_can_pm_approve = fields.Boolean(
        string='Can PM Approve', compute='_compute_cm_can_role_approve')
    cm_can_fm_approve = fields.Boolean(
        string='Can FM Approve', compute='_compute_cm_can_role_approve')

    def _compute_cm_can_gm_approve(self):
        can = self.env['res.users']._cm_user_can_role_approve('gm')
        for rec in self:
            rec.cm_can_gm_approve = can

    def _compute_cm_can_role_approve(self):
        users = self.env['res.users']
        can_pm = users._cm_user_can_role_approve('pm')
        can_fm = users._cm_user_can_role_approve('fm')
        for rec in self:
            rec.cm_can_pm_approve = can_pm
            rec.cm_can_fm_approve = can_fm

    # --- Approver resolution per role ---
    def _cm_role_approver_users(self, role):
        """Return the users allowed to perform the given role's approval."""
        if role == 'gm':
            return self.env['res.users']._cm_gm_approver_users()
        group_xmlid = self._CM_ROLE_GROUPS.get(role)
        if not group_xmlid:
            return self.env['res.users'].browse()
        candidates = self.env['res.users'].sudo().search([
            ('active', '=', True),
            ('share', '=', False),
        ])
        return candidates.filtered(lambda u: u.has_group(group_xmlid))

    def _cm_role_summary(self, role):
        """Activity label for a role. Overridable per model if needed."""
        return self._CM_ROLE_LABELS.get(role, 'Approval required')

    # --- Create / clear activities for a role ---
    def _cm_create_role_activities(self, role):
        approvers = self._cm_role_approver_users(role)
        if not approvers:
            return
        act_type = self.env.ref(self._CM_TODO_XMLID, raise_if_not_found=False)
        if not act_type:
            return
        summary = self._cm_role_summary(role)
        for rec in self:
            existing_user_ids = rec.activity_ids.filtered(
                lambda a: a.activity_type_id == act_type
                and a.summary == summary
            ).mapped('user_id').ids
            for user in approvers:
                if user.id in existing_user_ids:
                    continue
                rec.activity_schedule(
                    self._CM_TODO_XMLID,
                    user_id=user.id,
                    summary=summary,
                )

    def _cm_clear_role_activities(self, role):
        act_type = self.env.ref(self._CM_TODO_XMLID, raise_if_not_found=False)
        if not act_type:
            return
        summary = self._cm_role_summary(role)
        for rec in self:
            todo = rec.activity_ids.filtered(
                lambda a: a.activity_type_id == act_type
                and a.summary == summary
            )
            if todo:
                todo.unlink()

    def _cm_gm_activity_summary(self):
        self.ensure_one()
        return self._CM_ROLE_LABELS['gm']

    def _cm_create_gm_activities(self):
        return self._cm_create_role_activities('gm')

    def _cm_clear_gm_activities(self):
        return self._cm_clear_role_activities('gm')

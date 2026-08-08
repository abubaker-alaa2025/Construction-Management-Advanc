from odoo import models, fields, api
from odoo.exceptions import UserError


class MaterialRequisition(models.Model):
    _name = 'material.requisition'
    _description = 'Purchase Requisition'
    _inherit = ['mail.thread', 'mail.activity.mixin',
                'construction.gm.approval.activity.mixin']
    _order = 'requisition_date desc, id desc'

    number = fields.Char(string='Reference', readonly=True, copy=False, default='New')

    # Two-step approval cycle for Purchase Requisitions:
    #
    #   draft → gm_approval → pm_approval → approved → po_created → received
    #
    #   1. General Manager approves first        (gm_approval  → pm_approval)
    #   2. Purchase Manager approves second      (pm_approval  → approved)
    #
    # "Purchase Manager" is ANY user in the standard Odoo group
    # "Purchase / Administrator" (purchase.group_purchase_manager).
    #
    # Legacy intermediate states 'dept_approval' and 'ir_approval' are kept
    # in the selection so historical records still display correctly, but no
    # button puts a record into them any more.
    state = fields.Selection([
        ('draft',         'New'),
        ('gm_approval',   'Waiting GM Approval'),
        ('pm_approval',   'Waiting Purchase Manager Approval'),
        ('dept_approval', 'Waiting Dept. Approval (legacy)'),
        ('ir_approval',   'Waiting IR Approval (legacy)'),
        ('approved',      'Approved'),
        ('po_created',    'Picking / PO Created'),
        ('received',      'Received'),
        ('rejected',      'Rejected'),
    ], default='draft', tracking=True, index=True)

    employee_id = fields.Many2one(
        'hr.employee', string='Employee', required=True,
        default=lambda self: self.env.user.employee_id,
    )
    department_id = fields.Many2one(
        'hr.department', related='employee_id.department_id', store=True)
    requisition_responsible_id = fields.Many2one(
        'res.users', string='Responsible',
        default=lambda self: self.env.user,
    )

    # only if they are a Project Manager; otherwise it is read-only.
    cm_user_is_pm = fields.Boolean(
        string='Current User is PM', compute='_compute_cm_user_is_pm')

    def _compute_cm_user_is_pm(self):
        is_pm = self.env.user.has_group(
            'construction_management_advance.group_construction_project_manager')
        for rec in self:
            rec.cm_user_is_pm = is_pm
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    project_id = fields.Many2one('project.project', string='Project')
    analytic_account_id = fields.Many2one(
        'account.analytic.account', string='Analytic Account')
    # by the requisition's project. (Was construction.job.order before;
    # unified so it flows through to POs and vendor bills.)
    job_order_id = fields.Many2one(
        'project.task', string='Job Order',
        index=True, ondelete='set null',
        domain="[('project_id', '=', project_id),"
               " ('stage_id.is_job_order_stage', '=', True)]",
        help="Project task (Job Order) this requisition is raised for. "
             "Only tasks in the selected project and in a Job Order stage "
             "are selectable.")

    requisition_date = fields.Date(
        string='Requisition Date', default=fields.Date.today)
    received_date = fields.Date(string='Received Date')
    requisition_deadline = fields.Date(string='Deadline')

    # Approval trail
    confirmed_by = fields.Many2one('res.users', readonly=True)
    confirmed_date = fields.Date(readonly=True)
    # Legacy fields kept so historical data does not break.
    dept_approved_by = fields.Many2one(
        'res.users', string='Dept. Approver (legacy)', readonly=True)
    dept_approved_date = fields.Date(
        string='Dept. Approval Date (legacy)', readonly=True)
    approved_by = fields.Many2one(
        'res.users', string='GM Approver', readonly=True)
    approved_date = fields.Date(string='GM Approval Date', readonly=True)
    # (any member of the standard "Purchase / Administrator" group).
    pm_approved_by = fields.Many2one(
        'res.users', string='Purchase Manager Approver', readonly=True)
    pm_approved_date = fields.Date(
        string='Purchase Manager Approval Date', readonly=True)
    rejected_by = fields.Many2one('res.users', readonly=True)
    rejected_date = fields.Date(readonly=True)

    # perform the Purchase-Manager approval step right now.
    cm_can_purchase_approve = fields.Boolean(
        string='Can Purchase Manager Approve',
        compute='_compute_cm_can_purchase_approve')

    def _compute_cm_can_purchase_approve(self):
        can = self.env.user.has_group('purchase.group_purchase_manager')
        for rec in self:
            rec.cm_can_purchase_approve = can

    # Picking fields
    source_location_id = fields.Many2one('stock.location', string='Source Location')
    destination_location_id = fields.Many2one(
        'stock.location', string='Destination Location')
    picking_type_id = fields.Many2one('stock.picking.type', string='Operation Type')

    # details. One2many fields are NOT copied by default in Odoo, so we
    # opt in with copy=True. The line's `quantity` field carries copy=False
    # (see MaterialRequisitionLine.quantity) so it resets to its default on
    # duplicate while all other line details are preserved.
    line_ids = fields.One2many(
        'material.requisition.line', 'requisition_id', string='Lines',
        copy=True)
    notes = fields.Text(string='Notes')

    # Smart buttons
    po_count = fields.Integer(compute='_compute_counts', string='POs')
    picking_count = fields.Integer(compute='_compute_counts', string='Pickings')

    def _compute_counts(self):
        for rec in self:
            rec.po_count = self.env['purchase.order'].search_count(
                [('origin', 'ilike', rec.number)])
            rec.picking_count = self.env['stock.picking'].search_count(
                [('origin', 'ilike', rec.number)])

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('number', 'New') == 'New':
                vals['number'] = (
                    self.env['ir.sequence'].next_by_code('material.requisition') or 'New'
                )
        return super().create(vals_list)

    @api.onchange('project_id')
    def _onchange_project_id(self):
        if self.project_id:
            self.analytic_account_id = self.project_id.account_id

    def action_submit(self):
        """Submit the requisition. Goes to the GM approval queue first."""
        self.write({
            'state': 'gm_approval',
            'confirmed_by': self.env.user.id,
            'confirmed_date': fields.Date.today(),
        })
        # Waiting for GM: notify GM + active delegates.
        self._cm_create_gm_activities()

    def action_gm_approve(self):
        """
        FIRST approval step — General Manager (or active delegate).

        Moves the requisition from 'gm_approval' to 'pm_approval', where it
        then waits for a Purchase Manager to give the final approval.

        Uses _cm_user_can_gm_approve so an active delegate can
        approve while the GM is away, matching Cost Sheets/Estimations.
        """
        if not self.env['res.users']._cm_user_can_gm_approve():
            raise UserError(
                'Only the General Manager (or an active GM delegate) can '
                'perform the first approval on Purchase Requisitions.')
        # Accept records in the new 'gm_approval' state OR in either legacy
        # waiting state — gives a clean upgrade path for in-flight records.
        records = self.filtered(
            lambda r: r.state in ('gm_approval', 'dept_approval', 'ir_approval'))
        records.write({
            'state': 'pm_approval',
            'approved_by': self.env.user.id,
            'approved_date': fields.Date.today(),
        })
        # Clear the pending GM activities, then raise Purchase-Manager ones.
        records._cm_clear_gm_activities()
        records._cm_create_purchase_activities()

    def action_purchase_approve(self):
        """
        SECOND (final) approval step — Purchase Manager.

        A Purchase Manager is ANY user in the standard Odoo group
        "Purchase / Administrator" (purchase.group_purchase_manager). This
        step flips the requisition into 'approved', which unlocks
        "Create Picking and PO".
        """
        if not self.env.user.has_group('purchase.group_purchase_manager'):
            raise UserError(
                'Only a Purchase Manager (a member of the '
                '"Purchase / Administrator" group) can give the final '
                'approval on Purchase Requisitions.')
        records = self.filtered(lambda r: r.state == 'pm_approval')
        records.write({
            'state': 'approved',
            'pm_approved_by': self.env.user.id,
            'pm_approved_date': fields.Date.today(),
        })
        records._cm_clear_purchase_activities()

    # ─── Purchase-Manager approval activities ────────────────────────────
    _CM_PURCHASE_ACTIVITY_SUMMARY = 'Purchase Manager approval required'

    def _cm_purchase_approver_users(self):
        """Every active internal user in the Purchase / Administrator group."""
        candidates = self.env['res.users'].sudo().search([
            ('active', '=', True), ('share', '=', False)])
        return candidates.filtered(
            lambda u: u.has_group('purchase.group_purchase_manager'))

    def _cm_create_purchase_activities(self):
        approvers = self._cm_purchase_approver_users()
        if not approvers:
            return
        act_xmlid = 'mail.mail_activity_data_todo'
        act_type = self.env.ref(act_xmlid, raise_if_not_found=False)
        if not act_type:
            return
        for rec in self:
            existing = rec.activity_ids.filtered(
                lambda a: a.activity_type_id == act_type
                and a.summary == self._CM_PURCHASE_ACTIVITY_SUMMARY
            ).mapped('user_id').ids
            for user in approvers:
                if user.id in existing:
                    continue
                rec.activity_schedule(
                    act_xmlid, user_id=user.id,
                    summary=self._CM_PURCHASE_ACTIVITY_SUMMARY)

    def _cm_clear_purchase_activities(self):
        act_type = self.env.ref(
            'mail.mail_activity_data_todo', raise_if_not_found=False)
        if not act_type:
            return
        for rec in self:
            todo = rec.activity_ids.filtered(
                lambda a: a.activity_type_id == act_type
                and a.summary == self._CM_PURCHASE_ACTIVITY_SUMMARY)
            if todo:
                todo.unlink()

    # Backwards-compatible aliases. Existing buttons or external code
    # calling the old action names still work.
    def action_approve(self):
        return self.action_gm_approve()

    def action_dept_approve(self):
        # Legacy step removed — route to GM approval (first step).
        return self.action_gm_approve()

    def action_create_po_and_picking(self):
        self.ensure_one()
        po_lines = self.line_ids.filtered(
            lambda l: l.requisition_action == 'purchase_order' and l.product_id)
        picking_lines = self.line_ids.filtered(
            lambda l: l.requisition_action == 'internal_picking' and l.product_id)

        created_pos = self.env['purchase.order']

        if po_lines:
            from collections import defaultdict
            vendor_map = defaultdict(list)
            for line in po_lines:
                key = line.vendor_id.id if line.vendor_id else 0
                vendor_map[key].append(line)

            for vendor_id, lines in vendor_map.items():
                order_lines = []
                for line in lines:
                    line_vals = {
                        'product_id': line.product_id.id,
                        'name': line.description or line.product_id.name or '',
                        'product_qty': line.quantity,
                        'product_uom_id': line.uom_id.id,
                        'price_unit': line.estimated_cost,
                        'date_planned': fields.Date.today(),
                        'job_cost_sheet_id': line.job_cost_sheet_id.id or False,
                        'job_cost_line_id': line.job_cost_line_id.id or False,
                    }
                    # the requisition's project analytic account
                    if self.analytic_account_id:
                        line_vals['analytic_distribution'] = {
                            str(self.analytic_account_id.id): 100
                        }
                    order_lines.append((0, 0, line_vals))
                po_vals = {
                    'partner_id': vendor_id or False,
                    'origin': self.number,
                    'order_line': order_lines,
                    'job_order_id': (
                        self.job_order_id.id if self.job_order_id else False),
                    'cm_project_id': (
                        self.project_id.id if self.project_id else False),
                }
                po = self.env['purchase.order'].create(po_vals)
                created_pos |= po

        if picking_lines:
            picking_type = (
                self.picking_type_id
                or self.env['stock.picking.type'].search([
                    ('code', '=', 'internal'),
                    ('company_id', '=', self.company_id.id),
                ], limit=1)
            )
            src_loc = (self.source_location_id
                       or (picking_type.default_location_src_id if picking_type else False))
            dst_loc = (self.destination_location_id
                       or (picking_type.default_location_dest_id if picking_type else False))

            if picking_type and src_loc and dst_loc:
                moves = []
                for line in picking_lines:
                    moves.append((0, 0, {
                        'product_id': line.product_id.id,
                        'product_uom_qty': line.quantity,
                        'product_uom': line.uom_id.id,
                        'location_id': src_loc.id,
                        'location_dest_id': dst_loc.id,
                    }))
                self.env['stock.picking'].create({
                    'picking_type_id': picking_type.id,
                    'location_id': src_loc.id,
                    'location_dest_id': dst_loc.id,
                    'origin': self.number,
                    'move_ids': moves,
                })

        self.write({'state': 'po_created'})

        if created_pos:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Purchase Orders',
                'res_model': 'purchase.order',
                'view_mode': 'list,form',
                'domain': [('id', 'in', created_pos.ids)],
            }

    def action_receive(self):
        self.write({'state': 'received', 'received_date': fields.Date.today()})

    def action_reject(self):
        self.write({
            'state': 'rejected',
            'rejected_by': self.env.user.id,
            'rejected_date': fields.Date.today(),
        })
        # Drop any pending approval to-dos so they don't linger.
        self._cm_clear_gm_activities()
        self._cm_clear_purchase_activities()

    def action_reset_draft(self):
        self.write({'state': 'draft'})
        self._cm_clear_gm_activities()
        self._cm_clear_purchase_activities()

    def action_view_pos(self):
        return {
            'type': 'ir.actions.act_window', 'name': 'Purchase Orders',
            'res_model': 'purchase.order', 'view_mode': 'list,form',
            'domain': [('origin', 'ilike', self.number)],
        }

    def action_view_pickings(self):
        return {
            'type': 'ir.actions.act_window', 'name': 'Internal Pickings',
            'res_model': 'stock.picking', 'view_mode': 'list,form',
            'domain': [('origin', 'ilike', self.number)],
        }


class MaterialRequisitionLine(models.Model):
    _name = 'material.requisition.line'
    _description = 'Purchase Requisition Line'
    _order = 'sequence, id'

    requisition_id = fields.Many2one(
        'material.requisition', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    requisition_action = fields.Selection([
        ('purchase_order', 'Purchase Order'),
        ('internal_picking', 'Internal Picking'),
    ], string='Action', default='purchase_order', required=True)

    product_id = fields.Many2one(
        'product.product', string='Product',
        domain=[('type', 'in', ['consu', 'product'])],
    )
    description = fields.Char(string='Description')
    quantity = fields.Float(
        string='Qty', default=1.0,
        # detail EXCEPT the quantity, which resets to its default.
        copy=False,
    )
    uom_id = fields.Many2one('uom.uom', string='UOM')
    # Construction Subcontractors first via a default search filter
    # (search_default_subcontractors in the field context, backed by the
    # res.partner search view filter added in res_users_views.xml), while
    # the user can still clear the filter and search every contact.
    vendor_id = fields.Many2one(
        'res.partner', string='Vendor',
        context={'search_default_subcontractors': 1},
    )
    # Dynamic Order Type — values come from the order.type model and are
    # maintained from the Purchase Requisition screen (config menu).
    order_type_id = fields.Many2one(
        'order.type', string='Order Type',
        ondelete='restrict',
    )
    estimated_cost = fields.Float(string='Unit Cost')
    total_cost = fields.Float(compute='_compute_total', store=True)

    job_cost_sheet_id = fields.Many2one('job.cost.sheet', string='Cost Sheet')
    job_cost_line_id = fields.Many2one(
        'job.cost.line', string='Cost Line',
        domain="[('cost_sheet_id','=',job_cost_sheet_id)]",
    )


    @api.depends('quantity', 'estimated_cost')
    def _compute_total(self):
        for rec in self:
            rec.total_cost = rec.quantity * rec.estimated_cost

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.description = self.product_id.name
            self.uom_id = self.product_id.uom_id
            self.estimated_cost = self.product_id.standard_price


    @api.onchange('quantity', 'product_id', 'job_cost_sheet_id',
                  'job_cost_line_id')
    def _onchange_check_cost_sheet_qty(self):
        if (not self.job_cost_sheet_id
                or not self.product_id
                or not self.quantity
                or self.quantity <= 0):
            return

        cost_lines = self.job_cost_sheet_id.cost_line_ids.filtered(
            lambda l: (
                l.line_type == 'material'
                and l.product_id
                and l.product_id.id == self.product_id.id
            )
        )
        planned_qty = sum(cost_lines.mapped('planned_qty'))

        if planned_qty <= 0:
            return {
                'warning': {
                    'title': 'Product Not Planned',
                    'message': (
                        f"The product '{self.product_id.display_name}' is "
                        f"not planned in cost sheet "
                        f"'{self.job_cost_sheet_id.display_name}'.\n"
                        f"You may continue, but this requisition does not "
                        f"match any line on the Cost Sheet."
                    ),
                }
            }

        domain = [
            ('product_id', '=', self.product_id.id),
            ('job_cost_sheet_id', '=', self.job_cost_sheet_id.id),
            ('requisition_id.state', '!=', 'rejected'),
        ]
        if self._origin and self._origin.id:
            domain.append(('id', '!=', self._origin.id))

        other_lines = self.env['material.requisition.line'].search(domain)
        already_requested = sum(other_lines.mapped('quantity'))

        total_requested = already_requested + self.quantity

        if total_requested > planned_qty:
            excess = total_requested - planned_qty
            uom_name = self.uom_id.name or ''
            return {
                'warning': {
                    'title': 'Quantity Exceeds Cost Sheet Plan',
                    'message': (
                        f"Cost Sheet plans {planned_qty:.2f} {uom_name} "
                        f"of '{self.product_id.display_name}'.\n"
                        f"Already requested on other requisitions: "
                        f"{already_requested:.2f} {uom_name}.\n"
                        f"You are requesting now: {self.quantity:.2f} "
                        f"{uom_name}.\n"
                        f"Total: {total_requested:.2f} {uom_name} → "
                        f"exceeds plan by {excess:.2f} {uom_name}.\n\n"
                        f"You may continue, but please verify."
                    ),
                }
            }

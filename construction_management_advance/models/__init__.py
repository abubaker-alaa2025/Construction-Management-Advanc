from . import res_partner
from . import res_users
from . import hr_employee_inherit
from . import job_type
from . import order_type
from . import timesheet_entry_type
from . import subcontractor
# saudi_calendar declares the helper mixin + public-holiday model.
# It must be imported BEFORE the models that inherit the mixin
# (job.cost.sheet, job.estimation, sale.order) so the abstract is
# registered when those subclasses are loaded.
from . import saudi_calendar
from . import gm_approval_activity_mixin
from . import job_cost_sheet
from . import job_cost_line
from . import analytic_line_inherit
from . import job_estimation
from . import job_order
from . import material_requisition
from . import purchase_order_inherit
from . import account_move_inherit
from . import sale_order_inherit
from . import job_order_link
from . import project_inherit

# Order here is intentional: the models that ADD new fields to existing
# models (job_cost_sheet_extend, job_estimation_extend,
# material_requisition_extend) are imported BEFORE project_task_inherit,
# which declares One2many fields whose inverse side (`job_order_id`,
# `task_id`) is introduced by those extends. Odoo's registry setup tolerates
# any order, but this ordering reads as a clear dependency graph.
from . import project_task_type_inherit
from . import task_material_lines
from . import job_cost_sheet_extend
from . import job_estimation_extend
from . import material_requisition_extend
from . import project_task_inherit

{
    'name': 'Construction Management Advance',
    'version': '19.0.8.0.0',
    'category': 'Construction',
    'summary': 'Complete Construction ERP for Odoo — Projects, BOQ, Cost Control, Work Orders, Procurement & Real-time Dashboard',
    'author': 'Abubaker',

    'license': 'OPL-1',
    'price': 121.99,
    'currency': 'USD',

    'sequence': 1,

    'depends': [
        'base', 'mail', 'account', 'stock', 'hr', 'project',
        'purchase', 'sale_management', 'analytic', 'hr_timesheet',
    ],

    'data': [
        'security/construction_security.xml',
        'security/ir.model.access.csv',

        'data/sequences.xml',
        'data/job_type_data.xml',
        'data/timesheet_entry_type_data.xml',
        'data/gm_delegation_cron.xml',

        'views/job_cost_sheet_views.xml',
        'views/job_estimation_views.xml',
        'views/job_order_views.xml',
        'views/subcontractor_views.xml',
        'views/material_requisition_views.xml',
        'views/timesheet_entry_type_views.xml',

        'views/saudi_calendar_views.xml',
        'views/config_views.xml',
        'views/res_users_views.xml',
        'views/hr_employee_inherit_views.xml',
        'views/dashboard_action.xml',
        'views/menu_views.xml',

        'views/order_type_views.xml',

        'views/project_task_type_inherit_views.xml',
        'views/project_task_inherit_views.xml',
        'views/project_inherit_views.xml',
        'views/job_cost_sheet_extend_views.xml',
        'views/job_estimation_extend_views.xml',
        'views/construction_extend_menu_views.xml',
        'views/job_order_link_views.xml',

        'report/job_cost_report.xml',
    ],

    'assets': {
        'web.assets_backend': [
            'construction_management_advance/static/src/css/dashboard.css',
            'construction_management_advance/static/src/css/construction_extend.css',
            'construction_management_advance/static/src/xml/dashboard.xml',
            'construction_management_advance/static/src/js/dashboard.js',
        ],
    },

    'images': [
        'static/description/banner.png',
        'static/description/screenshot_dashboard.png',
        'static/description/screenshot_cost_sheet.png',
        'static/description/screenshot_estimation.png',
        'static/description/screenshot_subcontractors.png',
        'static/description/screenshot_projects.png',
    ],

    'installable': True,
    'application': True,
    'auto_install': False,
}

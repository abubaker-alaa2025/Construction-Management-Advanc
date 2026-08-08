/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, onMounted, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";

export class ConstructionDashboard extends Component {
    static template = "construction_management_advance.Dashboard";
    static props = { "*": true };

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");

        this.labels = {
            title: _t("Project Financial Control Center"),
            project: _t("Project"),
            customer: _t("Customer"),
            from: _t("From"),
            to: _t("To"),
            clear: _t("Clear"),
            allProjects: _t("All Projects"),
            allCustomers: _t("All Customers"),
            contractsValue: _t("Contracts Value"),
            projectIncome: _t("Project Income"),
            totalCost: _t("Total Cost"),
            materials: _t("Materials"),
            labour: _t("Labour"),
            overhead: _t("Overhead"),
            workers: _t("Workers"),
            jobCostSheets: _t("Job Cost Sheets"),
            jobEstimations: _t("Job Estimations"),
            jobOrders: _t("Job Orders"),
            purchaseRequisitions: _t("Purchase Requisitions"),
            total: _t("Total"),
            draft: _t("Draft"),
            confirmed: _t("Confirmed"),
            approved: _t("Approved"),
            done: _t("Completed"),
            quotation: _t("Quotation"),
            inProgress: _t("In Progress"),
            pending: _t("Pending"),
            viewAll: _t("View All"),
            loading: _t("Loading..."),
            overCostAlert: _t("sheet(s) Over Cost — Click to review"),
            atRiskAlert: _t("sheet(s) At Risk (75%–100%) — Click to review"),
        };

        this.filters = useState({
            project_id: false,
            customer_id: false,
            date_from: "",
            date_to: "",
        });

        this.state = useState({
            loaded: false,
            projects: [],
            customers: [],
            total_sheets: 0,
            draft_sheets: 0,
            confirmed_sheets: 0,
            approved_sheets: 0,
            done_sheets: 0,
            over_budget: 0,
            near_over_budget: 0,
            total_cost: 0,
            total_material: 0,
            total_labour: 0,
            total_overhead: 0,
            total_revenue: 0,
            total_contracts: 0,
            worker_count: 0,
            total_estimations: 0,
            draft_estimations: 0,
            approved_estimations: 0,
            quotation_created: 0,
            total_orders: 0,
            inprogress_orders: 0,
            done_orders: 0,
            total_requisitions: 0,
            pending_requisitions: 0,
            approved_requisitions: 0,
        });

        onMounted(async () => {
            await this.loadOptions();
            await this.loadData();
        });
    }

    async loadOptions() {
        const [projects, customers] = await Promise.all([
            this.orm.searchRead("project.project", [], ["id", "name"], { limit: 200 }),
            this.orm.searchRead("res.partner",
                [["customer_rank", ">", 0]], ["id", "name"], { limit: 200 }),
        ]);
        this.state.projects = projects;
        this.state.customers = customers;
    }

    _sheetDomain() {
        const d = [];
        if (this.filters.project_id)   d.push(["project_id", "=", this.filters.project_id]);
        if (this.filters.customer_id)  d.push(["customer_id", "=", this.filters.customer_id]);
        if (this.filters.date_from)    d.push(["date_start", ">=", this.filters.date_from]);
        if (this.filters.date_to)      d.push(["date_start", "<=", this.filters.date_to]);
        return d;
    }

    _estimationDomain() {
        const d = [];
        if (this.filters.project_id)   d.push(["project_id", "=", this.filters.project_id]);
        if (this.filters.customer_id)  d.push(["customer_id", "=", this.filters.customer_id]);
        if (this.filters.date_from)    d.push(["date", ">=", this.filters.date_from]);
        if (this.filters.date_to)      d.push(["date", "<=", this.filters.date_to]);
        return d;
    }

    _orderDomain() {
        const d = [["stage_id.is_job_order_stage", "=", true]];
        if (this.filters.project_id)  d.push(["project_id", "=", this.filters.project_id]);
        if (this.filters.customer_id) d.push(["project_id.partner_id", "=", this.filters.customer_id]);
        if (this.filters.date_from)   d.push(["create_date", ">=", this.filters.date_from]);
        if (this.filters.date_to)     d.push(["create_date", "<=", this.filters.date_to]);
        return d;
    }

    _requisitionDomain() {
        const d = [];
        if (this.filters.project_id) d.push(["project_id", "=", this.filters.project_id]);
        if (this.filters.date_from)  d.push(["requisition_date", ">=", this.filters.date_from]);
        if (this.filters.date_to)    d.push(["requisition_date", "<=", this.filters.date_to]);
        return d;
    }

    _timesheetDomain() {
        const d = [];
        if (this.filters.project_id) d.push(["project_id", "=", this.filters.project_id]);
        if (this.filters.date_from)  d.push(["date", ">=", this.filters.date_from]);
        if (this.filters.date_to)    d.push(["date", "<=", this.filters.date_to]);
        if (this.filters.customer_id) {
            d.push(["project_id.partner_id", "=", this.filters.customer_id]);
        }
        return d;
    }

    async loadData() {
        this.state.loaded = false;
        await new Promise(r => setTimeout(r, 0));

        const [sheets, estimations, orders, requisitions, timesheets] = await Promise.all([
            this.orm.searchRead("job.cost.sheet", this._sheetDomain(), [
                "state", "total_cost", "total_material_cost", "total_labour_cost",
                "total_overhead_cost", "cost_status", "total_invoiced_amount",
                "contracts_value",
            ]),
            this.orm.searchRead("job.estimation", this._estimationDomain(), ["state"]),
            this.orm.searchRead("project.task", this._orderDomain(), ["state", "stage_id"]),
            this.orm.searchRead("material.requisition", this._requisitionDomain(), ["state"]),
            this.orm.searchRead("account.analytic.line", this._timesheetDomain(), ["employee_id"]),
        ]);

        this.state.total_sheets     = sheets.length;
        this.state.draft_sheets     = sheets.filter(s => s.state === "draft").length;
        this.state.confirmed_sheets = sheets.filter(s => s.state === "confirmed").length;
        this.state.approved_sheets  = sheets.filter(s =>
            ["pm_approved", "fm_approved", "approved"].includes(s.state)).length;
        this.state.done_sheets      = sheets.filter(s => s.state === "done").length;
        this.state.over_budget      = sheets.filter(s => s.cost_status === "over_cost").length;
        this.state.near_over_budget = sheets.filter(s => s.cost_status === "near_over_cost").length;

        const approvedSheets = sheets.filter(s =>
            ["approved", "done"].includes(s.state));
        this.state.total_cost       = approvedSheets.reduce((a, s) => a + (s.total_cost || 0), 0);
        this.state.total_material   = approvedSheets.reduce((a, s) => a + (s.total_material_cost || 0), 0);
        this.state.total_labour     = approvedSheets.reduce((a, s) => a + (s.total_labour_cost || 0), 0);
        this.state.total_overhead   = approvedSheets.reduce((a, s) => a + (s.total_overhead_cost || 0), 0);
        this.state.total_revenue    = approvedSheets.reduce((a, s) => a + (s.total_invoiced_amount || 0), 0);
        this.state.total_contracts  = sheets.reduce(
            (a, s) => a + (s.contracts_value || 0), 0);

        const uniqueEmployees = new Set(
            timesheets.map(t => t.employee_id && t.employee_id[0]).filter(Boolean)
        );
        this.state.worker_count = uniqueEmployees.size;

        this.state.total_estimations    = estimations.length;
        this.state.draft_estimations    = estimations.filter(e => e.state === "draft").length;
        this.state.approved_estimations = estimations.filter(e =>
            ["pm_approved", "fm_approved", "approved"].includes(e.state)).length;
        this.state.quotation_created    = estimations.filter(e => e.state === "quotation_created").length;

        const activeOrders = orders.filter(o => o.state !== "1_canceled");
        this.state.total_orders      = activeOrders.length;
        this.state.done_orders       = activeOrders.filter(o => o.state === "1_done").length;
        this.state.inprogress_orders = activeOrders.length - this.state.done_orders;

        this.state.total_requisitions    = requisitions.length;
        this.state.pending_requisitions  = requisitions.filter(r =>
            ["draft", "gm_approval", "dept_approval", "ir_approval"].includes(r.state)).length;
        this.state.approved_requisitions = requisitions.filter(r => r.state === "approved").length;

        this.state.loaded = true;
    }

    setProject(ev) {
        this.filters.project_id = ev.target.value ? parseInt(ev.target.value) : false;
        this.loadData();
    }
    setCustomer(ev) {
        this.filters.customer_id = ev.target.value ? parseInt(ev.target.value, 10) : false;
        this.loadData();
    }
    setDateFrom(ev) {
        this.filters.date_from = ev.target.value;
        this.loadData();
    }
    setDateTo(ev) {
        this.filters.date_to = ev.target.value;
        this.loadData();
    }
    clearFilters() {
        this.filters.project_id   = false;
        this.filters.customer_id  = false;
        this.filters.date_from    = "";
        this.filters.date_to      = "";
        this.loadData();
    }

    fmt(val) {
        if (!val) return "0";
        if (val >= 1000000) return (val / 1000000).toFixed(2) + "M";
        if (val >= 1000)    return (val / 1000).toFixed(2) + "K";
        return val.toFixed(2);
    }

    _openAction(name, model, domain) {
        this.actionService.doAction({
            type: "ir.actions.act_window", name,
            res_model: model, view_mode: "list,form",
            views: [[false, "list"], [false, "form"]],
            domain,
        });
    }

    openCostSheets(state) {
        let extra = [];
        if (state === "approved") {
            extra = [["state", "in", ["pm_approved", "fm_approved", "approved"]]];
        } else if (state) {
            extra = [["state", "=", state]];
        }
        this._openAction("Job Cost Sheets", "job.cost.sheet",
            [...this._sheetDomain(), ...extra]);
    }
    openOverBudget() {
        this._openAction("Over Cost Sheets", "job.cost.sheet",
            [...this._sheetDomain(), ["cost_status", "=", "over_cost"]]);
    }
    openNearOverBudget() {
        this._openAction("At Risk Sheets", "job.cost.sheet",
            [...this._sheetDomain(), ["cost_status", "=", "near_over_cost"]]);
    }
    openContracts() {
        this._openAction("Job Cost Sheets", "job.cost.sheet",
            this._sheetDomain());
    }
    openEstimations(state) {
        let extra = [];
        if (state === "approved") {
            extra = [["state", "in", ["pm_approved", "fm_approved", "approved"]]];
        } else if (state) {
            extra = [["state", "=", state]];
        }
        this._openAction("Job Estimations", "job.estimation",
            [...this._estimationDomain(), ...extra]);
    }
    openOrders(state) {
        let extra = [];
        if (state === "1_done") {
            extra = [["state", "=", "1_done"]];
        } else if (state === "in_progress") {
            extra = [["state", "not in", ["1_done", "1_canceled"]]];
        }
        this._openAction("Job Orders", "project.task",
            [...this._orderDomain(), ...extra]);
    }
    openRequisitions(state) {
        const extra = state ? [["state", "=", state]] : [];
        this._openAction("Purchase Requisitions", "material.requisition",
            [...this._requisitionDomain(), ...extra]);
    }
    openWorkers() {
        this._openAction("Timesheets", "account.analytic.line",
            this._timesheetDomain());
    }
}

registry.category("actions").add("construction_dashboard", ConstructionDashboard);

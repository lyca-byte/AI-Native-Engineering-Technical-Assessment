
/**
 * OpsFlow AI - Request Detail Page
 *
 * Loads request information, approval history, execution details,
 * and audit events. Approval and execution rules remain enforced
 * by the backend.
 */

(function () {
    "use strict";

    const utils = () => window.OpsFlowRequestUtils;

    const elements = {
        subtitle: document.getElementById("requestSubtitle"),
        status: document.getElementById("requestStatus"),
        requestId: document.getElementById("requestId"),
        employee: document.getElementById("requestEmployee"),
        category: document.getElementById("requestCategory"),
        createdAt: document.getElementById("requestCreatedAt"),
        updatedAt: document.getElementById("requestUpdatedAt"),
        approvers: document.getElementById("requestApprovers"),
        description: document.getElementById("requestDescription"),
        extractedData: document.getElementById("extractedData"),
        validation: document.getElementById("validationResults"),

        approvalHistory: document.getElementById("approvalHistory"),
        approvalFormSection: document.getElementById("approvalFormSection"),
        approvalForm: document.getElementById("approvalForm"),
        approverEmployeeId: document.getElementById("approverEmployeeId"),
        approvalDecision: document.getElementById("approvalDecision"),
        approvalComments: document.getElementById("approvalComments"),
        submitApprovalButton: document.getElementById("submitApprovalButton"),

        executionDetails: document.getElementById("executionDetails"),
        executionActions: document.getElementById("executionActions"),
        executeButton: document.getElementById("executeRequestButton"),

        auditHistory: document.getElementById("auditHistory"),
        currentYear: document.getElementById("currentYear"),
    };

    const state = {
        requestId: null,
        request: null,
        employees: [],
        approvals: [],
        execution: null,
        isSubmittingApproval: false,
        isExecuting: false,
    };

    function escapeHTML(value) {
        return utils().escapeHTML(value);
    }

    function formatDate(value) {
        return utils().formatDate(value);
    }

    function showError(message) {
        utils().notify(message, "error");
    }

    function showSuccess(message) {
        utils().notify(message, "success");
    }

    function formatValue(value) {
        if (value === null || value === undefined || value === "") {
            return "-";
        }

        if (typeof value === "object") {
            return JSON.stringify(value, null, 2);
        }

        return String(value);
    }

    function renderObject(data) {
        if (!data || typeof data !== "object") {
            return '<p class="empty-message">No information available.</p>';
        }

        const entries = Object.entries(data);

        if (entries.length === 0) {
            return '<p class="empty-message">No information available.</p>';
        }

        return `
            <div class="structured-data">
                ${entries.map(([key, value]) => `
                    <div class="structured-data-item">
                        <span>${escapeHTML(key.replace(/_/g, " "))}</span>
                        <strong>${escapeHTML(formatValue(value))}</strong>
                    </div>
                `).join("")}
            </div>
        `;
    }

    function renderRequest(request) {
        state.request = request;

        const status = request.status || "Unknown";
        const requiredApprovers = request.required_approvers || [];

        elements.subtitle.textContent =
            `Request ${request.request_id || state.requestId}`;

        elements.status.textContent = status;
        elements.status.className =
            `status-badge ${utils().getStatusClass(status)}`;

        elements.requestId.textContent = request.request_id || "-";
        elements.employee.textContent =
            `${request.employee_name || "-"} (${request.employee_id || "-"})`;

        elements.category.textContent =
            utils().formatCategory(request.category);

        elements.createdAt.textContent = formatDate(request.created_at);
        elements.updatedAt.textContent = formatDate(request.updated_at);

        elements.approvers.textContent = Array.isArray(requiredApprovers)
            ? requiredApprovers.join(", ") || "No approval required"
            : formatValue(requiredApprovers);

        elements.description.textContent = request.description || "-";

        elements.extractedData.innerHTML =
            renderObject(request.extracted_data);

        elements.validation.innerHTML =
            renderObject(request.validation);

        // Approval form is displayed only while approval is pending.
        elements.approvalFormSection.hidden =
            status !== "Pending Approval";

        // Execution can be initiated only for approved requests.
        elements.executionActions.hidden =
            status !== "Approved";
    }

    async function loadEmployees() {
        try {
            const response = await window.OpsFlowAPI.getEmployees();

            state.employees = response.items || [];

            elements.approverEmployeeId.innerHTML =
                '<option value="">Select an approver</option>';

            state.employees.forEach((employee) => {
                const option = document.createElement("option");

                option.value = employee.employee_id;
                option.textContent =
                    `${employee.full_name} (${employee.employee_id}) - ${employee.role}`;

                elements.approverEmployeeId.appendChild(option);
            });
        } catch (error) {
            elements.approverEmployeeId.innerHTML =
                '<option value="">Unable to load employees</option>';

            showError(error.message || "Failed to load employees.");
        }
    }

    function renderApprovalHistory(items) {
        state.approvals = items || [];

        if (state.approvals.length === 0) {
            elements.approvalHistory.innerHTML =
                '<p class="empty-message">No approval decisions recorded yet.</p>';
            return;
        }

        elements.approvalHistory.innerHTML = state.approvals.map((approval) => {
            const decision = approval.decision || "Unknown";
            const decisionClass =
                decision.toLowerCase() === "approved" ? "success" : "danger";

            return `
                <article class="timeline-item">
                    <div class="timeline-marker ${decisionClass}"></div>
                    <div class="timeline-content">
                        <div class="timeline-item-heading">
                            <strong>${escapeHTML(approval.approver_name || approval.approver_employee_id || "Approver")}</strong>
                            <span class="status-badge ${utils().getStatusClass(decision)}">
                                ${escapeHTML(decision)}
                            </span>
                        </div>
                        <p>${escapeHTML(approval.approver_role || "Approver")}</p>
                        <p>${escapeHTML(approval.comments || "No comments provided.")}</p>
                        <small>${escapeHTML(formatDate(approval.created_at))}</small>
                    </div>
                </article>
            `;
        }).join("");
    }

    async function loadApprovalHistory() {
        try {
            const response =
                await window.OpsFlowAPI.getApprovalHistory(state.requestId);

            renderApprovalHistory(response.items || []);
        } catch (error) {
            elements.approvalHistory.innerHTML =
                '<p class="empty-message">Unable to load approval history.</p>';

            showError(error.message || "Failed to load approval history.");
        }
    }

    function renderExecution(execution) {
        state.execution = execution;

        if (!execution) {
            elements.executionDetails.innerHTML =
                '<p class="empty-message">No execution record exists yet.</p>';
            return;
        }

        elements.executionDetails.innerHTML = `
            <div class="structured-data">
                <div class="structured-data-item">
                    <span>Execution ID</span>
                    <strong>${escapeHTML(execution.execution_id || "-")}</strong>
                </div>
                <div class="structured-data-item">
                    <span>Action Type</span>
                    <strong>${escapeHTML(execution.action_type || "-")}</strong>
                </div>
                <div class="structured-data-item">
                    <span>Execution Status</span>
                    <strong>${escapeHTML(execution.status || "-")}</strong>
                </div>
                <div class="structured-data-item">
                    <span>Attempt Count</span>
                    <strong>${escapeHTML(execution.attempt_count ?? "-")}</strong>
                </div>
                <div class="structured-data-item">
                    <span>Created At</span>
                    <strong>${escapeHTML(formatDate(execution.created_at))}</strong>
                </div>
                <div class="structured-data-item">
                    <span>Last Updated</span>
                    <strong>${escapeHTML(formatDate(execution.updated_at))}</strong>
                </div>
            </div>
            <div class="execution-response">
                <h4>Integration Response</h4>
                <pre>${escapeHTML(formatValue(execution.tool_response))}</pre>
            </div>
        `;
    }

    async function loadExecution() {
        try {
            const response =
                await window.OpsFlowAPI.getExecutionDetails(state.requestId);

            renderExecution(response);
        } catch (error) {
            // A request without an execution record may return 404.
            if (error.status === 404) {
                renderExecution(null);
                return;
            }

            elements.executionDetails.innerHTML =
                '<p class="empty-message">Unable to load execution information.</p>';

            showError(error.message || "Failed to load execution details.");
        }
    }

    function renderAuditHistory(items) {
        if (!items || items.length === 0) {
            elements.auditHistory.innerHTML =
                '<p class="empty-message">No audit events available.</p>';
            return;
        }

        elements.auditHistory.innerHTML = items.map((event) => `
            <article class="timeline-item">
                <div class="timeline-marker"></div>
                <div class="timeline-content">
                    <strong>${escapeHTML(
                        String(event.action || "Workflow event").replace(/_/g, " ")
                    )}</strong>
                    <p>${escapeHTML(event.actor_employee_id || "System")}</p>
                    <p>${escapeHTML(formatValue(event.details))}</p>
                    <small>${escapeHTML(formatDate(event.created_at))}</small>
                </div>
            </article>
        `).join("");
    }

    async function loadAuditHistory() {
        try {
            const response =
                await window.OpsFlowAPI.getAuditHistory(state.requestId);

            renderAuditHistory(response.items || []);
        } catch (error) {
            elements.auditHistory.innerHTML =
                '<p class="empty-message">Unable to load audit history.</p>';

            showError(error.message || "Failed to load audit history.");
        }
    }

    async function handleApprovalSubmit(event) {
        event.preventDefault();

        if (state.isSubmittingApproval) {
            return;
        }

        const approverEmployeeId = elements.approverEmployeeId.value;
        const decision = elements.approvalDecision.value;
        const comments = elements.approvalComments.value.trim();

        if (!approverEmployeeId) {
            showError("Please select an approver.");
            return;
        }

        state.isSubmittingApproval = true;
        elements.submitApprovalButton.disabled = true;
        elements.submitApprovalButton.textContent = "Submitting...";

        try {
            await window.OpsFlowAPI.submitApproval(state.requestId, {
                approver_employee_id: approverEmployeeId,
                decision,
                comments: comments || null,
            });

            showSuccess("Approval decision submitted.");

            await loadRequestData();
        } catch (error) {
            showError(error.message || "Failed to submit approval.");
        } finally {
            state.isSubmittingApproval = false;
            elements.submitApprovalButton.disabled = false;
            elements.submitApprovalButton.textContent = "Submit Decision";
        }
    }

    async function handleExecute() {
        if (state.isExecuting) {
            return;
        }

        const confirmed = window.confirm(
            "Are you sure you want to execute this approved request?"
        );

        if (!confirmed) {
            return;
        }

        state.isExecuting = true;
        elements.executeButton.disabled = true;
        elements.executeButton.textContent = "Executing...";

        try {
            await window.OpsFlowAPI.executeRequest(state.requestId);

            showSuccess("Execution request processed.");

            await loadRequestData();
        } catch (error) {
            showError(error.message || "Execution could not be completed.");

            await loadRequestData();
        } finally {
            state.isExecuting = false;
            elements.executeButton.disabled = false;
            elements.executeButton.textContent = "Execute Approved Request";
        }
    }

    async function loadRequestData() {
        try {
            const request =
                await window.OpsFlowAPI.getRequestDetails(state.requestId);

            renderRequest(request);

            await Promise.all([
                loadApprovalHistory(),
                loadExecution(),
                loadAuditHistory(),
            ]);
        } catch (error) {
            elements.subtitle.textContent = "Unable to load request details.";

            showError(error.message || "Failed to load request details.");
        }
    }

    function initialize() {
        if (!elements.requestId) {
            return;
        }

        if (elements.currentYear) {
            elements.currentYear.textContent = new Date().getFullYear();
        }

        state.requestId = utils().getQueryParameter("id");

        if (!state.requestId) {
            elements.subtitle.textContent =
                "No request ID was provided in the page URL.";

            showError("Request ID is missing.");
            return;
        }

        elements.approvalForm.addEventListener(
            "submit",
            handleApprovalSubmit
        );

        elements.executeButton.addEventListener(
            "click",
            handleExecute
        );

        loadEmployees();
        loadRequestData();
    }

    document.addEventListener("DOMContentLoaded", initialize);
})();

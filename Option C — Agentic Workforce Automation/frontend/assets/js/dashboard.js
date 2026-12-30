
/**
 * OpsFlow AI - Dashboard
 *
 * Loads dashboard data from the backend and renders
 * request statistics, category summaries, and recent requests.
 */

(function () {
    "use strict";

    const PAGE_SIZE = 10;

    const elements = {
        totalRequests: document.getElementById("totalRequests"),
        pendingRequests: document.getElementById("pendingRequests"),
        completedRequests: document.getElementById("completedRequests"),
        failedRequests: document.getElementById("failedRequests"),
        processingRequests: document.getElementById("processingRequests"),
        clarificationRequests: document.getElementById("clarificationRequests"),
        executingRequests: document.getElementById("executingRequests"),
        reconciliationRequests: document.getElementById("reconciliationRequests"),
        categorySummary: document.getElementById("categorySummary"),
        requestTable: document.getElementById("recentRequestsTableBody"),
        requestCount: document.getElementById("requestCount"),
        requestPagination: document.getElementById("requestPagination"),
        statusFilter: document.getElementById("statusFilter"),
        requestSearch: document.getElementById("requestSearch"),
        systemIndicator: document.querySelector(".sidebar-footer-indicator"),
        systemStatus: document.querySelector(".footer-status-detail"),
    };

    const state = {
        requests: [],
        total: 0,
        limit: PAGE_SIZE,
        offset: 0,
        status: "",
        search: "",
    };

    const STATUS_GROUPS = {
        pending: ["Pending Approval"],
        completed: ["Completed"],
        failed: ["Failed", "Rejected"],
        processing: ["Submitted", "Processing"],
        clarification: ["Needs Clarification"],
        executing: ["Executing"],
        reconciliation: ["Reconciliation Required"],
    };

    const CATEGORY_LABELS = {
        invoice_payment: "Invoice Payment",
        system_access: "System Access",
        leave_request: "Leave Request",
        equipment_request: "Equipment Request",
    };

    /**
     * Safely escape text before inserting it into HTML.
     *
     * @param {*} value - Input value.
     * @returns {string} Escaped text.
     */
    function escapeHTML(value) {
        return String(value ?? "").replace(/[&<>"']/g, (character) => {
            const entities = {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#039;",
            };

            return entities[character];
        });
    }

    /**
     * Format category labels.
     *
     * @param {string|null} category - Category identifier.
     * @returns {string} Readable category.
     */
    function formatCategory(category) {
        return CATEGORY_LABELS[category] || "Unclassified";
    }

    /**
     * Convert status to a CSS class.
     *
     * @param {string} status - Request status.
     * @returns {string} CSS class name.
     */
    function getStatusClass(status) {
        return `status-${String(status || "")
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, "-")
            .replace(/^-|-$/g, "")}`;
    }

    /**
     * Format date and time.
     *
     * @param {string|null} value - ISO timestamp.
     * @returns {string} Formatted date.
     */
    function formatDate(value) {
        if (!value) {
            return "-";
        }

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return "-";
        }

        return new Intl.DateTimeFormat("id-ID", {
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }).format(date);
    }

    /**
     * Display a message inside the request table.
     *
     * @param {string} message - Message to display.
     */
    function showTableMessage(message) {
        elements.requestTable.innerHTML = `
            <tr>
                <td colspan="6" class="table-message">
                    ${escapeHTML(message)}
                </td>
            </tr>
        `;
    }

    /**
     * Update dashboard statistics using the complete
     * request count and status-filtered counts.
     */
    async function loadStatistics() {
        const statuses = [
            ...new Set(Object.values(STATUS_GROUPS).flat()),
        ];

        const results = await Promise.all(
            statuses.map(async (status) => {
                const response = await OpsFlowAPI.getRequests({
                    status,
                    limit: 1,
                    offset: 0,
                });

                return [status, response.total];
            })
        );

        const counts = Object.fromEntries(results);

        const totalResponse = await OpsFlowAPI.getRequests({
            limit: 1,
            offset: 0,
        });

        const countGroup = (group) =>
            group.reduce((total, status) => total + (counts[status] || 0), 0);

        elements.totalRequests.textContent = totalResponse.total;
        elements.pendingRequests.textContent = countGroup(STATUS_GROUPS.pending);
        elements.completedRequests.textContent = countGroup(STATUS_GROUPS.completed);
        elements.failedRequests.textContent = countGroup(STATUS_GROUPS.failed);
        elements.processingRequests.textContent = countGroup(STATUS_GROUPS.processing);
        elements.clarificationRequests.textContent = countGroup(STATUS_GROUPS.clarification);
        elements.executingRequests.textContent = countGroup(STATUS_GROUPS.executing);
        elements.reconciliationRequests.textContent = countGroup(STATUS_GROUPS.reconciliation);
    }

    /**
     * Load all request categories and render their distribution.
     */
    async function loadCategories() {
        const response = await OpsFlowAPI.getRequests({
            limit: 100,
            offset: 0,
        });

        const categoryCounts = {
            invoice_payment: 0,
            system_access: 0,
            leave_request: 0,
            equipment_request: 0,
        };

        response.items.forEach((request) => {
            if (Object.prototype.hasOwnProperty.call(
                categoryCounts,
                request.category
            )) {
                categoryCounts[request.category] += 1;
            }
        });

        const total = Object.values(categoryCounts).reduce(
            (sum, count) => sum + count,
            0
        );

        elements.categorySummary.innerHTML = Object.entries(categoryCounts)
            .map(([category, count]) => {
                const percentage = total > 0
                    ? (count / total) * 100
                    : 0;

                return `
                    <div class="category-item">
                        <div class="category-item-top">
                            <span class="category-name">
                                ${escapeHTML(formatCategory(category))}
                            </span>
                            <span class="category-count">${count}</span>
                        </div>
                        <div class="category-progress">
                            <div
                                class="category-progress-fill"
                                style="width: ${percentage}%"
                            ></div>
                        </div>
                    </div>
                `;
            })
            .join("");
    }

    /**
     * Render request rows.
     *
     * @param {Array} requests - Request records.
     */
    function renderRequests(requests) {
        if (!requests.length) {
            showTableMessage("No requests found.");
            return;
        }

        elements.requestTable.innerHTML = requests.map((request) => `
            <tr>
                <td>
                    <span class="request-id">
                        ${escapeHTML(request.request_id)}
                    </span>
                </td>
                <td>
                    <span class="employee-name">
                        ${escapeHTML(request.employee_name || request.employee_id)}
                    </span>
                </td>
                <td>
                    <span class="category-badge">
                        ${escapeHTML(formatCategory(request.category))}
                    </span>
                </td>
                <td>${escapeHTML(formatDate(request.created_at))}</td>
                <td>
                    <span class="status-badge ${getStatusClass(request.status)}">
                        ${escapeHTML(request.status)}
                    </span>
                </td>
                <td>
                    <a
                        class="table-action"
                        href="./pages/request-detail.html?id=${encodeURIComponent(request.request_id)}"
                    >
                        View details
                    </a>
                </td>
            </tr>
        `).join("");
    }

    /**
     * Render pagination controls.
     */
    function renderPagination() {
        const totalPages = Math.ceil(state.total / state.limit);
        const currentPage = Math.floor(state.offset / state.limit) + 1;

        elements.requestPagination.innerHTML = "";

        if (totalPages <= 1) {
            return;
        }

        const previousButton = document.createElement("button");
        previousButton.type = "button";
        previousButton.textContent = "Prev";
        previousButton.disabled = currentPage === 1;
        previousButton.addEventListener("click", () => {
            state.offset = Math.max(0, state.offset - state.limit);
            loadRequests();
        });

        elements.requestPagination.appendChild(previousButton);

        const pageButton = document.createElement("button");
        pageButton.type = "button";
        pageButton.className = "active";
        pageButton.textContent = `${currentPage} / ${totalPages}`;
        pageButton.disabled = true;

        elements.requestPagination.appendChild(pageButton);

        const nextButton = document.createElement("button");
        nextButton.type = "button";
        nextButton.textContent = "Next";
        nextButton.disabled = currentPage >= totalPages;
        nextButton.addEventListener("click", () => {
            state.offset += state.limit;
            loadRequests();
        });

        elements.requestPagination.appendChild(nextButton);
    }

    /**
     * Load requests using current filter and pagination state.
     */
    async function loadRequests() {
        showTableMessage("Loading requests...");

        try {
            const response = await OpsFlowAPI.getRequests({
                status: state.status || undefined,
                limit: state.limit,
                offset: state.offset,
            });

            state.requests = response.items;
            state.total = response.total;

            const searchTerm = state.search.trim().toLowerCase();

            const filteredRequests = searchTerm
                ? state.requests.filter((request) => {
                    const requestId = String(request.request_id || "").toLowerCase();
                    const employeeName = String(request.employee_name || "").toLowerCase();
                    const employeeId = String(request.employee_id || "").toLowerCase();

                    return (
                        requestId.includes(searchTerm) ||
                        employeeName.includes(searchTerm) ||
                        employeeId.includes(searchTerm)
                    );
                })
                : state.requests;

            renderRequests(filteredRequests);

            const start = state.total === 0 ? 0 : state.offset + 1;
            const end = Math.min(state.offset + state.requests.length, state.total);

            elements.requestCount.textContent =
                `Showing ${start}-${end} of ${state.total} requests`;

            renderPagination();
        } catch (error) {
            showTableMessage(error.message);
            elements.requestCount.textContent = "Unable to load requests.";
            elements.requestPagination.innerHTML = "";
        }
    }

    /**
     * Load all dashboard sections.
     */
    async function loadDashboard() {
        try {
            await Promise.all([
                loadStatistics(),
                loadCategories(),
                loadRequests(),
            ]);
        } catch (error) {
            console.error("Dashboard loading failed:", error);

            showTableMessage("Unable to load dashboard data.");
            elements.categorySummary.innerHTML =
                '<div class="loading-state">Unable to load categories.</div>';

            if (typeof window.showNotification === "function") {
                window.showNotification(error.message, "error");
            }
        }
    }

    /**
     * Connect dashboard filter controls.
     */
    function initializeFilters() {
        elements.statusFilter.addEventListener("change", () => {
            state.status = elements.statusFilter.value;
            state.offset = 0;
            loadRequests();
        });

        elements.requestSearch.addEventListener("input", () => {
            state.search = elements.requestSearch.value;
            renderRequests(
                state.requests.filter((request) => {
                    const term = state.search.trim().toLowerCase();

                    return (
                        String(request.request_id || "").toLowerCase().includes(term) ||
                        String(request.employee_name || "").toLowerCase().includes(term) ||
                        String(request.employee_id || "").toLowerCase().includes(term)
                    );
                })
            );
        });
    }

    /**
     * Check backend connectivity and update sidebar indicator.
     */
    async function updateSystemStatus() {
        try {
            await OpsFlowAPI.checkHealth();

            elements.systemIndicator.classList.remove("offline");
            elements.systemIndicator.classList.add("online");
            elements.systemStatus.textContent = "Backend connected";
        } catch (error) {
            elements.systemIndicator.classList.remove("online");
            elements.systemIndicator.classList.add("offline");
            elements.systemStatus.textContent = "Backend unavailable";
        }
    }

    /**
     * Initialize the dashboard.
     */
    async function initializeDashboard() {
        initializeFilters();

        document.getElementById("currentYear").textContent =
            new Date().getFullYear();

        await updateSystemStatus();
        await loadDashboard();
    }

    window.OpsFlowDashboard = {
        initialize: initializeDashboard,
        refresh: loadDashboard,
    };

    document.addEventListener("DOMContentLoaded", initializeDashboard);
})();

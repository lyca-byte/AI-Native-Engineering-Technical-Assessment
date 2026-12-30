
/**
 * OpsFlow AI - API Client
 *
 * Centralized communication layer between the frontend
 * and the FastAPI backend.
 */

(function () {
    "use strict";

    const API_BASE_URL = "http://127.0.0.1:8000";
    const API_PREFIX = "/api/v1";

    /**
     * Build a complete API URL.
     *
     * @param {string} path - API endpoint path.
     * @returns {string} Complete URL.
     */
    function buildUrl(path) {
        return `${API_BASE_URL}${API_PREFIX}${path}`;
    }

    /**
     * Convert an HTTP response into JSON.
     *
     * Handles empty responses and API errors.
     *
     * @param {Response} response - Fetch response.
     * @returns {Promise<Object|null>} Parsed response data.
     * @throws {Error} When the HTTP response is unsuccessful.
     */
    async function handleResponse(response) {
        const contentType = response.headers.get("content-type") || "";

        let data = null;

        if (contentType.includes("application/json")) {
            data = await response.json();
        } else {
            const text = await response.text();

            if (text) {
                data = { detail: text };
            }
        }

        if (!response.ok) {
            let message = `Request failed with status ${response.status}.`;

            if (data && typeof data.detail === "string") {
                message = data.detail;
            } else if (data && Array.isArray(data.detail)) {
                message = data.detail
                    .map((item) => {
                        const location = Array.isArray(item.loc)
                            ? item.loc.join(".")
                            : "field";

                        return `${location}: ${item.msg || "Invalid value"}`;
                    })
                    .join("; ");
            } else if (data && typeof data.message === "string") {
                message = data.message;
            }

            const error = new Error(message);
            error.status = response.status;
            error.data = data;

            throw error;
        }

        return data;
    }

    /**
     * Send an HTTP request to the backend.
     *
     * @param {string} path - API endpoint path.
     * @param {Object} options - Fetch configuration.
     * @returns {Promise<Object|null>} API response data.
     */
    async function request(path, options = {}) {
        const url = buildUrl(path);

        const config = {
            method: options.method || "GET",
            headers: {
                Accept: "application/json",
                ...(options.headers || {}),
            },
        };

        if (options.body !== undefined) {
            config.headers["Content-Type"] = "application/json";
            config.body = JSON.stringify(options.body);
        }

        let response;

        try {
            response = await fetch(url, config);
        } catch (error) {
            const connectionError = new Error(
                "Unable to connect to the backend. Make sure the FastAPI server is running."
            );

            connectionError.cause = error;

            throw connectionError;
        }

        return handleResponse(response);
    }

    /**
     * Check backend health.
     *
     * @returns {Promise<Object>} Health response.
     */
    async function checkHealth() {
        let response;

        try {
            response = await fetch(`${API_BASE_URL}/health`, {
                method: "GET",
                headers: {
                    Accept: "application/json",
                },
            });
        } catch (error) {
            throw new Error(
                "Backend is unreachable. Check whether the API server is running."
            );
        }

        return handleResponse(response);
    }

    /**
     * Get active employees.
     *
     * @returns {Promise<Object>} Employee directory response.
     */
    async function getEmployees() {
        return request("/employees");
    }

    /**
     * Get requests with optional filters and pagination.
     *
     * @param {Object} params - Query parameters.
     * @param {string} [params.status] - Request status filter.
     * @param {string} [params.employee_id] - Employee ID filter.
     * @param {number} [params.limit=20] - Maximum records per page.
     * @param {number} [params.offset=0] - Pagination offset.
     * @returns {Promise<Object>} Request list response.
     */
    async function getRequests(params = {}) {
        const query = new URLSearchParams();

        if (params.status) {
            query.set("status", params.status);
        }

        if (params.employee_id) {
            query.set("employee_id", params.employee_id);
        }

        query.set("limit", String(params.limit ?? 20));
        query.set("offset", String(params.offset ?? 0));

        return request(`/requests?${query.toString()}`);
    }

    /**
     * Get request details.
     *
     * @param {string} requestId - Request ID.
     * @returns {Promise<Object>} Request details.
     */
    async function getRequestDetails(requestId) {
        return request(`/requests/${encodeURIComponent(requestId)}`);
    }

    /**
     * Submit a new operational request.
     *
     * @param {Object} payload - Request submission data.
     * @param {string} payload.employee_id - Employee ID.
     * @param {string} payload.description - Request description.
     * @param {string} [payload.submission_key] - Idempotency key.
     * @returns {Promise<Object>} Submission response.
     */
    async function submitRequest(payload) {
        return request("/requests", {
            method: "POST",
            body: payload,
        });
    }

    /**
     * Get approval history for a request.
     *
     * @param {string} requestId - Request ID.
     * @returns {Promise<Object>} Approval history response.
     */
    async function getApprovalHistory(requestId) {
        return request(
            `/requests/${encodeURIComponent(requestId)}/approvals`
        );
    }

    /**
     * Submit an approval or rejection decision.
     *
     * @param {string} requestId - Request ID.
     * @param {Object} payload - Approval submission data.
     * @param {string} payload.approver_employee_id - Approver employee ID.
     * @param {"approved"|"rejected"} payload.decision - Approval decision.
     * @param {string} [payload.comments] - Optional comments.
     * @returns {Promise<Object>} Approval response.
     */
    async function submitApproval(requestId, payload) {
        return request(`/requests/${encodeURIComponent(requestId)}/approvals`, {
            method: "POST",
            body: payload,
        });
    }

    /**
     * Get execution details for a request.
     *
     * @param {string} requestId - Request ID.
     * @returns {Promise<Object>} Execution details.
     */
    async function getExecutionDetails(requestId) {
        return request(
            `/requests/${encodeURIComponent(requestId)}/execution`
        );
    }

    /**
     * Execute an approved request.
     *
     * @param {string} requestId - Request ID.
     * @returns {Promise<Object>} Execution response.
     */
    async function executeRequest(requestId) {
        return request(
            `/requests/${encodeURIComponent(requestId)}/execute`,
            {
                method: "POST",
            }
        );
    }

    /**
     * Get audit history for a request.
     *
     * @param {string} requestId - Request ID.
     * @param {Object} params - Pagination parameters.
     * @param {number} [params.limit=50] - Maximum records.
     * @param {number} [params.offset=0] - Pagination offset.
     * @returns {Promise<Object>} Audit history response.
     */
    async function getAuditHistory(requestId, params = {}) {
        const query = new URLSearchParams();

        query.set("limit", String(params.limit ?? 50));
        query.set("offset", String(params.offset ?? 0));

        return request(
            `/requests/${encodeURIComponent(requestId)}/audit?${query.toString()}`
        );
    }

    /**
     * Expose API functions to other frontend scripts.
     */
    window.OpsFlowAPI = {
        API_BASE_URL,
        checkHealth,
        getEmployees,
        getRequests,
        getRequestDetails,
        submitRequest,
        getApprovalHistory,
        submitApproval,
        getExecutionDetails,
        executeRequest,
        getAuditHistory,
    };
})();

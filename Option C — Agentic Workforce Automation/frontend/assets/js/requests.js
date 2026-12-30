
/**
 * OpsFlow AI - Request Utilities
 *
 * Shared helpers for request-related frontend pages.
 */

(function () {
    "use strict";

    const CATEGORY_LABELS = {
        invoice_payment: "Invoice Payment",
        system_access: "System Access",
        leave_request: "Leave Request",
        equipment_request: "Equipment Request",
    };

    /**
     * Escape HTML to prevent unsafe HTML injection.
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
     * Format category identifier.
     */
    function formatCategory(category) {
        return CATEGORY_LABELS[category] || "Unclassified";
    }

    /**
     * Format request status into a CSS class.
     */
    function getStatusClass(status) {
        return `status-${String(status || "")
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, "-")
            .replace(/^-|-$/g, "")}`;
    }

    /**
     * Format an ISO date string for display.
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
            month: "long",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }).format(date);
    }

    /**
     * Format an amount as Indonesian Rupiah.
     */
    function formatCurrency(value, currency = "IDR") {
        if (value === null || value === undefined || value === "") {
            return "-";
        }

        const amount = Number(String(value).replace(/[,. ]/g, ""));

        if (!Number.isFinite(amount)) {
            return String(value);
        }

        return new Intl.NumberFormat("id-ID", {
            style: "currency",
            currency,
            maximumFractionDigits: 0,
        }).format(amount);
    }

    /**
     * Read a query parameter from the current page URL.
     */
    function getQueryParameter(name) {
        return new URLSearchParams(window.location.search).get(name);
    }

    /**
     * Display a notification if the global notification
     * function is available.
     */
    function notify(message, type = "success") {
        if (typeof window.showNotification === "function") {
            window.showNotification(message, type);
        } else {
            console.log(message);
        }
    }

    window.OpsFlowRequestUtils = {
        escapeHTML,
        formatCategory,
        getStatusClass,
        formatDate,
        formatCurrency,
        getQueryParameter,
        notify,
    };
})();

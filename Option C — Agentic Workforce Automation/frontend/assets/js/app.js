
/**
 * OpsFlow AI - Application Controller
 *
 * Handles global UI interactions and application initialization.
 */

(function () {
    "use strict";

    let notificationTimeout = null;

    /**
     * Display a temporary notification.
     *
     * @param {string} message - Notification message.
     * @param {"success"|"error"} type - Notification type.
     * @param {number} duration - Display duration in milliseconds.
     */
    function showNotification(message, type = "success", duration = 3500) {
        const notification = document.getElementById("notification");

        if (!notification) {
            return;
        }

        clearTimeout(notificationTimeout);

        notification.textContent = message;
        notification.className = `notification ${type}`;
        notification.hidden = false;

        notificationTimeout = setTimeout(() => {
            notification.hidden = true;
        }, duration);
    }

    /**
     * Initialize mobile sidebar navigation.
     */
    function initializeSidebar() {
        const sidebar = document.getElementById("sidebar");
        const menuToggle = document.getElementById("menuToggle");

        if (!sidebar || !menuToggle) {
            return;
        }

        menuToggle.addEventListener("click", () => {
            const isOpen = sidebar.classList.toggle("open");

            menuToggle.setAttribute("aria-expanded", String(isOpen));
        });

        document.addEventListener("click", (event) => {
            const clickedInsideSidebar = sidebar.contains(event.target);
            const clickedMenuToggle = menuToggle.contains(event.target);

            if (!clickedInsideSidebar && !clickedMenuToggle) {
                sidebar.classList.remove("open");
                menuToggle.setAttribute("aria-expanded", "false");
            }
        });

        sidebar.querySelectorAll(".nav-link").forEach((link) => {
            link.addEventListener("click", () => {
                sidebar.classList.remove("open");
                menuToggle.setAttribute("aria-expanded", "false");
            });
        });
    }

    /**
     * Initialize global navigation behavior.
     */
    function initializeNavigation() {
        const viewAllButton = document.getElementById("viewAllRequests");

        if (viewAllButton) {
            viewAllButton.addEventListener("click", () => {
                const statusFilter = document.getElementById("statusFilter");
                const searchInput = document.getElementById("requestSearch");

                if (statusFilter) {
                    statusFilter.value = "";
                    statusFilter.dispatchEvent(new Event("change"));
                }

                if (searchInput) {
                    searchInput.value = "";
                    searchInput.dispatchEvent(new Event("input"));
                }
            });
        }
    }

    /**
     * Initialize application-wide behavior.
     */
    function initializeApp() {
        initializeSidebar();
        initializeNavigation();
    }

    window.showNotification = showNotification;

    document.addEventListener("DOMContentLoaded", initializeApp);
})();

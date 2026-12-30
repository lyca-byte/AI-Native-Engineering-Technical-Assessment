
/**
 * OpsFlow AI - Submit Request Page
 *
 * Loads active employees and handles request submission.
 */

(function () {
    "use strict";

    const elements = {
        form: document.getElementById("submitRequestForm"),
        employeeId: document.getElementById("employeeId"),
        description: document.getElementById("description"),
        characterCount: document.getElementById("characterCount"),
        submitButton: document.getElementById("submitRequestButton"),
        submissionResult: document.getElementById("submissionResult"),
        resultRequestId: document.getElementById("resultRequestId"),
        resultRequestStatus: document.getElementById("resultRequestStatus"),
        currentYear: document.getElementById("currentYear"),
    };

    let submissionKey = null;
    let isSubmitting = false;

    function showError(message) {
        if (typeof window.showNotification === "function") {
            window.showNotification(message, "error");
        } else {
            window.alert(message);
        }
    }

    function updateCharacterCount() {
        const length = elements.description.value.length;

        elements.characterCount.textContent = `${length} / 5000`;
    }

    function setSubmitButtonState(loading) {
        elements.submitButton.disabled = loading;
        elements.submitButton.textContent = loading
            ? "Submitting..."
            : "Submit Request";
    }

    async function loadEmployees() {
        try {
            const response = await window.OpsFlowAPI.getEmployees();
            const employees = response.items || [];

            elements.employeeId.innerHTML =
                '<option value="">Select an employee</option>';

            employees.forEach((employee) => {
                const option = document.createElement("option");

                option.value = employee.employee_id;
                option.textContent =
                    `${employee.full_name} (${employee.employee_id}) - ${employee.role}`;

                elements.employeeId.appendChild(option);
            });

            if (employees.length === 0) {
                elements.employeeId.innerHTML =
                    '<option value="">No active employees available</option>';
            }
        } catch (error) {
            elements.employeeId.innerHTML =
                '<option value="">Unable to load employees</option>';

            showError(error.message || "Failed to load employee directory.");
        }
    }

    function showSubmissionResult(response) {
        elements.resultRequestId.textContent = response.request_id || "-";
        elements.resultRequestStatus.textContent = response.status || "-";

        elements.submissionResult.hidden = false;
        elements.form.closest(".form-panel").hidden = true;

        elements.submissionResult.scrollIntoView({
            behavior: "smooth",
            block: "start",
        });
    }

    async function handleSubmit(event) {
        event.preventDefault();

        if (isSubmitting) {
            return;
        }

        const employeeId = elements.employeeId.value;
        const description = elements.description.value.trim();

        if (!employeeId) {
            showError("Please select an employee.");
            elements.employeeId.focus();
            return;
        }

        if (description.length < 10) {
            showError("Request description must contain at least 10 characters.");
            elements.description.focus();
            return;
        }

        if (description.length > 5000) {
            showError("Request description cannot exceed 5000 characters.");
            elements.description.focus();
            return;
        }

        isSubmitting = true;
        setSubmitButtonState(true);

        if (!submissionKey) {
            submissionKey = window.crypto?.randomUUID
                ? window.crypto.randomUUID()
                : `submission-${Date.now()}-${Math.random().toString(16).slice(2)}`;
        }

        try {
            const response = await window.OpsFlowAPI.submitRequest({
                employee_id: employeeId,
                description,
                submission_key: submissionKey,
            });

            showSubmissionResult(response);
        } catch (error) {
            showError(error.message || "Failed to submit request.");

            // Keep the same key so a retry does not create a duplicate request.
        } finally {
            isSubmitting = false;
            setSubmitButtonState(false);
        }
    }

    function initialize() {
        if (!elements.form) {
            return;
        }

        if (elements.currentYear) {
            elements.currentYear.textContent = new Date().getFullYear();
        }

        elements.description.addEventListener(
            "input",
            updateCharacterCount
        );

        elements.form.addEventListener(
            "submit",
            handleSubmit
        );

        updateCharacterCount();
        loadEmployees();
    }

    document.addEventListener("DOMContentLoaded", initialize);
})();


"use strict";

/* =========================================================
   RiskLens - Customer Investigation Detail
   ========================================================= */

/*
 * 1. DOM references
 */

const customerIdElement = document.getElementById("customer-id");

const customerStatusElement = document.getElementById("customer-status");
const riskStatusElement = document.getElementById("risk-status");

const customerNameElement = document.getElementById("customer-name");
const customerEmailElement = document.getElementById("customer-email");
const customerPhoneElement = document.getElementById("customer-phone");
const accountStatusElement = document.getElementById("account-status");
const registrationDateElement = document.getElementById("registration-date");

const riskScoreElement = document.getElementById("risk-score");
const riskCategoryElement = document.getElementById("risk-category");
const anomalyScoreElement = document.getElementById("anomaly-score");
const anomalyRankElement = document.getElementById("anomaly-rank");
const riskEvidenceElement = document.getElementById("risk-evidence");

const loginHistoryBody = document.getElementById("login-history-body");
const transactionHistoryBody = document.getElementById("transaction-history-body");
const deviceHistoryBody = document.getElementById("device-history-body");

const reviewForm = document.getElementById("investigation-review-form");
const reviewOutcomeElement = document.getElementById("review-outcome");
const analystNoteElement = document.getElementById("analyst-note");
const submitReviewButton = document.getElementById("submit-review-button");
const reviewSubmitStatusElement = document.getElementById("review-submit-status");

const reviewHistoryElement = document.getElementById("review-history");


/*
 * 2. Helper functions
 */

function setText(element, value) {
    if (element) {
        element.textContent =
            value === null || value === undefined || value === ""
                ? "-"
                : String(value);
    }
}

function formatNumber(value, decimals = 2) {
    if (value === null || value === undefined) {
        return "-";
    }

    const number = Number(value);

    if (!Number.isFinite(number)) {
        return "-";
    }

    return number.toLocaleString(undefined, {
        maximumFractionDigits: decimals
    });
}

function formatDate(value) {
    if (!value) {
        return "-";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return String(value);
    }

    return date.toLocaleString();
}

function createCell(value) {
    const cell = document.createElement("td");

    cell.textContent =
        value === null || value === undefined || value === ""
            ? "-"
            : String(value);

    return cell;
}

function createEmptyRow(columnCount, message) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");

    cell.colSpan = columnCount;
    cell.className = "empty-state";
    cell.textContent = message;

    row.appendChild(cell);

    return row;
}

function setStatus(element, message, isError = false) {
    if (!element) {
        return;
    }

    element.textContent = message;
    element.classList.toggle("feedback-error", isError);
}

function getCustomerId() {
    return customerIdElement?.textContent.trim() || "";
}


/*
 * 3. API request helper
 */

async function fetchJson(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: {
            "Accept": "application/json",
            ...(options.headers || {})
        }
    });

    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error(
            `Server returned an invalid response (${response.status}).`
        );
    }

    if (!response.ok) {
        const message =
            data.detail ||
            data.message ||
            `Request failed with status ${response.status}.`;

        throw new Error(
            typeof message === "string"
                ? message
                : JSON.stringify(message)
        );
    }

    return data;
}


/*
 * 4. Customer profile
 */

function renderCustomerProfile(profile) {
    setText(customerNameElement, profile.full_name);
    setText(customerEmailElement, profile.email);
    setText(customerPhoneElement, profile.phone_number);
    setText(accountStatusElement, profile.account_status);
    setText(
        registrationDateElement,
        formatDate(profile.registration_date)
    );
}


/*
 * 5. Login history
 *
 * HTML column order:
 * Timestamp | Device ID | IP Address | Location | Status
 */

function renderLoginHistory(events) {
    if (!loginHistoryBody) {
        return;
    }

    loginHistoryBody.replaceChildren();

    if (!Array.isArray(events) || events.length === 0) {
        loginHistoryBody.appendChild(
            createEmptyRow(5, "No login history available.")
        );
        return;
    }

    events.forEach((event) => {
        const row = document.createElement("tr");

        row.appendChild(
            createCell(formatDate(event.event_timestamp))
        );

        row.appendChild(
            createCell(event.device_id)
        );

        row.appendChild(
            createCell(event.ip_address)
        );

        row.appendChild(
            createCell(event.location)
        );

        row.appendChild(
            createCell(event.login_status)
        );

        loginHistoryBody.appendChild(row);
    });
}


/*
 * 6. Transaction history
 *
 * HTML column order:
 * Timestamp | Transaction ID | Amount | Type | Status | Device ID
 */

function renderTransactionHistory(transactions) {
    if (!transactionHistoryBody) {
        return;
    }

    transactionHistoryBody.replaceChildren();

    if (!Array.isArray(transactions) || transactions.length === 0) {
        transactionHistoryBody.appendChild(
            createEmptyRow(6, "No transaction history available.")
        );
        return;
    }

    transactions.forEach((transaction) => {
        const row = document.createElement("tr");

        row.appendChild(
            createCell(formatDate(transaction.transaction_timestamp))
        );

        row.appendChild(
            createCell(transaction.transaction_id)
        );

        row.appendChild(
            createCell(formatNumber(transaction.amount))
        );

        row.appendChild(
            createCell(transaction.transaction_type)
        );

        row.appendChild(
            createCell(transaction.transaction_status)
        );

        row.appendChild(
            createCell(transaction.device_id)
        );

        transactionHistoryBody.appendChild(row);
    });
}


/*
 * 7. Device history
 *
 * HTML column order:
 * Device ID | Device Type | Operating System | Browser | First Seen
 */

function renderDeviceHistory(devices) {
    if (!deviceHistoryBody) {
        return;
    }

    deviceHistoryBody.replaceChildren();

    if (!Array.isArray(devices) || devices.length === 0) {
        deviceHistoryBody.appendChild(
            createEmptyRow(5, "No device history available.")
        );
        return;
    }

    devices.forEach((device) => {
        const row = document.createElement("tr");

        row.appendChild(
            createCell(device.device_id)
        );

        row.appendChild(
            createCell(device.device_type)
        );

        row.appendChild(
            createCell(device.operating_system)
        );

        row.appendChild(
            createCell(device.browser)
        );

        row.appendChild(
            createCell(formatDate(device.first_seen_at))
        );

        deviceHistoryBody.appendChild(row);
    });
}


/*
 * 8. Risk assessment and anomaly information
 */

function renderRiskAssessment(data) {
    const ruleBasedRisk = data.rule_based_risk;
    const anomalyRisk = data.anomaly_risk;

    if (ruleBasedRisk) {
        setText(
            riskScoreElement,
            formatNumber(ruleBasedRisk.risk_score, 0)
        );

        setText(
            riskCategoryElement,
            ruleBasedRisk.risk_category
        );
    } else {
        setText(riskScoreElement, "-");
        setText(riskCategoryElement, "-");
    }

    if (anomalyRisk) {
        setText(
            anomalyScoreElement,
            formatNumber(anomalyRisk.anomaly_score, 4)
        );

        setText(
            anomalyRankElement,
            anomalyRisk.anomaly_rank
        );
    } else {
        setText(anomalyScoreElement, "-");
        setText(anomalyRankElement, "-");
    }

    const assessmentStatus = data.risk_assessment_status;
    const assessmentMessage =
        data.risk_assessment_message ||
        "Risk assessment information loaded.";

    setStatus(riskStatusElement, assessmentMessage);

    renderRiskEvidence(ruleBasedRisk, anomalyRisk);

    return assessmentStatus;
}


/*
 * 9. Risk evidence
 */

function renderRiskEvidence(ruleBasedRisk, anomalyRisk) {
    if (!riskEvidenceElement) {
        return;
    }

    riskEvidenceElement.replaceChildren();

    if (!ruleBasedRisk && !anomalyRisk) {
        riskEvidenceElement.textContent =
            "No risk evidence available.";

        return;
    }

    if (ruleBasedRisk) {
        const heading = document.createElement("h3");
        heading.textContent = "Rule-Based Evidence";

        riskEvidenceElement.appendChild(heading);

        const reasonCodes = ruleBasedRisk.reason_codes || [];
        const evidence = ruleBasedRisk.evidence || {};

        if (reasonCodes.length === 0) {
            const message = document.createElement("p");

            message.textContent =
                "No rule-based reason codes triggered.";

            riskEvidenceElement.appendChild(message);
        }

        reasonCodes.forEach((reasonCode) => {
            const item = document.createElement("div");
            item.className = "review-history-item";

            const title = document.createElement("strong");
            title.textContent = reasonCode;

            item.appendChild(title);

            const detail = evidence[reasonCode];

            if (detail !== undefined) {
                const pre = document.createElement("pre");

                pre.textContent = JSON.stringify(detail, null, 2);
                pre.style.whiteSpace = "pre-wrap";
                pre.style.overflowWrap = "anywhere";

                item.appendChild(pre);
            }

            riskEvidenceElement.appendChild(item);
        });

        const insufficientRules =
            ruleBasedRisk.insufficient_evidence_rules || [];

        if (insufficientRules.length > 0) {
            const message = document.createElement("p");

            message.textContent =
                `Insufficient evidence for: ${insufficientRules.join(", ")}`;

            riskEvidenceElement.appendChild(message);
        }
    }

    if (anomalyRisk) {
        const heading = document.createElement("h3");
        heading.textContent = "Isolation Forest Information";

        const description = document.createElement("p");

        const anomalyStatus =
            anomalyRisk.is_anomaly === null ||
            anomalyRisk.is_anomaly === undefined
                ? "-"
                : anomalyRisk.is_anomaly
                    ? "Yes"
                    : "No";

        description.textContent =
            `Model version: ${anomalyRisk.model_version || "-"}; ` +
            `Anomaly detected: ${anomalyStatus}.`;

        riskEvidenceElement.appendChild(heading);
        riskEvidenceElement.appendChild(description);
    }
}


/*
 * 10. Previous investigation reviews
 */

function renderReviewHistory(reviews) {
    if (!reviewHistoryElement) {
        return;
    }

    reviewHistoryElement.replaceChildren();

    if (!Array.isArray(reviews) || reviews.length === 0) {
        const message = document.createElement("p");

        message.className = "empty-state";
        message.textContent = "No previous investigation reviews.";

        reviewHistoryElement.appendChild(message);
        return;
    }

    reviews.forEach((review) => {
        const item = document.createElement("div");
        item.className = "review-history-item";

        const outcome = document.createElement("strong");
        outcome.textContent = review.outcome;

        const timestamp = document.createElement("p");
        timestamp.className = "muted-text";
        timestamp.textContent = formatDate(review.review_timestamp);

        const note = document.createElement("p");
        note.textContent = review.analyst_note || "No analyst note.";

        item.appendChild(outcome);
        item.appendChild(timestamp);
        item.appendChild(note);

        reviewHistoryElement.appendChild(item);
    });
}


/*
 * 11. Load customer detail
 */

async function loadCustomerDetail() {
    const customerId = getCustomerId();

    if (!customerId) {
        setStatus(
            customerStatusElement,
            "Customer ID is missing.",
            true
        );
        return;
    }

    setStatus(
        customerStatusElement,
        "Loading customer information..."
    );

    try {
        const data = await fetchJson(
            `/api/customers/${encodeURIComponent(customerId)}`
        );

        renderCustomerProfile(data.profile || {});
        renderLoginHistory(data.login_events || []);
        renderTransactionHistory(data.transactions || []);
        renderDeviceHistory(data.devices || []);

        renderRiskAssessment(data);

        renderReviewHistory(
            data.investigation_reviews || []
        );

        setStatus(
            customerStatusElement,
            "Customer information loaded successfully."
        );

    } catch (error) {
        setStatus(
            customerStatusElement,
            `Failed to load customer: ${error.message}`,
            true
        );

        setStatus(
            riskStatusElement,
            "Risk assessment could not be loaded.",
            true
        );

        console.error(
            "Failed to load customer detail:",
            error
        );
    }
}


/*
 * 12. Submit investigation review
 *
 * InvestigationReview tetap terpisah dari ReviewedOutcome.
 */

async function submitInvestigationReview(event) {
    event.preventDefault();

    const customerId = getCustomerId();

    if (!customerId) {
        setStatus(
            reviewSubmitStatusElement,
            "Customer ID is missing.",
            true
        );
        return;
    }

    const outcome = reviewOutcomeElement?.value;
    const analystNote = analystNoteElement?.value.trim() || null;

    if (!outcome) {
        setStatus(
            reviewSubmitStatusElement,
            "Please select an investigation outcome.",
            true
        );
        return;
    }

    if (submitReviewButton) {
        submitReviewButton.disabled = true;
    }

    setStatus(
        reviewSubmitStatusElement,
        "Submitting investigation review..."
    );

    try {
        const result = await fetchJson(
            `/api/customers/${encodeURIComponent(customerId)}/reviews`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    outcome: outcome,
                    analyst_note: analystNote
                })
            }
        );

        setStatus(
            reviewSubmitStatusElement,
            `Review submitted successfully. Review ID: ${result.review_id}`
        );

        reviewForm.reset();

        await loadCustomerDetail();

    } catch (error) {
        setStatus(
            reviewSubmitStatusElement,
            `Failed to submit review: ${error.message}`,
            true
        );

        console.error(
            "Failed to submit investigation review:",
            error
        );

    } finally {
        if (submitReviewButton) {
            submitReviewButton.disabled = false;
        }
    }
}


/*
 * 13. Event listeners and initialization
 */

if (reviewForm) {
    reviewForm.addEventListener(
        "submit",
        submitInvestigationReview
    );
}

loadCustomerDetail();

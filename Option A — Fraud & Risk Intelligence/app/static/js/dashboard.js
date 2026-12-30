
"use strict";

/* =========================================================
   RiskLens - Investigation Dashboard
   ========================================================= */

/*
 * 1. DOM references
 *
 * Mengambil elemen HTML yang akan diperbarui oleh JavaScript.
 */

const totalCustomersElement = document.getElementById("total-customers");
const queueTotalElement = document.getElementById("queue-total");
const excludedTotalElement = document.getElementById("excluded-total");

const rankingMethodElement = document.getElementById("ranking-method");
const refreshQueueButton = document.getElementById("refresh-queue-button");

const queueStatusElement = document.getElementById("queue-status");
const queueTableBody = document.getElementById("queue-table-body");

const comparisonStatusElement = document.getElementById(
    "method-comparison-status"
);
const comparisonTotalElement = document.getElementById("comparison-total");
const comparisonOverlapElement = document.getElementById("comparison-overlap");
const comparisonSimilarityElement = document.getElementById(
    "comparison-similarity"
);

const dataQualityStatusElement = document.getElementById("data-quality-status");
const recordsReadElement = document.getElementById("records-read");
const validRecordsElement = document.getElementById("valid-records");
const rejectedRecordsElement = document.getElementById("rejected-records");


/*
 * 2. Helper functions
 *
 * Fungsi umum untuk format angka, tanggal, dan keamanan teks HTML.
 */

function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => {
        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        };

        return entities[character];
    });
}

function formatNumber(value) {
    if (value === null || value === undefined) {
        return "-";
    }

    const number = Number(value);

    if (!Number.isFinite(number)) {
        return "-";
    }

    return new Intl.NumberFormat("en-US").format(number);
}

function formatDate(value) {
    if (!value) {
        return "-";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return escapeHtml(value);
    }

    return date.toLocaleString();
}

function setText(element, value) {
    if (element) {
        element.textContent = value;
    }
}

function setStatus(element, message, isError = false) {
    if (!element) {
        return;
    }

    element.textContent = message;
    element.classList.toggle("feedback-error", isError);
}

function getNestedValue(object, keys) {
    for (const key of keys) {
        const value = object?.[key];

        if (value !== undefined && value !== null) {
            return value;
        }
    }

    return null;
}


/*
 * 3. API request helper
 *
 * Mengirim HTTP request ke backend FastAPI.
 * Jika API mengembalikan error, pesan akan diteruskan
 * ke bagian yang memanggil fungsi ini.
 */


async function fetchJson(url, options = {}) {
    const response = await fetch(url, {
        headers: {
            "Accept": "application/json",
            ...(options.headers || {})
        },
        ...options
    });

    if (response.status === 401) {
        window.location.assign("/login");
        throw new Error("Authentication required. Redirecting to login.");
    }

    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error(`Server returned an invalid response (${response.status}).`);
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
 * 4. Customer summary
 *
 * Mengambil total customer dari endpoint customer list.
 * Hanya meminta satu item karena dashboard membutuhkan
 * nilai total, bukan seluruh daftar customer.
 */

async function loadCustomerSummary() {
    try {
        const data = await fetchJson("/api/customers?skip=0&limit=1");

        setText(
            totalCustomersElement,
            formatNumber(data.total)
        );
    } catch (error) {
        setText(totalCustomersElement, "-");
        console.error("Failed to load customer summary:", error);
    }
}


/*
 * 5. Investigation queue
 *
 * Mengambil antrean investigasi berdasarkan metode yang dipilih.
 *
 * Rule-Based menampilkan risk_score dan risk_category.
 * Isolation Forest menampilkan anomaly_score dan anomaly_rank.
 * Kedua jenis skor tidak digabungkan.
 */

function renderQueue(customers, selectedMethod) {
    if (!queueTableBody) {
        return;
    }

    if (!Array.isArray(customers) || customers.length === 0) {
        queueTableBody.innerHTML = `
            <tr>
                <td colspan="7" class="empty-state">
                    No customers available in the review queue.
                </td>
            </tr>
        `;
        return;
    }

    queueTableBody.innerHTML = customers.map((customer) => {
        const isRuleBased = selectedMethod === "rule_based";

        let scoreDisplay = "-";
        let categoryDisplay = "-";

        if (isRuleBased) {
            scoreDisplay = formatNumber(customer.risk_score);
            categoryDisplay = escapeHtml(customer.risk_category || "-");
        } else {
            scoreDisplay = formatNumber(customer.anomaly_score);

            categoryDisplay = customer.is_anomaly === true
                ? "Anomaly detected"
                : customer.is_anomaly === false
                    ? "Not anomalous"
                    : "-";
        }

        const customerId = escapeHtml(customer.customer_id);
        const customerName = escapeHtml(customer.customer_name || "-");
        const priorityRank = formatNumber(customer.priority_rank);
        const investigationStatus = escapeHtml(
            customer.investigation_status || "Not reviewed"
        );

        return `
            <tr>
                <td>${priorityRank}</td>
                <td>${customerId}</td>
                <td>${customerName}</td>
                <td>${scoreDisplay}</td>
                <td>${categoryDisplay}</td>
                <td>${investigationStatus}</td>
                <td>
                    <a
                        class="table-action"
                        href="/customers/${encodeURIComponent(customer.customer_id)}"
                    >
                        View details
                    </a>
                </td>
            </tr>
        `;
    }).join("");
}

async function loadReviewQueue() {
    if (!rankingMethodElement) {
        return;
    }

    const selectedMethod = rankingMethodElement.value;

    setStatus(queueStatusElement, "Loading investigation queue...");

    if (refreshQueueButton) {
        refreshQueueButton.disabled = true;
    }

    try {
        const data = await fetchJson(
            `/api/review-queue?selected_method=${encodeURIComponent(selectedMethod)}`
        );

        renderQueue(data.customers, data.selected_method);

        setText(queueTotalElement, formatNumber(data.total));
        setText(excludedTotalElement, formatNumber(data.excluded_total));

        const excludedMessage = data.excluded_total > 0
            ? ` ${data.excluded_total} customers excluded due to insufficient data.`
            : "";

        setStatus(
            queueStatusElement,
            `Queue loaded using ${data.selected_method}.${excludedMessage}`
        );
    } catch (error) {
        if (queueTableBody) {
            queueTableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="empty-state">
                        Unable to load investigation queue.
                    </td>
                </tr>
            `;
        }

        setText(queueTotalElement, "-");
        setText(excludedTotalElement, "-");

        setStatus(
            queueStatusElement,
            `Failed to load queue: ${error.message}`,
            true
        );

        console.error("Failed to load review queue:", error);
    } finally {
        if (refreshQueueButton) {
            refreshQueueButton.disabled = false;
        }
    }
}


/*
 * 6. Method comparison
 *
 * Mengambil hasil perbandingan Rule-Based dan Isolation Forest.
 * Nilai Jaccard similarity ditampilkan sebagai persentase,
 * bukan sebagai accuracy atau fraud detection performance.
 */

async function loadMethodComparison() {
    setStatus(comparisonStatusElement, "Loading method comparison...");

    try {
        const data = await fetchJson("/api/method-comparison?top_n=20");

        const metadata = data.metadata || {};

        setText(
            comparisonTotalElement,
            formatNumber(metadata.total_customers_compared)
        );

        setText(
            comparisonOverlapElement,
            formatNumber(metadata.overlap_count)
        );

        const similarity = metadata.jaccard_similarity;

        setText(
            comparisonSimilarityElement,
            similarity === null || similarity === undefined
                ? "-"
                : `${(Number(similarity) * 100).toFixed(2)}%`
        );

        setStatus(
            comparisonStatusElement,
            metadata.comparison_status === "completed"
                ? "Method comparison loaded."
                : "Method comparison has insufficient data."
        );
    } catch (error) {
        setText(comparisonTotalElement, "-");
        setText(comparisonOverlapElement, "-");
        setText(comparisonSimilarityElement, "-");

        setStatus(
            comparisonStatusElement,
            `Failed to load method comparison: ${error.message}`,
            true
        );

        console.error("Failed to load method comparison:", error);
    }
}


/*
 * 7. Data quality summary
 *
 * Mengambil laporan kualitas data dari backend.
 * Endpoint ini bersifat read-only.
 *
 * Mendukung beberapa kemungkinan nama field agar tampilan
 * tetap dapat membaca variasi struktur totals/metadata.
 */

async function loadDataQuality() {
    setStatus(dataQualityStatusElement, "Loading data quality report...");

    try {
        const data = await fetchJson("/api/data-quality");

        const totals = data.totals || data.metadata || data;

        const recordsRead = getNestedValue(totals, [
            "records_read",
            "total_records_read",
            "total_read"
        ]);

        const validRecords = getNestedValue(totals, [
            "valid_records",
            "total_valid",
            "accepted_records",
            "total_accepted"
        ]);

        const rejectedRecords = getNestedValue(totals, [
            "invalid_records",
            "total_invalid",
            "rejected_records",
            "total_rejected"
        ]);

        setText(recordsReadElement, formatNumber(recordsRead));
        setText(validRecordsElement, formatNumber(validRecords));
        setText(rejectedRecordsElement, formatNumber(rejectedRecords));

        setStatus(
            dataQualityStatusElement,
            "Data quality report loaded."
        );
    } catch (error) {
        setText(recordsReadElement, "-");
        setText(validRecordsElement, "-");
        setText(rejectedRecordsElement, "-");

        setStatus(
            dataQualityStatusElement,
            `Failed to load data quality report: ${error.message}`,
            true
        );

        console.error("Failed to load data quality report:", error);
    }
}


/*
 * 8. Dashboard initialization
 *
 * Memuat setiap bagian dashboard secara terpisah.
 * Kegagalan satu endpoint tidak menghentikan pemuatan
 * bagian dashboard lainnya.
 */

async function initializeDashboard() {
    await Promise.all([
        loadCustomerSummary(),
        loadReviewQueue(),
        loadMethodComparison(),
        loadDataQuality()
    ]);
}


/*
 * 9. Event listeners
 *
 * Refresh button memuat ulang investigation queue.
 * Dropdown mengganti metode ranking dan memuat queue baru.
 */

if (refreshQueueButton) {
    refreshQueueButton.addEventListener("click", loadReviewQueue);
}

if (rankingMethodElement) {
    rankingMethodElement.addEventListener("change", loadReviewQueue);
}


/*
 * 10. Start dashboard
 */

initializeDashboard();

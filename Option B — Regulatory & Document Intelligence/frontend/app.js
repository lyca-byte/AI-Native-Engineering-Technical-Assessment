
// const API_BASE_URL = "http://127.0.0.1:8000";

// // DOM elements
// const roleSelect = document.getElementById("role-select");
// const currentRoleDisplay = document.getElementById("current-role");

// const totalDocumentsDisplay = document.getElementById("total-documents");
// const totalObligationsDisplay = document.getElementById("total-obligations");

// const documentFilter = document.getElementById("document-filter");
// const typeFilter = document.getElementById("type-filter");
// const refreshButton = document.getElementById("refresh-obligations");
// const obligationTableBody = document.getElementById("obligation-table-body");
// const obligationStatus = document.getElementById("obligation-status");

// const qaForm = document.getElementById("qa-form");
// const questionInput = document.getElementById("question-input");
// const askButton = document.getElementById("ask-button");

// const answerContent = document.getElementById("answer-content");
// const sourcesContent = document.getElementById("sources-content");
// const qaStatus = document.getElementById("qa-status");


// // General helpers

// function getSelectedRoleName() {
//     const selectedOption = roleSelect.selectedOptions[0];

//     return selectedOption
//         ? selectedOption.textContent.trim()
//         : "Viewer";
// }


// function updateCurrentRole() {
//     currentRoleDisplay.textContent = getSelectedRoleName();
// }


// function getErrorMessage(data, status) {
//     if (data && typeof data.detail === "string") {
//         return data.detail;
//     }

//     if (data && Array.isArray(data.detail)) {
//         return data.detail
//             .map((item) => item.msg || "Invalid request.")
//             .join(" ");
//     }

//     return `Request failed with HTTP status ${status}.`;
// }


// async function readApiResponse(response) {
//     let data;

//     try {
//         data = await response.json();
//     } catch {
//         throw new Error("The server returned an invalid response.");
//     }

//     if (!response.ok) {
//         throw new Error(getErrorMessage(data, response.status));
//     }

//     return data;
// }


// // Obligation Registry

// function setRegistryMessage(message) {
//     obligationTableBody.replaceChildren();

//     const row = document.createElement("tr");
//     const cell = document.createElement("td");

//     cell.colSpan = 5;
//     cell.className = "empty-state";
//     cell.textContent = message;

//     row.appendChild(cell);
//     obligationTableBody.appendChild(row);
// }


// function createTableCell(value) {
//     const cell = document.createElement("td");
//     cell.textContent = value || "—";
//     return cell;
// }


// function displayObligations(obligations) {
//     obligationTableBody.replaceChildren();

//     if (!obligations || obligations.length === 0) {
//         setRegistryMessage("No obligations found for the selected filters.");
//         return;
//     }

//     obligations.forEach((obligation) => {
//         const row = document.createElement("tr");

//         row.appendChild(
//             createTableCell(
//                 `${obligation.document_title} (${obligation.document_id})`
//             )
//         );

//         row.appendChild(
//             createTableCell(obligation.section_ref)
//         );

//         row.appendChild(
//             createTableCell(obligation.wording)
//         );

//         row.appendChild(
//             createTableCell(obligation.obligation_type)
//         );

//         row.appendChild(
//             createTableCell(obligation.deadline)
//         );

//         obligationTableBody.appendChild(row);
//     });
// }


// function updateDocumentFilter(documents) {
//     const previousValue = documentFilter.value;

//     documentFilter.replaceChildren();

//     const allOption = document.createElement("option");
//     allOption.value = "";
//     allOption.textContent = "All accessible documents";
//     documentFilter.appendChild(allOption);

//     documents.forEach((documentItem) => {
//     const option = document.createElement("option");
//     option.value = documentItem.document_id;
//     option.textContent =
//         `${documentItem.document_id} — ${documentItem.title}`;
//     documentFilter.appendChild(option);
//     });

//     const previousOptionExists = Array.from(
//         documentFilter.options
//     ).some((option) => option.value === previousValue);

//     if (previousOptionExists) {
//         documentFilter.value = previousValue;
//     }
// }


// async function loadRegistry() {
//     const role = roleSelect.value;
//     const documentId = documentFilter.value;
//     const obligationType = typeFilter.value;

//     refreshButton.disabled = true;
//     obligationStatus.textContent = "Loading obligation registry...";

//     setRegistryMessage("Loading data. Please wait.");

//     const params = new URLSearchParams({
//         role: role,
//     });

//     if (documentId) {
//         params.set("document_id", documentId);
//     }

//     if (obligationType) {
//         params.set("obligation_type", obligationType);
//     }

//     try {
//         const response = await fetch(
//             `${API_BASE_URL}/api/v1/registry?${params.toString()}`
//         );

//         const data = await readApiResponse(response);

//         totalDocumentsDisplay.textContent = data.total_documents;
//         totalObligationsDisplay.textContent = data.total_obligations;

//         updateDocumentFilter(data.documents);
//         displayObligations(data.obligations);

//         obligationStatus.textContent =
//             `Showing ${data.obligations.length} obligation(s) for ${getSelectedRoleName()}.`;

//     } catch (error) {
//         console.error("Registry request failed:", error);

//         totalDocumentsDisplay.textContent = "—";
//         totalObligationsDisplay.textContent = "—";

//         setRegistryMessage(
//             error.message || "Unable to load obligation registry."
//         );

//         obligationStatus.textContent =
//             "Registry could not be loaded. Check the backend connection.";
//     } finally {
//         refreshButton.disabled = false;
//     }
// }


// // Q&A display helpers

// function displayAnswer(answer) {
//     answerContent.textContent = answer;
// }


// function displaySources(sources) {
//     sourcesContent.replaceChildren();

//     if (!sources || sources.length === 0) {
//         const message = document.createElement("p");
//         message.className = "placeholder-text";
//         message.textContent = "No source references available.";

//         sourcesContent.appendChild(message);
//         return;
//     }

//     const sourceList = document.createElement("ul");

//     sources.forEach((source) => {
//         const listItem = document.createElement("li");

//         const documentLabel = document.createElement("strong");
//         documentLabel.textContent =
//             `${source.document_id}, Section ${source.section_ref}`;

//         const wording = document.createElement("p");
//         wording.textContent = source.wording;

//         listItem.appendChild(documentLabel);
//         listItem.appendChild(wording);

//         if (source.deadline) {
//             const deadline = document.createElement("p");
//             deadline.textContent = `Deadline: ${source.deadline}`;
//             listItem.appendChild(deadline);
//         }

//         sourceList.appendChild(listItem);
//     });

//     sourcesContent.appendChild(sourceList);
// }


// function displayError(message) {
//     answerContent.textContent = message;

//     sourcesContent.replaceChildren();

//     const placeholder = document.createElement("p");
//     placeholder.className = "placeholder-text";
//     placeholder.textContent =
//         "Sources are unavailable because the request did not complete.";

//     sourcesContent.appendChild(placeholder);
// }


// // Q&A API

// async function submitQuestion(event) {
//     event.preventDefault();

//     const question = questionInput.value.trim();
//     const role = roleSelect.value;

//     if (!question) {
//         displayError("Please enter a question before submitting.");
//         qaStatus.textContent = "A question is required.";
//         return;
//     }

//     if (question.length > 1000) {
//         displayError("The question cannot exceed 1,000 characters.");
//         qaStatus.textContent = "Question is too long.";
//         return;
//     }

//     askButton.disabled = true;
//     askButton.textContent = "Processing...";
//     qaStatus.textContent = "Sending question to the compliance service.";

//     displayAnswer("Generating an answer. Please wait...");
//     sourcesContent.replaceChildren();

//     try {
//         const response = await fetch(`${API_BASE_URL}/api/v1/qa`, {
//             method: "POST",
//             headers: {
//                 "Content-Type": "application/json",
//             },
//             body: JSON.stringify({
//                 role: role,
//                 question: question,
//             }),
//         });

//         const data = await readApiResponse(response);

//         displayAnswer(data.answer);
//         displaySources(data.sources);

//         qaStatus.textContent = "Answer generated successfully.";

//     } catch (error) {
//         console.error("Q&A request failed:", error);

//         displayError(
//             error.message ||
//             "Unable to connect to the compliance service."
//         );

//         qaStatus.textContent =
//             "The request could not be completed. Check the backend connection.";
//     } finally {
//         askButton.disabled = false;
//         askButton.textContent = "Ask Compliance Assistant";
//     }
// }


// // Event listeners

// roleSelect.addEventListener("change", () => {
//     updateCurrentRole();

//     // Reset document filter because accessible documents may change.
//     documentFilter.value = "";

//     loadRegistry();
// });

// refreshButton.addEventListener("click", loadRegistry);

// documentFilter.addEventListener("change", loadRegistry);
// typeFilter.addEventListener("change", loadRegistry);

// qaForm.addEventListener("submit", submitQuestion);


// // Initial UI state

// updateCurrentRole();
// loadRegistry();



const API_BASE_URL = "http://127.0.0.1:8000";

// DOM elements
const roleSelect = document.getElementById("role-select");
const currentRoleDisplay = document.getElementById("current-role");

const totalDocumentsDisplay = document.getElementById("total-documents");
const totalObligationsDisplay = document.getElementById("total-obligations");

const documentFilter = document.getElementById("document-filter");
const typeFilter = document.getElementById("type-filter");
const refreshButton = document.getElementById("refresh-obligations");
const obligationTableBody = document.getElementById("obligation-table-body");
const obligationStatus = document.getElementById("obligation-status");

const qaForm = document.getElementById("qa-form");
const questionInput = document.getElementById("question-input");
const askButton = document.getElementById("ask-button");

const answerContent = document.getElementById("answer-content");
const sourcesContent = document.getElementById("sources-content");
const qaStatus = document.getElementById("qa-status");

// General helpers
function getSelectedRoleName() {
    const selectedOption = roleSelect.selectedOptions[0];
    return selectedOption ? selectedOption.textContent.trim() : "Viewer";
}

function updateCurrentRole() {
    currentRoleDisplay.textContent = getSelectedRoleName();
}

function getErrorMessage(data, status) {
    if (data && typeof data.detail === "string") {
        return data.detail;
    }

    if (data && Array.isArray(data.detail)) {
        return data.detail
            .map((item) => item.msg || "Invalid request.")
            .join(" ");
    }

    return `Request failed with HTTP status ${status}.`;
}

async function readApiResponse(response) {
    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error("The server returned an invalid response.");
    }

    if (!response.ok) {
        throw new Error(getErrorMessage(data, response.status));
    }

    return data;
}

// Safe Markdown formatting
function appendFormattedInlineText(parent, text) {
    const pattern = /(\*\*([^*]+)\*\*|__([^_]+)__|\*([^*]+)\*|_([^_]+)_)/g;

    let lastIndex = 0;
    let match;

    while ((match = pattern.exec(text)) !== null) {
        if (match.index > lastIndex) {
            const plainText = document.createTextNode(
                text.slice(lastIndex, match.index)
            );
            parent.appendChild(plainText);
        }

        let element;

        if (match[2] !== undefined || match[3] !== undefined) {
            element = document.createElement("strong");
            element.textContent = match[2] || match[3];
        } else {
            element = document.createElement("em");
            element.textContent = match[4] || match[5];
        }

        parent.appendChild(element);
        lastIndex = pattern.lastIndex;
    }

    if (lastIndex < text.length) {
        parent.appendChild(
            document.createTextNode(text.slice(lastIndex))
        );
    }
}

function normalizeMarkdown(answer) {
    return String(answer || "")
        .replace(/\r\n/g, "\n")
        .replace(/\\([*#_`-])/g, "$1")
        .replace(/\*\*(.*?)\*\*/g, "**$1**")
        .trim();
}

function displayFormattedAnswer(answer) {
    answerContent.replaceChildren();

    const normalized = normalizeMarkdown(answer);

    if (!normalized) {
        const message = document.createElement("p");
        message.className = "placeholder-text";
        message.textContent = "No answer was provided.";
        answerContent.appendChild(message);
        return;
    }

    const lines = normalized.split("\n");
    let currentList = null;
    let currentListType = null;

    lines.forEach((rawLine) => {
        const line = rawLine.trim();

        if (!line) {
            currentList = null;
            currentListType = null;
            return;
        }

        const bulletMatch = line.match(/^[-*+]\s+(.+)$/);
        const numberedMatch = line.match(/^\d+[.)]\s+(.+)$/);

        if (bulletMatch || numberedMatch) {
            const listType = bulletMatch ? "ul" : "ol";

            if (!currentList || currentListType !== listType) {
                currentList = document.createElement(listType);
                answerContent.appendChild(currentList);
                currentListType = listType;
            }

            const item = document.createElement("li");
            appendFormattedInlineText(
                item,
                bulletMatch ? bulletMatch[1] : numberedMatch[1]
            );

            currentList.appendChild(item);
            return;
        }

        currentList = null;
        currentListType = null;

        const headingMatch = line.match(/^#{1,3}\s+(.+)$/);
        const paragraph = document.createElement(
            headingMatch ? "h4" : "p"
        );

        appendFormattedInlineText(
            paragraph,
            headingMatch ? headingMatch[1] : line
        );

        answerContent.appendChild(paragraph);
    });
}

// Obligation Registry
function setRegistryMessage(message) {
    obligationTableBody.replaceChildren();

    const row = document.createElement("tr");
    const cell = document.createElement("td");

    cell.colSpan = 5;
    cell.className = "empty-state";
    cell.textContent = message;

    row.appendChild(cell);
    obligationTableBody.appendChild(row);
}

function createTableCell(value) {
    const cell = document.createElement("td");
    cell.textContent = value || "—";
    return cell;
}

function displayObligations(obligations) {
    obligationTableBody.replaceChildren();

    if (!obligations || obligations.length === 0) {
        setRegistryMessage("No obligations found for the selected filters.");
        return;
    }

    obligations.forEach((obligation) => {
        const row = document.createElement("tr");

        row.appendChild(createTableCell(
            `${obligation.document_title} (${obligation.document_id})`
        ));

        row.appendChild(createTableCell(obligation.section_ref));
        row.appendChild(createTableCell(obligation.wording));
        row.appendChild(createTableCell(obligation.obligation_type));
        row.appendChild(createTableCell(obligation.deadline));

        obligationTableBody.appendChild(row);
    });
}

function updateDocumentFilter(documents) {
    const previousValue = documentFilter.value;

    documentFilter.replaceChildren();

    const allOption = document.createElement("option");
    allOption.value = "";
    allOption.textContent = "All accessible documents";

    documentFilter.appendChild(allOption);

    documents.forEach((documentItem) => {
        const option = document.createElement("option");

        option.value = documentItem.document_id;
        option.textContent =
            `${documentItem.document_id} — ${documentItem.title}`;

        documentFilter.appendChild(option);
    });

    const previousOptionExists = Array.from(
        documentFilter.options
    ).some((option) => option.value === previousValue);

    if (previousOptionExists) {
        documentFilter.value = previousValue;
    }
}

async function loadRegistry() {
    const role = roleSelect.value;
    const documentId = documentFilter.value;
    const obligationType = typeFilter.value;

    refreshButton.disabled = true;
    obligationStatus.textContent = "Loading obligation registry.";

    setRegistryMessage("Loading data. Please wait.");

    const params = new URLSearchParams({ role: role });

    if (documentId) {
        params.set("document_id", documentId);
    }

    if (obligationType) {
        params.set("obligation_type", obligationType);
    }

    try {
        const response = await fetch(
            `${API_BASE_URL}/api/v1/registry?${params.toString()}`
        );

        const data = await readApiResponse(response);

        totalDocumentsDisplay.textContent = data.total_documents;
        totalObligationsDisplay.textContent = data.total_obligations;

        updateDocumentFilter(data.documents);
        displayObligations(data.obligations);

        obligationStatus.textContent =
            `Showing ${data.obligations.length} obligation(s) for ${getSelectedRoleName()}.`;

    } catch (error) {
        console.error("Registry request failed:", error);

        totalDocumentsDisplay.textContent = "—";
        totalObligationsDisplay.textContent = "—";

        setRegistryMessage(
            error.message || "Unable to load obligation registry."
        );

        obligationStatus.textContent =
            "Registry could not be loaded. Check the backend connection.";

    } finally {
        refreshButton.disabled = false;
    }
}

// Q&A display helpers
function displayAnswer(answer) {
    displayFormattedAnswer(answer);
}

function displaySources(sources) {
    sourcesContent.replaceChildren();

    if (!sources || sources.length === 0) {
        const message = document.createElement("p");
        message.className = "placeholder-text";
        message.textContent = "No source references available.";

        sourcesContent.appendChild(message);
        return;
    }

    const sourceList = document.createElement("ul");

    sources.forEach((source) => {
        const listItem = document.createElement("li");

        const documentLabel = document.createElement("strong");
        documentLabel.textContent =
            `${source.document_id}, Section ${source.section_ref}`;

        const wording = document.createElement("p");
        wording.textContent = source.wording;

        listItem.appendChild(documentLabel);
        listItem.appendChild(wording);

        if (source.deadline) {
            const deadline = document.createElement("p");
            deadline.textContent = `Deadline: ${source.deadline}`;
            listItem.appendChild(deadline);
        }

        sourceList.appendChild(listItem);
    });

    sourcesContent.appendChild(sourceList);
}

function displayError(message) {
    answerContent.replaceChildren();

    const errorMessage = document.createElement("p");
    errorMessage.textContent = message;

    answerContent.appendChild(errorMessage);

    sourcesContent.replaceChildren();

    const placeholder = document.createElement("p");
    placeholder.className = "placeholder-text";
    placeholder.textContent =
        "Sources are unavailable because the request did not complete.";

    sourcesContent.appendChild(placeholder);
}

// Q&A API
async function submitQuestion(event) {
    event.preventDefault();

    const question = questionInput.value.trim();
    const role = roleSelect.value;

    if (!question) {
        displayError("Please enter a question before submitting.");
        qaStatus.textContent = "A question is required.";
        return;
    }

    if (question.length > 1000) {
        displayError("The question cannot exceed 1,000 characters.");
        qaStatus.textContent = "Question is too long.";
        return;
    }

    askButton.disabled = true;
    askButton.textContent = "Processing...";

    qaStatus.textContent =
        "Sending question to the compliance service.";

    displayAnswer("Generating an answer. Please wait...");
    sourcesContent.replaceChildren();

    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/qa`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                role: role,
                question: question,
            }),
        });

        const data = await readApiResponse(response);

        displayAnswer(data.answer);
        displaySources(data.sources);

        qaStatus.textContent = "Answer generated successfully.";

    } catch (error) {
        console.error("Q&A request failed:", error);

        displayError(
            error.message ||
            "Unable to connect to the compliance service."
        );

        qaStatus.textContent =
            "The request could not be completed. Check the backend connection.";

    } finally {
        askButton.disabled = false;
        askButton.textContent = "Ask Compliance Assistant";
    }
}

// Event listeners
roleSelect.addEventListener("change", () => {
    updateCurrentRole();
    documentFilter.value = "";
    loadRegistry();
});

refreshButton.addEventListener("click", loadRegistry);
documentFilter.addEventListener("change", loadRegistry);
typeFilter.addEventListener("change", loadRegistry);
qaForm.addEventListener("submit", submitQuestion);

// Initial UI state
updateCurrentRole();
loadRegistry();

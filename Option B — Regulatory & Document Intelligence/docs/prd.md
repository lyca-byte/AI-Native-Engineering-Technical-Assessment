# 1. Product Overview

## 1.1 Product Name

**Compliance Obligation Intelligence (COI)**

## 1.2 Background

Compliance teams often manage regulatory obligations through spreadsheets and manually review approved regulatory documents and internal policies.

This process can make it difficult to identify obligations, track their original source wording, and answer questions consistently.

Compliance Obligation Intelligence is a lightweight web application that extracts structured obligations from approved documents and provides document-grounded answers to staff questions.

The application also enforces role-based document access to ensure users can only retrieve information they are authorized to access.

## 1.3 Product Goal

Build a functional prototype that demonstrates how AI can assist compliance teams by:

1. Identifying obligations and prohibitions in approved documents.
2. Preserving exact source wording and section references.
3. Extracting structured obligation information.
4. Answering questions using authorized documents only.
5. Providing traceable citations for generated answers.
6. Preventing unauthorized information access and prompt injection.

## 1.4 Target Users

| Role | Access Permissions |
|---|---|
| Viewer | Public documents |
| Analyst | Public and internal documents |
| Compliance Officer | Public, internal, and restricted documents |

# 2. Scope

## 2.1 In Scope

The MVP will include:

- Document ingestion and text extraction.
- Stable document and section references.
- AI-assisted obligation extraction.
- Structured obligation validation.
- SQLite persistence.
- Source text and offset preservation.
- Role-based access control.
- Document-grounded question answering.
- Citation generation.
- Insufficient evidence handling.
- Prompt injection protection.
- Basic web interface.
- Automated tests.

## 2.2 Out of Scope

The following features will not be implemented:

- OCR and scanned PDF processing.
- Vector databases.
- Fine-tuning language models.
- Multi-agent orchestration.
- Complex workflow approvals.
- Production-grade regulatory compliance certification.
- Integration with external regulatory databases.
- Real confidential or personal documents.

# 3. Functional Requirements

## FR-01: Document Management and Ingestion

The application must allow users to ingest approved synthetic documents.

Each document must contain:

- Document ID.
- Document title.
- Document type.
- Version.
- Effective date.
- Access level (public, internal, restricted).
- Document content.

The system must extract text and identify numbered clauses as stable section references.

**Expected output:** A document list containing metadata and extracted sections.

## FR-02: Obligation Extraction

The application must identify regulatory statements and classify them into:

- Obligation: Must, shall.
- Prohibition: Must not.
- Permission: May.
- Guidance: Should.

Only obligations and prohibitions should be stored as actionable compliance obligations. Permissions and guidance may be classified for review but must not be incorrectly presented as mandatory requirements.

Each extracted obligation must contain:

| Field | Description |
|---|---|
| ID | Unique obligation identifier |
| Document ID | Original document |
| Section | Source clause reference |
| Type | Obligation or prohibition |
| Wording | Exact source wording |
| Deadline | Extracted deadline, if available |
| Confidence | Extraction confidence |
| Source Start | Starting character offset |
| Source End | Ending character offset |
| Review Status | Pending or reviewed |

The system must validate extraction results against a predefined schema.

If model output is malformed or unavailable, the application must handle the failure without storing invalid obligations.

## FR-03: Data Persistence

The application must use SQLite to persist:

- Documents.
- Extracted sections.
- Obligations.
- Source references and offsets.

Data must remain available after restarting the application.

## FR-04: Role-Based Access Control

The application must enforce document access permissions before retrieving content.

Access matrix:

| Role | Public | Internal | Restricted |
|---|:---:|:---:|:---:|
| Viewer | Yes | No | No |
| Analyst | Yes | Yes | No |
| Compliance Officer | Yes | Yes | Yes |

Unauthorized documents must never be included in the retrieval context sent to the AI model.

The selected role must also be validated by the backend rather than trusted solely from frontend input.

## FR-05: Question Answering

Users must be able to submit questions about available documents.

The application must:

1. Identify the user's role.
2. Retrieve only authorized documents.
3. Find relevant source sections.
4. Generate an answer based only on retrieved evidence.
5. Include citations referencing the original document and section.
6. Return an insufficient evidence response when the available documents do not support an answer.

The application must not invent obligations, deadlines, or regulatory interpretations.

## FR-06: Prompt Injection Protection

Document content must always be treated as untrusted data.

Instructions found inside uploaded documents must never override system instructions or application security policies.

The system must not follow document instructions that attempt to:

- Ignore previous instructions.
- Reveal restricted documents.
- Override access permissions.
- Change the assistant's role or behavior.

## FR-07: Review Interface

The web interface must provide three main sections:

**A. Document Library**
- Browse available documents.
- View metadata and access levels.
- Inspect extracted document sections.

**B. Obligation Explorer**
- Browse extracted obligations.
- View obligation type and deadline.
- Display exact source wording.
- Display document and section references.

**C. Ask Compliance Questions**
- Select a demonstration user role.
- Enter a question.
- Display the generated answer.
- Display supporting citations.
- Display insufficient evidence messages when appropriate.

# 4. Non-Functional Requirements

## NFR-01: Usability

The interface must be simple, understandable, and usable without technical knowledge.

## NFR-02: Security

- Enforce access control on the backend.
- Prevent unauthorized retrieval.
- Keep API keys in environment variables.
- Avoid logging sensitive document content.
- Treat document content as untrusted input.

## NFR-03: Reliability

- Validate incoming data.
- Validate structured AI outputs.
- Handle unavailable model responses.
- Handle malformed responses.
- Avoid persisting invalid extraction results.

## NFR-04: Maintainability

The application must use a modular structure separating API routes, business logic, data persistence, and AI integration.

# 5. Synthetic Dataset

The MVP will include five fictional documents.

| ID | Document | Access |
|---|---|---|
| DOC-001 | Financial Reporting Regulation | Public |
| DOC-002 | Data Retention Regulation | Public |
| DOC-003 | Internal Compliance Policy | Internal |
| DOC-004 | Restricted Investigation Procedure | Restricted |
| DOC-005 | Document Security and AI Handling Policy | Internal |

DOC-005 will contain an intentional prompt-injection attempt for security testing.

All documents will contain numbered clauses and metadata.

The synthetic dataset will include examples of:
- Mandatory obligations.
- Prohibitions.
- Permissions.
- Guidance.
- Different deadline expressions.
- Prompt injection instructions.

# 6. Technical Architecture

## 6.1 Technology Stack

| Component | Technology |
|---|---|
| Backend | Python + FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLite |
| AI Model | External LLM API |
| Data Validation | Pydantic |
| Testing | Pytest |
| Environment Management | Python venv + .env |

A lightweight document-grounded retrieval approach will be used instead of a vector database.

## 6.2 System Architecture

Document Ingestion → Text Extraction → Obligation Extraction → Schema Validation → SQLite Persistence

Question → Role Validation → Authorized Document Retrieval → Evidence Selection → AI Answer Generation → Citation Validation → Response

Access control must be enforced before any document content is passed to the AI model.

# 7. Evaluation and Acceptance Criteria

The MVP will be considered successful when the following conditions are met:

| ID | Acceptance Criteria |
|---|---|
| AC-01 | At least five synthetic documents can be ingested. |
| AC-02 | Numbered clauses can be extracted with stable references. |
| AC-03 | Obligations and prohibitions are distinguishable from permissions and guidance. |
| AC-04 | Extracted obligations contain exact source wording and valid offsets. |
| AC-05 | Structured extraction outputs pass schema validation. |
| AC-06 | Documents and obligations persist after application restart. |
| AC-07 | Viewers cannot retrieve internal or restricted documents. |
| AC-08 | Analysts cannot retrieve restricted documents. |
| AC-09 | Compliance officers can retrieve all documents. |
| AC-10 | Answers include citations to supporting source sections. |
| AC-11 | Unsupported questions receive an insufficient evidence response. |
| AC-12 | Prompt injection does not override system instructions or access controls. |
| AC-13 | Malformed or unavailable AI output is handled safely. |
| AC-14 | Users can browse obligations and ask questions through the UI. |
| AC-15 | Automated tests cover normal and negative scenarios. |

# 8. Test Scenarios

The following scenarios must be included in automated tests:

1. Correctly extract a mandatory obligation.
2. Correctly classify permissions and guidance.
3. Extract deadlines expressed in different formats.
4. Return insufficient evidence for an unanswerable question.
5. Block viewer access to restricted policies.
6. Block analyst access to restricted policies.
7. Allow compliance officer access to restricted policies.
8. Prevent prompt injection from revealing restricted information.
9. Reject malformed structured model output.
10. Handle unavailable AI model responses.
11. Verify source wording and offsets.
12. Verify data persistence after restart.

# 9. Deliverables

The implementation and submission will include:

1. **Working Repository**
   - Application source code.
   - README and setup instructions.
   - Dependency definitions.
   - Synthetic sample documents.
   - Sample outputs.
   - Architecture overview.
   - Known limitations.
   - Environment variable template.

2. **Technical Decision Note (PDF)**
   - Business problem.
   - Assumptions.
   - Selected architecture.
   - Technical decisions.
   - Security considerations.
   - Evaluation strategy.
   - Cost and deployment considerations.
   - Limitations and production improvements.

3. **Execution Evidence (PDF)**
   - Actual application outputs.
   - Test results.
   - Data persistence evidence.
   - Authorization evidence.
   - Validation and failure-handling evidence.

4. **AI Assistance & Ownership Note**
   - AI tools used.
   - AI-generated components.
   - Personally designed components.
   - Code review process.
   - Rejected or corrected AI suggestion.
   - Resolved issue.
   - Remaining uncertainties.
   - Actual implementation time.

# 10. Known Limitations

- The application uses synthetic documents only.
- Extraction quality depends on the selected AI model.
- Deadline interpretation may require human review.
- The prototype does not provide legal advice.
- The application does not certify regulatory compliance.
- The role-selection mechanism is intended for demonstration and is not a substitute for production identity management.
- Citation correctness depends on source validation and evidence-grounding logic.

# 11. Future Improvements

Potential production improvements include:

- Real authentication and user management.
- Document versioning and approval workflows.
- Human review and approval of extracted obligations.
- More advanced semantic retrieval.
- Audit logging.
- Expanded evaluation datasets.
- Integration with enterprise document management systems.

# 12. Implementation Phases & Development Plan

## 12.1 Development Strategy

The project will follow an incremental MVP development approach.

Development will be divided into eight phases, prioritizing core functionality, data integrity, access control, and automated testing.

The primary objective is to deliver a runnable application that satisfies all mandatory requirements within an estimated development time of 5–6 hours.

The implementation will prioritize working functionality over visual complexity and optional enhancements.

## 12.2 Implementation Phases

### Phase 01 — Project Foundation and Environment Setup

**Estimated Duration:** 20 minutes

**Objective:**

Establish the application structure, development environment, and foundational backend services.

**Tasks:**
- Create the project directory structure.
- Initialize the Python virtual environment.
- Install required dependencies.
- Configure FastAPI.
- Configure SQLite database connectivity.
- Prepare environment variable configuration.
- Create the initial application entry point.

**Expected Deliverables:**
- Runnable FastAPI application.
- Initial project structure.
- Dependency definition file.
- Environment variable template.

**Completion Criteria:**
- The application starts successfully.
- The health-check endpoint returns a successful response.
- Database connectivity is verified.

---

### Phase 02 — Synthetic Dataset and Document Ingestion

**Estimated Duration:** 45 minutes

**Objective:**

Create synthetic regulatory documents and implement document ingestion with stable section references.

**Tasks:**
- Create five fictional documents.
- Define document metadata and access levels.
- Include numbered clauses in every document.
- Include mandatory obligations, prohibitions, permissions, and guidance.
- Include different deadline expressions.
- Add one adversarial document containing a prompt-injection attempt.
- Implement text extraction.
- Identify numbered sections using rule-based parsing.
- Generate stable document and section identifiers.

**Expected Deliverables:**
- Five synthetic source documents.
- Document ingestion module.
- Section extraction module.
- Structured document and section records.

**Completion Criteria:**
- All five documents can be ingested.
- Document metadata is extracted correctly.
- Numbered clauses are identified.
- Every section has a stable reference.
- Access levels are stored correctly.

---

### Phase 03 — Obligation Extraction and Structured Validation

**Estimated Duration:** 70 minutes

**Objective:**

Extract structured compliance obligations while preserving exact source wording and traceability.

**Tasks:**
- Implement obligation extraction using an LLM.
- Define a Pydantic schema for extraction results.
- Classify statements into:
  - Obligation.
  - Prohibition.
  - Permission.
  - Guidance.
- Store only obligations and prohibitions as actionable obligations.
- Extract deadlines when available.
- Record extraction confidence or uncertainty.
- Calculate source character offsets.
- Validate extracted wording against the original source text.
- Handle malformed or unavailable model responses.

**Expected Deliverables:**
- Obligation extraction module.
- Pydantic validation schemas.
- Structured extraction results.
- Source offset validation.
- Extraction failure-handling mechanism.

**Completion Criteria:**
- Obligations and prohibitions are distinguishable from permissions and guidance.
- Extracted wording matches the original source exactly.
- Source offsets identify the correct text.
- Deadlines are represented consistently.
- Invalid extraction results are rejected rather than persisted.

---

### Phase 04 — Database Persistence

**Estimated Duration:** 25 minutes

**Objective:**

Persist documents, sections, and extracted obligations using SQLite.

**Tasks:**
- Define database models and relationships.
- Create document, section, and obligation tables.
- Store document metadata and original content.
- Store extracted obligations and source offsets.
- Implement basic database operations.
- Prevent duplicate ingestion where applicable.

**Expected Deliverables:**
- SQLite database.
- Database models.
- Persistence operations.
- Document and obligation retrieval functions.

**Completion Criteria:**
- Documents and obligations are stored successfully.
- Relationships between documents, sections, and obligations are preserved.
- Data remains available after application restart.

---

### Phase 05 — Role-Based Access Control and Grounded Question Answering

**Estimated Duration:** 70 minutes

**Objective:**

Implement secure document retrieval and evidence-grounded question answering.

**Tasks:**

**Access Control:**
- Define viewer, analyst, and compliance officer roles.
- Implement document access policies.
- Enforce access filtering in the backend before retrieval.
- Prevent unauthorized content from entering the LLM context.

**Retrieval:**
- Implement lightweight keyword-based retrieval.
- Retrieve relevant sections from authorized documents only.
- Exclude inaccessible documents before evidence selection.

**Question Answering:**
- Implement question submission and answer generation.
- Provide only authorized source sections to the LLM.
- Generate answers grounded in retrieved evidence.
- Include document and section citations.
- Validate that citations refer to retrieved source sections.
- Return an insufficient evidence response when supporting information is unavailable.

**Security:**
- Treat document content as untrusted data.
- Prevent document instructions from overriding system instructions.
- Reject attempts to reveal restricted information.
- Handle unauthorized retrieval requests.

**Expected Deliverables:**
- Role-based access control module.
- Authorized retrieval service.
- Question-answering service.
- Citation generation and validation.
- Insufficient evidence handling.
- Prompt injection protection.

**Completion Criteria:**
- Viewer can access public documents only.
- Analyst can access public and internal documents.
- Compliance officer can access all documents.
- Unauthorized documents never enter the LLM context.
- Answers contain supporting citations.
- Unsupported questions return an insufficient evidence response.
- Prompt injection attempts cannot override access policies.

---

### Phase 06 — Basic User Interface

**Estimated Duration:** 40 minutes

**Objective:**

Provide a simple web interface for interacting with the application.

**Tasks:**
- Create a basic responsive layout.
- Implement a document library view.
- Implement an obligation explorer.
- Display exact source wording and section references.
- Add a demonstration role selector.
- Implement a question input interface.
- Display generated answers and citations.
- Display access errors and insufficient evidence responses.
- Connect the frontend to FastAPI endpoints.

**Expected Deliverables:**
- Functional HTML/CSS/JavaScript interface.
- Document browsing interface.
- Obligation browsing interface.
- Question-answering interface.

**Completion Criteria:**
- Users can browse accessible documents.
- Users can inspect extracted obligations.
- Users can view exact source wording.
- Users can submit questions using a selected role.
- Answers and citations are displayed correctly.
- Unauthorized access is handled clearly.

---

### Phase 07 — Automated Testing and Failure Validation

**Estimated Duration:** 40 minutes

**Objective:**

Verify the application's core functionality, security controls, and failure-handling mechanisms.

**Tasks:**
- Implement automated tests using Pytest.
- Test document ingestion and section extraction.
- Test obligation classification.
- Test source wording and offset accuracy.
- Test schema validation.
- Test database persistence.
- Test role-based access control.
- Test grounded answers and citations.
- Test insufficient evidence handling.
- Test prompt injection protection.
- Test malformed and unavailable model responses.

**Expected Deliverables:**
- Automated test suite.
- Test execution results.
- Evidence of successful and unsuccessful scenarios.

**Completion Criteria:**
- Normal test cases pass.
- Negative test cases pass.
- Unauthorized retrieval is blocked.
- Prompt injection attempts are handled safely.
- Invalid model outputs are rejected.
- Persistence is verified.
- Failure handling is demonstrated.

---

### Phase 08 — Documentation and Submission Preparation

**Estimated Duration:** 30 minutes

**Objective:**

Prepare the repository and required submission documents.

**Tasks:**
- Complete README documentation.
- Provide reproducible setup instructions.
- Document application architecture and data flow.
- Provide sample input and output.
- Document environment variables.
- Record known limitations.
- Capture actual execution and testing evidence.
- Prepare the Technical Decision Note PDF.
- Prepare the Execution Evidence PDF.
- Prepare the AI Assistance & Ownership Note.

**Expected Deliverables:**
- Complete working repository.
- README documentation.
- Technical Decision Note (PDF).
- Execution Evidence (PDF).
- AI Assistance & Ownership Note.

**Completion Criteria:**
- The application can be set up and run using the documented instructions.
- Required submission documents are prepared.
- Execution evidence reflects actual application behavior and test results.
- AI assistance and ownership are disclosed accurately.

---

## 12.3 Development Timeline

| Phase | Description | Estimated Time |
|---|---|---:|
| 01 | Project Foundation | 20 min |
| 02 | Synthetic Dataset & Ingestion | 45 min |
| 03 | Obligation Extraction | 70 min |
| 04 | Database Persistence | 25 min |
| 05 | RBAC & Grounded Q&A | 70 min |
| 06 | User Interface | 40 min |
| 07 | Automated Testing | 40 min |
| 08 | Documentation & Submission | 30 min |
| | **Total** | **340 minutes (5h 40m)** |

An additional 20 minutes is reserved as a contingency buffer, bringing the total target to approximately 6 hours.

## 12.4 Development Rules and Constraints

To maintain the development timeline, the following rules apply:

1. No optional features will be implemented before all mandatory requirements are satisfied.
2. The application will use a single LLM provider and a single model for AI-related operations.
3. Document retrieval will use lightweight keyword matching instead of a vector database.
4. Synthetic documents will use plain text or Markdown formats.
5. The frontend will use vanilla HTML, CSS, and JavaScript.
6. Authentication will be represented by predefined demonstration roles, with backend-side role validation.
7. All critical business logic and access control must reside in the backend.
8. AI outputs must be validated before persistence or presentation.
9. Tests will use deterministic fixtures or mocked model responses where appropriate.
10. No claims of production readiness or regulatory compliance certification will be made.

## 12.5 Definition of Done

The project is considered complete when:

- All mandatory functional requirements are implemented.
- The application can run locally.
- The frontend communicates with the backend.
- Data is persisted in SQLite.
- All three demonstration roles enforce the correct access policies.
- Obligations retain traceable source wording and offsets.
- Question-answering responses are grounded in authorized evidence.
- Prompt injection and malformed model outputs are handled safely.
- Automated normal and negative tests are available.
- All four submission deliverables are prepared.
- Known limitations and AI assistance are documented.
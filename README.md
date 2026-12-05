<div align="center">
  <img src="docs/campusassist-banner.svg" alt="CampusAssist AI — Campus Helpdesk" width="100%" />

  <br />

  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img alt="Flask" src="https://img.shields.io/badge/Flask-API-111827?style=for-the-badge&logo=flask&logoColor=white" />
  <img alt="Firebase" src="https://img.shields.io/badge/Firebase-Auth%20%7C%20Firestore%20%7C%20Storage-FFCA28?style=for-the-badge&logo=firebase&logoColor=111827" />
  <img alt="RAG" src="https://img.shields.io/badge/RAG-ChromaDB%20%2B%20Gemini-7C3AED?style=for-the-badge" />

  <p><strong>Grounded campus answers. Cited sources. Human review when evidence is not enough.</strong></p>
</div>

CampusAssist AI helps students find answers to questions about attendance, examinations, fees, and library policies. It retrieves evidence from college documents, generates a cited draft with Google Gemini, checks the draft and policy metadata, and sends uncertain cases to a staff review queue.

The project includes a static student/staff web app, a Flask API, a Firebase-backed data and authentication layer, a persistent Chroma vector store, an A2A-compatible Policy Specialist endpoint, and importable n8n workflow templates.

> **Project status:** The repository includes the application code and n8n workflow templates. Running the full system requires Firebase and Gemini configuration. Import, configure, and activate the n8n workflows in an n8n instance to use that optional integration. The web app currently sends enquiries directly to the Flask API.

## Contents

- [Features](#features)
- [System architecture](#system-architecture)
- [Enquiry lifecycle](#enquiry-lifecycle)
- [RAG architecture](#rag-architecture)
- [A2A Policy Specialist](#a2a-policy-specialist)
- [n8n workflow architecture](#n8n-workflow-architecture)
- [Data and policy safeguards](#data-and-policy-safeguards)
- [Technology](#technology)
- [Repository layout](#repository-layout)
- [Local setup](#local-setup)
- [Staff access](#staff-access)
- [n8n setup](#n8n-setup)
- [Tests](#tests)
- [Security](#security)
- [Roadmap](#roadmap)

## Features

### Student experience

- Email/password and Google sign-in through Firebase Authentication.
- Campus helpdesk questions with a clear final-answer or awaiting-review state.
- Source circular details included with verified answers.
- A safe fallback when the available college documents cannot support an answer.

### Staff experience

- Create and manage campus knowledge entries and PDF attachments.
- Review enquiries that are unsupported, conflicting, unclear, exceptional, or outside the supported categories.
- Approve, edit, or reject a proposed response, with the decision stored in the enquiry history.
- Backend-enforced staff authorization using an email allowlist and Firebase roles.

### AI and workflow capabilities

- Metadata-aware retrieval from a persistent ChromaDB vector store.
- A Policy Specialist exposed through an A2A v0.3 Agent Card and JSON-RPC `message/send` endpoint.
- A separate Response Reviewer component and deterministic checks for evidence, citations, dates, and explicit policy conflicts.
- Importable n8n enquiry-intake and staff-decision callback workflow definitions.

## System architecture

The default browser enquiry flow goes directly to Flask. n8n is an optional integration path. In the current default deployment, the Policy Specialist A2A endpoint is served by the same Flask application; it can be hosted separately by configuring an external Agent Card URL.

```mermaid
flowchart LR
    subgraph Client[Client applications]
        Student[Student web app]
        Staff[Staff review UI]
    end

    Auth[Firebase Authentication]
    API[Flask API<br/>Enquiry orchestration]
    A2A[A2A v0.3 Policy Specialist<br/>Agent Card + JSON-RPC]
    Reviewer[Response Reviewer<br/>policy checks + Gemini review]
    Firestore[(Firestore<br/>entries, enquiries, decisions)]
    Storage[(Firebase Storage<br/>PDF attachments)]
    Chroma[(Persistent ChromaDB<br/>document vectors + metadata)]
    Gemini[Google Gemini<br/>embeddings + chat]
    N8N[n8n instance<br/>optional; configure separately]

    Student -->|Firebase ID token| Auth
    Student -->|HTTPS: question| API
    Staff -->|Firebase ID token| Auth
    Staff -->|queue + decisions| API

    API --> Firestore
    API --> Storage
    API --> Chroma
    Chroma -->|embedding requests| Gemini
    API -->|Agent Card discovery + message/send| A2A
    A2A -->|grounded draft| Gemini
    A2A -->|answer + source IDs| API
    API --> Reviewer
    Reviewer -->|independent check| Gemini
    Reviewer -->|decision| API
    API -->|verified answer or pending review| Student
    API -. optional intake/callback .-> N8N
    N8N -. authenticated backend request .-> API
```

### Component responsibilities

| Component | Responsibility |
| --- | --- |
| Web app | Student sign-in and enquiries; staff knowledge management and review UI |
| Flask API | Authentication checks, enquiry validation, orchestration, entries, and review endpoints |
| Enquiry workflow | Assigns an enquiry ID, classifies the topic, retrieves evidence, calls the specialist, evaluates the result, and persists an outcome |
| Policy Specialist | Uses only supplied college evidence and returns structured answer text, source IDs, and an insufficient-evidence flag |
| Response Reviewer | Checks whether claims and citations are supported and whether the policy evidence requires human review |
| Firestore | Stores entry metadata, enquiries, review status, and staff decision history |
| Firebase Storage | Stores uploaded PDF attachments |
| ChromaDB | Stores persistent embeddings and chunk metadata for semantic retrieval |
| n8n | Optional webhook-based intake and decision-event integration; requires a separately configured n8n instance |

## Enquiry lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant Web as Web app
    participant API as Flask / Enquiry Agent
    participant DB as ChromaDB + Firestore
    participant A2A as Policy Specialist (A2A)
    participant Reviewer as Response Reviewer
    actor Staff

    Student->>Web: Submit campus question
    Web->>API: POST /api/enquiries + Firebase ID token
    API->>API: Validate question, assign ID, classify topic
    API->>DB: Retrieve evidence and check enquiry ID
    DB-->>API: Chunks, circular metadata, prior record if any
    API->>A2A: Discover Agent Card, then message/send
    A2A-->>API: Draft answer, source IDs, evidence flag
    API->>Reviewer: Draft + question + retrieved evidence
    Reviewer-->>API: approved / needs_staff_review / conflict_detected
    alt Evidence and checks support a final answer
        API->>DB: Save verified answer, sources, and status
        API-->>Web: Final answer + source details
        Web-->>Student: Show answer and sources
    else Missing, conflicting, unclear, or exceptional case
        API->>DB: Save evidence, reasons, and pending status
        API-->>Web: Awaiting staff review
        Web-->>Student: Show pending status
        Staff->>Web: Review evidence and reasons
        Web->>API: Approve, edit, or reject
        API->>DB: Save outcome and decision history
        API-->>Web: Final staff decision
        Web-->>Student: Show staff response
    end
```

Primary web endpoints include `POST /api/enquiries`, `GET /api/staff/enquiries/pending`, and `POST /api/staff/enquiries/<enquiry_id>/decision`. The optional n8n workflow uses `POST /api/internal/enquiries` with `X-Backend-API-Key` authentication.

## RAG architecture

RAG grounds answers in the college’s own knowledge base. It does not search the open internet. The embedding and chat requests use Google Gemini; document chunks and metadata are persisted locally in ChromaDB by default.

```mermaid
flowchart TB
    subgraph Ingestion[Knowledge ingestion]
        Admin[Authorized staff]
        Entry[Knowledge entry + PDF]
        Extract[Extract text]
        Chunk[Split into chunks<br/>800 chars; 100 overlap]
        Metadata[Attach metadata<br/>entry ID, category, circular, dates, department]
        Embed[Gemini embedding model]
        Vectors[(Persistent ChromaDB)]
        Admin --> Entry --> Extract --> Chunk --> Metadata --> Embed --> Vectors
    end

    subgraph Query[Question answering]
        Question[Student question]
        Search[Semantic similarity search<br/>retrieve up to 8; max 2 per entry]
        Evidence[Evidence package<br/>chunk text + source metadata]
        Specialist[Policy Specialist via A2A]
        Review[Policy checks + Response Reviewer]
        Decision{Supported?}
        Answer[Answer with source references]
        Queue[Firestore staff review queue]
        Question --> Search
        Vectors --> Search
        Search --> Evidence --> Specialist --> Review --> Decision
        Decision -->|Yes| Answer
        Decision -->|No or uncertain| Queue
    end
```

### Ingestion and evidence metadata

Entry text is combined with extracted attachment text, split into overlapping chunks, and embedded. Each vector chunk carries metadata such as:

`entry_id`, `chunk_id`, `title`, `category`, `circular_number`, `issued_at`, `effective_from`, `effective_to`, `department`, `source_file_name`, `supersedes_entry_id`, `policy_key`, and `policy_value`.

Older entries without all metadata remain usable; unavailable fields are treated as unknown. The local vector store is generated at runtime and is excluded from Git.

### Answer checks

The system checks that retrieved evidence exists, the specialist returned cited source IDs that match retrieved entries, and policy metadata does not indicate a known conflict or unclear validity. The Response Reviewer independently evaluates the draft against the evidence. If a check fails or the reviewer cannot complete, the enquiry is held for staff review. These checks reduce unsupported answers but do not replace staff judgment for consequential decisions.

## A2A Policy Specialist

The Flask application serves `GET /.well-known/agent-card.json` and `POST /a2a`. The card advertises the Policy Specialist, protocol version `0.3.0`, JSON-RPC transport, endpoint, and skill. The Enquiry workflow discovers the card and sends an A2A `message/send` request with the question and retrieved evidence. The specialist returns a completed task containing structured JSON in an artifact.

By default, card discovery points to the local Flask service. For a separately hosted specialist, set `A2A_AGENT_CARD_URL`. Set `PUBLIC_BASE_URL` when the Agent Card should advertise a public backend origin.

## n8n workflow architecture

The repository provides two importable workflow JSON files. They are templates, not a connection to a live n8n account. The browser UI currently calls Flask directly; using n8n for intake is an optional route.

```mermaid
flowchart LR
    Caller[External caller or integration]
    Hook[Enquiry webhook<br/>POST /webhook/campus-enquiry]
    Validate[Validate question<br/>preserve/create enquiry ID]
    Backend[Flask internal endpoint<br/>X-Backend-API-Key]
    Agents[Retrieval + A2A + review]
    DB[(Firestore<br/>durable enquiry + decision record)]
    Route{Backend status}
    ReturnOK[Return verified answer<br/>HTTP 200]
    ReturnPending[Return awaiting review<br/>HTTP 202]
    Staff[Staff review UI]
    Callback[Optional staff decision webhook]
    Ack[Validate and acknowledge event]

    Caller --> Hook --> Validate --> Backend --> Agents --> DB --> Route
    Route -->|approved| ReturnOK
    Route -->|pending_staff_review| ReturnPending
    Staff -->|approve / edit / reject| DB
    DB -. configured callback .-> Callback --> Ack
```

### Workflow assets

| File | Current template behavior |
| --- | --- |
| [`n8n/campus-enquiry.json`](n8n/campus-enquiry.json) | Webhook intake, question validation, enquiry ID handling, authenticated backend call, and approved-versus-pending HTTP response |
| [`n8n/campus-staff-outcome-log.json`](n8n/campus-staff-outcome-log.json) | Authenticated staff-decision webhook, event field validation, and acknowledgement |

The staff callback template currently validates and acknowledges the event; it does not write a separate durable n8n log. Firestore stores the enquiry and decision history. To meet a deployment requirement for n8n-side outcome logging, add and verify a persistent logging node or external logging destination in the n8n workflow.

## Data and policy safeguards

- Questions must contain 4–2000 characters. Enquiry IDs are validated and reused safely for idempotent retries.
- Topic classification covers attendance, examinations, fees, library, and other. Out-of-scope topics are sent to staff rather than answered as campus policy.
- Explicit incompatible policy values, supersession metadata, and date/effective-period uncertainty can trigger staff review. A newer issue date alone is not treated as proof that an older circular is superseded.
- Staff decisions record the acting staff identity, comments, response, and timestamp in Firestore.
- Public role selection cannot grant staff privileges. Protected staff APIs verify Firebase identity, role, and the configured email allowlist.

## Technology

| Layer | Technologies |
| --- | --- |
| Frontend | HTML, CSS, JavaScript, Bootstrap 5 |
| API | Python 3.11, Flask, Flask-CORS |
| Authentication and storage | Firebase Authentication, Firebase Admin SDK, Firestore, Firebase Storage |
| Retrieval | LangChain, Gemini embeddings, ChromaDB, pypdf/unstructured |
| Language model | Google Gemini through LangChain |
| Agent communication | A2A v0.3, JSON-RPC |
| Automation | n8n workflow exports (optional; separately hosted) |
| Deployment configuration | Firebase Hosting configuration and Cloud Run-compatible Docker backend |

## Repository layout

```text
backend/
  app/api/          Entry management endpoints
  app/auth/         Firebase auth and staff authorization
  app/rag/          Document ingestion, retrieval, vector store
  app/workflow/     Enquiry orchestration, A2A, policy checks, reviewer
  Dockerfile        Backend container configuration
  run.py            Flask development entry point
frontend/
  pages/            Student and staff HTML pages
  js/               Firebase client and page behavior
  css/              Page styles
n8n/                Importable n8n workflow templates
tests/              Focused backend unit tests
```

## Local setup

### Prerequisites

- Python 3.11
- A Firebase project with Authentication, Firestore, and Storage enabled
- A Gemini API key
- Campus entries or PDFs to populate the knowledge base

### 1. Install backend dependencies

From the repository root, run in PowerShell:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Configure environment

Edit `backend/.env`. For local Firebase Admin access, set `GOOGLE_APPLICATION_CREDENTIALS` to a service-account JSON file stored outside source control, or use another supported Google Cloud credential source. Set `GOOGLE_CLOUD_PROJECT`, `FIREBASE_STORAGE_BUCKET`, `GOOGLE_API_KEY`, and `STAFF_EMAILS`. Configure the n8n secrets only if using the optional workflows. The committed `.env.example` contains placeholders only.

### 3. Start the backend

From the `backend` directory:

```powershell
python run.py
```

The Flask server listens on port `8080` by default. Visit `http://127.0.0.1:8080/.well-known/agent-card.json` to inspect the local Agent Card.

### 4. Serve the frontend

Serve the `frontend` folder with a local static web server. Point `frontend/js/config.js` at the backend URL and configure the Firebase web app settings in `frontend/js/firebase.js`. Restrict the Firebase browser API key and configure authorized domains in Firebase/Google Cloud.

### 5. Add knowledge entries

Sign in with an allowlisted staff account, create entries, and attach policy documents. The ingestion path extracts text, attaches metadata, generates embeddings, and persists chunks to ChromaDB. The vector database is local runtime data; it is not included in the repository.

## Staff access

Set `STAFF_EMAILS` to comma-separated trusted staff email addresses before staff users sign in. Public registration only permits student roles. The backend checks the Firebase role and configured allowlist on protected routes. Authorized staff can use `frontend/pages/reviews.html` to resolve pending cases.

## n8n setup

1. Import `n8n/campus-enquiry.json` into your n8n instance.
2. Set `CAMPUSASSIST_BACKEND_URL` to the backend origin.
3. Create a Header Auth credential with header `X-Backend-API-Key` and the same random value as backend `N8N_BACKEND_API_KEY`; select it on the imported HTTP Request node.
4. Protect the public webhook using your n8n deployment's access controls, then activate the workflow.
5. To receive staff decision callbacks, import `n8n/campus-staff-outcome-log.json`, configure its Header Auth credential with `X-CampusAssist-Webhook-Key`, and set backend `N8N_DECISION_WEBHOOK_URL` and `N8N_DECISION_WEBHOOK_SECRET` to matching values.
6. Add a durable n8n logging destination if n8n itself must retain outcome events. Firestore remains the application's authoritative enquiry and review history.

Credential IDs in the workflow exports are placeholders. Never place real secrets in an exported workflow or commit them to Git.

## Tests

With backend dependencies installed, run the focused test suite from the repository root:

```powershell
python -m unittest discover -s tests -v
```

The tests cover policy routing and checks, A2A request behavior, and staff authorization. Live Gemini, Firebase, and hosted n8n behavior requires configured services and credentials.

## Security

- Never commit `.env`, Firebase service-account JSON, API secrets, or webhook keys.
- The Firebase browser configuration is client-side configuration, not an admin credential. Restrict its API key and authorized domains.
- Use explicit frontend origins, strong random backend-to-n8n secrets, and protected webhooks in deployed environments.
- Review Firebase Security Rules and staff allowlists before deployment.
- Treat uploaded documents as untrusted source material and review policy responses for consequential decisions.

## Roadmap

- Deploy and verify the frontend, backend, and Firebase services in the target environment.
- Import and activate the n8n workflows, then add and verify durable n8n-side outcome logging.
- Run end-to-end acceptance scenarios using real college circulars and staff accounts.
- Add monitoring and deployment automation.
- Improve the staff knowledge-maintenance experience, mobile layouts, and accessibility.

---

Made for a more reliable campus helpdesk—grounded in college documents and backed by human review when the evidence is not enough.

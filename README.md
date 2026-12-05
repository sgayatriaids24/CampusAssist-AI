# CampusAssist AI — Campus Helpdesk

CampusAssist AI is a student helpdesk for asking questions about college policies and services. It combines a web interface, a Flask API, retrieval-augmented generation (RAG), and a staff review queue for questions that cannot be verified from the available college documents.

## Assignment completion checklist

This section defines the finished project you are working toward. Use it as the build checklist; checked items are present in the repository, while unchecked items still need implementation or service setup.

### Enquiry and agent flow

- [x] Accept and validate student enquiries, assign an enquiry ID, and classify attendance, examinations, fees, library, or other topics.
- [x] Retrieve college evidence from ChromaDB while retaining entry IDs and circular metadata.
- [x] Expose a Policy Specialist Agent Card and call the specialist through A2A v0.3 JSON-RPC.
- [x] Have the specialist return a structured draft, cited source IDs, and an insufficient-evidence result.
- [x] Run policy checks and a separate Response Reviewer component over the draft and retrieved evidence.
- [x] Route unsupported, conflicting, unclear, or out-of-scope cases to staff review instead of presenting them as verified answers.
- [x] Show source information and distinguish a completed answer from an enquiry awaiting staff review.

### Staff review and security

- [x] Persist enquiries, evidence, review reasons, status, and staff decision history in Firestore.
- [x] Provide a staff queue with approve, edit, and reject actions.
- [x] Enforce staff authorization in backend routes using a configured staff allowlist; public role selection cannot grant staff access.
- [ ] Exercise the approval flow against the configured Firebase project with real staff accounts.

### n8n integration

- [x] Include an importable n8n enquiry workflow template with validation, enquiry ID handling, backend call, and final-versus-pending response paths.
- [x] Include an importable staff-decision callback template and document the backend authentication settings.
- [ ] Import, configure, and activate the workflows in an n8n instance.
- [ ] Add durable n8n outcome logging for the initial enquiry and later staff decision, then verify both events end to end. Firestore currently remains the durable application record; the callback template only validates and acknowledges the event.
- [ ] Verify webhook authentication and access controls on the deployed n8n instance.

### Live services and release

- [ ] Configure Firebase Authentication, Firestore, and Storage for the target project and verify the app with its credentials.
- [ ] Configure Gemini credentials and verify embeddings, retrieval, specialist responses, and reviewer calls with live service access.
- [ ] Deploy and verify the frontend and backend in the intended Firebase/Google Cloud environments.
- [ ] Run the full acceptance flow with normal, unsupported, insufficient-evidence, conflicting-policy, and staff-reviewed enquiries.

## What it does

- Students can create accounts and sign in with email/password or Google through Firebase Authentication.
- Staff can manage campus knowledge entries and attached PDFs. Entries are indexed in a persistent ChromaDB vector store for retrieval.
- For helpdesk enquiries, the backend retrieves relevant evidence, asks a Gemini-powered Policy Specialist for a cited draft, and runs policy and response checks. Questions with missing evidence, uncertain answers, conflicts, or topics outside the supported policy categories are sent for staff review.
- Authorized staff can review pending enquiries, edit or approve a response, or reject it. Enquiries and decision history are stored in Firestore.
- The backend exposes an A2A v0.3 JSON-RPC Agent Card and `message/send` endpoint for the Policy Specialist. In the default setup, the specialist endpoint is served by the same Flask application.

## Project status

The repository contains the application code and configuration for local development and deployment. Firebase, Gemini, and hosted n8n integrations require project credentials and service configuration. The repository alone does not establish that a cloud deployment or n8n instance is currently running.

| Area | In this repository | Setup needed to use it |
| --- | --- | --- |
| Web app and Flask API | Student and staff pages, auth flows, entries, enquiries, and review endpoints | Run the frontend and backend; configure service URLs |
| Firebase | Firebase client initialization, Admin SDK integration, Hosting config | Configure Authentication, Firestore, Storage, and local or hosted credentials |
| AI and retrieval | Gemini chat/embeddings and persistent ChromaDB code | Add a Gemini API key and ingest campus knowledge documents |
| A2A Policy Specialist | Agent Card, JSON-RPC endpoint, and client call | Configure a public base URL only when advertising a hosted endpoint |
| n8n | Importable enquiry and staff-decision workflow JSON files in `n8n/` | Import into an n8n instance, add credentials and URLs, then activate |
| Cloud hosting | Firebase Hosting config and a Cloud Run backend URL in frontend config | Deploy and verify the services in the relevant Google Cloud/Firebase project |

The website currently submits enquiries directly to the Flask backend. The n8n workflows are optional integration templates for an n8n-based intake or decision-event callback; importing the JSON files does not itself create or activate a hosted workflow.

## How an enquiry is handled

1. The web client sends an authenticated enquiry to `POST /api/enquiries`. The optional n8n intake workflow sends to `POST /api/internal/enquiries` using a backend API key.
2. The backend assigns an enquiry ID, classifies the topic, and retrieves evidence from ChromaDB. Retrieved evidence includes entry IDs and circular metadata.
3. The backend discovers the Policy Specialist through `/.well-known/agent-card.json` and sends an A2A v0.3 `message/send` JSON-RPC request. The specialist is instructed to answer only from the supplied evidence and return source IDs.
4. Policy checks look for missing evidence, invalid or unclear dates, explicit incompatible policy values, and superseded entries. The Response Reviewer checks the draft and citations. Uncertain cases are held for staff review.
5. Firestore stores the enquiry, evidence, status, and decision history. Authorized staff can resolve pending enquiries through the review page. If configured, a staff decision can also be sent to an n8n webhook.

The policy checks are conservative safeguards; they do not guarantee that every answer is correct. Staff should review the source documents and final response for consequential policy decisions.

## Technology

- **Frontend:** HTML, CSS, JavaScript, Bootstrap 5
- **Backend:** Python 3.11, Flask, Flask-CORS
- **Authentication and data:** Firebase Authentication, Firebase Admin SDK, Firestore, Firebase Storage
- **AI and retrieval:** Google Gemini via LangChain, ChromaDB, PDF parsing with pypdf/unstructured
- **Workflow integration:** A2A v0.3 JSON-RPC; optional n8n workflow exports
- **Hosting configuration:** Firebase Hosting; Cloud Run-compatible backend container

## Run locally

### Requirements

- Python 3.11
- A Firebase project with Authentication, Firestore, and Storage configured
- A Gemini API key
- College knowledge entries or PDFs to populate the retrieval store

### Backend

From the repository root, create and activate a virtual environment, then install the backend packages:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` for your environment. For local Firebase Admin access, create a service-account key in the Firebase/Google Cloud console and point `GOOGLE_APPLICATION_CREDENTIALS` to its local path. Set `GOOGLE_CLOUD_PROJECT`, `FIREBASE_STORAGE_BUCKET`, `GOOGLE_API_KEY`, and `STAFF_EMAILS` as appropriate. Keep the service-account JSON and `.env` private; never commit or post them.

Start the backend from the `backend` directory:

```powershell
python run.py
```

The backend listens on port `8080` by default. Check `GET http://127.0.0.1:8080/.well-known/agent-card.json` to confirm that the Flask service is responding and the A2A card is available.

### Frontend

Serve the `frontend` directory with a local static web server. Configure `frontend/js/config.js` with the backend URL you are using and configure the Firebase web app settings in `frontend/js/firebase.js`. Firebase web configuration is client-side configuration, but Firebase API key restrictions and Authentication authorized domains should still be set in the Firebase/Google Cloud console.

## Configure staff access

Set `STAFF_EMAILS` to a comma-separated allowlist of trusted staff email addresses before they sign in. Public registration only supports the student role; staff API access also checks the backend allowlist. Staff can open `frontend/pages/reviews.html` to view and resolve pending enquiries.

## Optional n8n workflows

Two workflow exports are provided:

- `n8n/campus-enquiry.json` — receives an enquiry, validates the question, calls the backend, and returns an approved or pending result.
- `n8n/campus-staff-outcome-log.json` — receives a staff-decision callback and validates/acknowledges the event. The durable enquiry and decision record remains in Firestore.

To use them, import each JSON file into your n8n instance, configure the Header Auth credentials and backend environment variables described in `backend/.env.example`, select the credentials on the imported nodes, and activate the workflow. Configure the backend callback URL and matching secret if staff-decision callbacks are needed. The workflow exports contain placeholder credential references; they do not include live credentials or a connection to an n8n account. Protect any public webhook with your n8n deployment's authentication and ingress controls.

## Tests

The repository includes focused Python unit tests. With backend dependencies installed, run them from the repository root:

```powershell
python -m unittest discover -s tests -v
```

These tests cover policy routing/checks, A2A request behavior, and staff authorization. Live Gemini, Firebase, and hosted n8n integrations require their configured services and credentials.

## Repository layout

```text
backend/    Flask API, authentication, RAG, A2A, enquiry and review workflows
frontend/   Student and staff web pages, styles, and browser JavaScript
n8n/        Importable n8n workflow templates
tests/      Focused backend unit tests
```

## Planned improvements

- Deploy and verify the backend and frontend in a configured Firebase/Google Cloud project.
- Import, configure, and exercise the n8n workflows in a hosted n8n instance.
- Add operational monitoring and deployment automation.
- Expand policy metadata and improve staff tools for maintaining circulars and knowledge entries.
- Improve mobile layouts and accessibility.

## Security notes

- Never commit Firebase service-account JSON files, `.env` files, API secrets, or webhook keys.
- The frontend Firebase configuration is visible to browsers by design; restrict its API key and configure authorized domains.
- Use explicit allowed frontend origins and a strong random backend/n8n secret for deployed environments.
- Review Firebase Security Rules, staff allowlists, and webhook access controls before deployment.

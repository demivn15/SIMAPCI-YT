# SIMAPCI-YT — Scientific Production Management System (ECMC · Yachay Tech)

SIMAPCI-YT manages the scientific production of the School of Mathematical and Computational Sciences (ECMC) at Yachay Tech: professors sign in with their institutional account, register publications and research projects, and the school can browse and measure that production. The project is developed with Scrum; backlog and sprints live in Jira (project key `PGPCECMC`), and branches and commits are linked to Jira through the task key (for example `feature/PGPCECMC-33-doi-orcid-adapter`).

The repository is split by branch:

| Branch | What it holds | Status |
| :--- | :--- | :--- |
| `main` | **Institutional Professor Portal**, the system under development: FastAPI backend (`app/`) + React SPA (`frontend/`) with LDAP login, JWT session, professor accounts, product registration with DOI autocomplete and PDF extraction, ORCID import, council review and notifications | Sprint 1 closed · Sprint 2 in progress |
| `prototype` | **RED PAPERS prototype**: static React + TypeScript portal used to validate the UX (public catalog by school, dashboards, researcher directory, traceability matrix), with its own README and docs | Published on GitHub Pages |

This README describes the Institutional Professor Portal.

---

## Institutional Professor Portal — Authentication & Authorization System

A secure, scalable, role-based authentication and authorization web application designed for institutional portals. The system authenticates users against an institutional LDAP server, verifies role membership (restricting access to professors), and manages session state via secure, stateless JWT tokens delivered in `HttpOnly` cookies. On top of that, it stores each professor's profile in a relational database and lets professors register scientific products with metadata autocompleted from external services.

---

## Architecture Overview

```
                                      ┌──────────────────────┐   ┌──────────────────────────────┐
                                      │  Institutional LDAP  │   │  External metadata services  │
                                      │  / Active Directory  │   │  Crossref → OpenAlex, ORCID  │
                                      └──────────▲───────────┘   └──────────────▲───────────────┘
                  1-2. Search, bind,             │                              │  6. DOI / ORCID lookup
                       group check               │                              │     (5 s timeout, fallback)
┌─────────────────────────┐          ┌───────────┴──────────────────────────────┴───────┐
│     React Frontend      │HTTP/JSON │                 FastAPI Backend                  │
│  (Vite, Tailwind CSS,   │◄────────►│  (PyJWT, ldap3, Pydantic, SQLAlchemy, httpx,     │
│ TanStack Query, Axios)  │ HttpOnly │   Dependency Injection)                          │
└─────────────────────────┘  Cookie  └─────────────────────────┬────────────────────────┘
                                                               │ 5. Account provisioning
                                                     ┌─────────▼───────────┐
                                                     │  MySQL 8 (Alembic)  │
                                                     │  users · products   │
                                                     └─────────────────────┘
```

1. **Authentication Flow (Two-Step LDAP Bind):**
   * **Step 1 (Directory Search):** The backend uses a dedicated service account (`LDAP_BIND_DN`) to locate the target user by `uid` or `sAMAccountName` and retrieve user metadata and `memberOf` attributes.
   * **Step 2 (User Authentication):** The backend attempts an LDAP bind using the user’s full Distinguished Name (DN) and submitted password.
2. **Authorization (Role-Based Access Control - RBAC):**
   * Upon successful credential bind, the backend checks group membership against `LDAP_PROFESSOR_GROUP_CN` (either via the `memberOf` attribute or explicit group container lookup).
   * Dean profile: members of the optional `LDAP_DEAN_GROUP_CN` group sign in with role `dean`. The dean keeps every professor function and is the only role that sees «Comparar docentes». In the mock directory, `LDAP_DEAN_GROUP_CN=ship_crew` lets `fry` / `fry` sign in as dean.
   * Institutional domain: with `LDAP_ALLOWED_EMAIL_DOMAIN` set (production: `yachaytech.edu.ec`), an email from another domain is rejected even if the directory returns it (CA02, PR-HU01-01 CP-05). Leave it empty with the test directory, whose emails are `@planetexpress.com`.
3. **Session Management (Stateless JWT in HttpOnly Cookies):**
   * Once authenticated and authorized, the backend issues an `HS256`-signed JWT token containing user identity details and role assertions.
   * The token is returned in a secure `HttpOnly`, `SameSite=Lax` cookie to prevent Cross-Site Scripting (XSS) and mitigate Cross-Site Request Forgery (CSRF).
4. **Frontend Session Hydration:**
   * On page load or refresh, the React client executes a `/auth/me` health query. If valid, user state is hydrated; if invalid (401), the frontend safely redirects to the login view.
5. **Account Provisioning (HU01 · PGPCECMC-20, 21):**
   * There is no separate sign-up form: the professor account is created in the database on the **first successful login**, with the identity returned by LDAP. Later logins reuse and synchronize the same account.
   * Email and username are normalized to lowercase, so duplicates are rejected (`409`). The table has **no password column**: credentials never leave the directory.
   * The login response includes `account_created: true` on the first access so the UI can confirm the registration.
6. **Product Autocomplete (HU03 · PGPCECMC-32, 33):**
   * The product form asks the backend for metadata by DOI. The backend queries Crossref first and falls back to OpenAlex; ORCID lists a profile's public works.
   * Any timeout or provider error is translated into `503` ("service unavailable") and a missing DOI into `404`, so the form can tell the professor what happened and keep what was already typed.
7. **Product Registration (HU03, HU07 · PGPCECMC-34, 35, 36, 60, 63):**
   * `POST /api/v1/products` saves the product for the signed-in professor with the initial status «cargado».
   * The DOI is normalized before saving; a DOI or project code that already exists returns `409`, so the same work is not registered twice.
   * **Existence check in the registration flow (PGPCECMC-63):** when the professor confirms the registration, the form calls `GET /api/v1/products/exists` first (CA19). On a match it does not save and says which identifier matched, noting when the existing product is already verified and public (CA20, RU-08). Without a DOI or project code there is nothing to check (RU-06), so the product is saved and the confirmation says existence could not be verified (CA21) — the same notice appears when the check service itself does not answer, because `POST /products` still rejects a duplicate with `409`.
8. **Document Upload and Extraction (HU04 · PGPCECMC-42, 43, 91):**
   * `POST /api/v1/integrations/upload` checks type, size (max 25 MB) and content (magic bytes), computes a SHA-256 integrity hash and extracts title, authors, year and abstract with `pdfplumber` to prefill the form.
   * **Unrecognized format (PGPCECMC-91):** PDF is the only format the system can read, so anything else is rejected with `400`; a file that carries the `%PDF` header but cannot be parsed (damaged, truncated or password-protected) is also rejected with `400` and a clear message instead of an internal error.
   * **Prefill in the registration form (PGPCECMC-45):** the extracted fields prefill the HU03 form according to the chosen product type — a publication takes the venue, a project takes the institutional code — and each one is tagged «Precargado». The research line is a closed catalogue, so it is only selected when the extracted text matches an official ECMC line. Everything stays editable and nothing is saved until the professor reviews it and presses «Guardar producto» (CA10, CA12).
   * **Partial extraction (PGPCECMC-91):** reading a PDF and identifying only some fields is not a failure. The response carries an `extraction` report (`status`: `completa` / `parcial` / `vacia`, plus `fields_found`, `fields_missing` and a message), so the form prefills what was identified, leaves the rest editable and tells the professor what is left to complete. A scanned PDF with no text is reported as `vacia`, still with `200`.
9. **ORCID Import and Council Review (HU12 · PGPCECMC-97):**
   * `POST /api/v1/products/orcid-import` saves a professor's ORCID works with source `orcid`, skipping works whose DOI or ORCID id is already stored.
   * Council members (role `reviewer`) list pending products and approve («verificado») or reject («rechazado», with a reason) them; the decision, the reviewer and the date are stored.
   * **Consolidated catalogue (PGPCECMC-97):** approving is what makes a product readable. `GET /api/v1/products/catalog` returns the verified production — the publications the council approved (CA36) and the works imported from ORCID, which arrive verified (CA34) — newest first and paginated. It supports the HU06 filters `q`, `type`, `owner_id`, `year_from`, `year_to` and `research_line`, applying them before counting and pagination. `GET /api/v1/products/catalog/professors` returns only the id and name of professors with published products for the filter options. `GET /api/v1/products/catalog/{id}` returns one product and answers `404` for anything not verified, so a pending or rejected product cannot be read even knowing its id (RU-08). Product responses carry the work and not the review record: no owner, reviewer, review date or rejection reason. `app/services/catalog_service.py` holds the single definition of «catalogue» (status «verificado»).
   * **Filtered download (HU11 · PGPCECMC-88, 89):** `GET /api/v1/products/catalog/export?format=csv|xlsx|pdf` returns the same verified production as `/catalog`, with the same HU06 filters, following the team contract in `docs/hu11-contrato-exportacion.md`. It is **public** and **not** paginated — the download is the whole filtered view, not just the visible page (CA16) — reusing the shared filtered query `catalog_export_rows` (PGPCECMC-84). The rows are capped at `MAX_EXPORT_ROWS` (10 000): going over raises `CatalogExportTooLarge`, which the route turns into `413` instead of truncating in silence (T-HU11-06). An empty result is `204` (no body, not `404`), so the SPA can tell it apart from a route that does not exist. `format` is required (`422` otherwise) and all three are generated in `app/services/catalog_export.py` (`render_export`): **CSV** (UTF-8 with BOM so Excel reads the accents; T-HU11-03), **Excel `.xlsx`** (`openpyxl`, integers kept as numbers; T-HU11-04) and **PDF** (`fpdf2`, a landscape table with the title, date and applied filters so it explains itself; T-HU11-05), each with the filename `simapci-produccion-AAAAMMDD.<ext>`. On the SPA, the `/produccion` page has a `CatalogDownload` control (format selector + «Descargar», PGPCECMC-83) that reuses the active filters and maps each code to a message (T-HU11-07).
   * Each decision reaches the author through HU08: approval and rejection (with its reason) show up in the professor's own notification query.
   * **Consolidation rules validated in T-HU12-05 (PGPCECMC-98):** a work repeated inside a *single* ORCID request is imported once and the rest of the batch is still saved; the ORCID put-code is unique per professor (each profile numbers its own works) while the DOI and the project code are unique for the whole School, in any state — a rejected publication keeps its DOI reserved, because the record is kept for follow-up; imported works never enter the review queue, since they arrive verified; and reviewing requires an **active** council account, not just a valid session.
10. **Notifications (HU08 · PGPCECMC-93):**
    * Each status change creates a notification for the product **owner** in the `notifications` table.
    * **Query (PGPCECMC-69):** `GET /api/v1/notifications` returns the signed-in professor's own notifications, newest first, paginated, with the count of unread ones. The owner comes from the session token and never from a request parameter, so there is no way to ask for another professor's notifications; someone else's notification id answers `404`, not `403`, so the response cannot be used to find out what others received. `PATCH /api/v1/notifications/{id}/read` marks one as read so the counter goes down.
    * **Screen (PGPCECMC-&lt;n&gt;):** `/notificaciones` (professor and dean, session required) lists the professor's own notifications over this API — unread counter (CA24), «Todas / Solo sin leer» filter, «Marcar como leída» per item (the counter goes down) and pagination, with loading, error-and-retry and empty states. The tab lives under «Mi panel» in the portal (`frontend/src/pages/NotificationsPage.jsx`, `frontend/src/services/notificationService.js`; tests in `NotificationsPage.test.jsx`).
    * `app/services/notification_service.py` holds the templates for the four events — `cargado` (CA22), `verificado` and `rechazado` with its reason (CA23), and `importado` for works that arrive verified from ORCID without passing through the council — and the uniqueness control: the same event on the same product never produces two notifications, whatever path changed the state (CA24).

---

## Tech Stack

### Backend
* **Framework:** [FastAPI](https://fastapi.tiangolo.com/) (Python 3.10+; CI runs 3.13)
* **LDAP Integration:** [`ldap3`](https://pypi.org/project/ldap3/)
* **Security & Tokens:** [`PyJWT`](https://pyjwt.readthedocs.io/)
* **Database:** MySQL 8 with [SQLAlchemy 2](https://www.sqlalchemy.org/), [Alembic](https://alembic.sqlalchemy.org/) migrations and `PyMySQL`
* **External APIs:** [`httpx`](https://www.python-httpx.org/) clients for Crossref, OpenAlex and ORCID
* **Documents:** [`pdfplumber`](https://github.com/jsvine/pdfplumber) to extract fields from uploaded PDFs; [`openpyxl`](https://openpyxl.readthedocs.io/) and [`fpdf2`](https://py-pdf.github.io/fpdf2/) to generate the HU11 Excel and PDF downloads
* **Settings Management:** [`pydantic-settings`](https://docs.pydantic.dev/)
* **ASGI Server:** `uvicorn`

### Frontend
* **Core & Build Tool:** [React 19](https://react.dev/) + [Vite](https://vitejs.dev/)
* **Styling:** [Tailwind CSS 4](https://tailwindcss.com/) and `src/styles/portal.css`, which reproduces the look of the prototype (ECMC colors, Bricolage Grotesque and Source Sans 3 fonts)
* **Icons:** [`lucide-react`](https://lucide.dev/)
* **State Management & Data Fetching:** [TanStack Query (React Query v5)](https://tanstack.com/query/latest)
* **Routing:** [React Router v7](https://reactrouter.com/)
* **HTTP Client:** [Axios](https://axios-http.com/)

### Quality
* **Backend:** `pytest` and `ruff` (run by GitHub Actions on every push and pull request to `main`)
* **Frontend:** [Vitest](https://vitest.dev/) + [Testing Library](https://testing-library.com/) and ESLint (run locally; CI does not run the frontend yet)

---

## Key Security Implementation Features

* **HttpOnly & SameSite Cookies:** Eliminates JavaScript access to tokens, making session hijacking via XSS impossible.
* **Strict CORS Policy:** Configured via FastAPI middleware with `allow_credentials=True` restricted to explicitly whitelisted origin domains.
* **Non-Enumeration Auth Response:** Credentials and authorization errors return generic 401 responses to prevent account harvest attacks.
* **Connection Fail-Fast:** LDAP connections enforce a 5-second connection timeout, returning clean `503 Service Unavailable` responses during directory server downtime.
* **No Stored Passwords:** The `users` table keeps only the institutional profile; authentication is always delegated to LDAP.
* **Closed Integration Proxy:** The DOI/ORCID endpoints require a professor session, so the API cannot be used as an open proxy to external services. The file upload endpoint does not check the session yet (see [Known issues](#known-issues)).

---

## Directory Structure

```
.
├── .env.example                 # Template for the local .env (LDAP, database, integrations, CORS)
├── docker-compose.yml           # Local mock OpenLDAP + MySQL 8
├── alembic.ini                  # Alembic configuration (URL taken from DATABASE_URL)
├── requirements.txt             # Backend + test dependencies
├── pytest.ini / ruff.toml       # Test and lint configuration
├── render.yaml                  # Render blueprint for the API (not deployed yet)
├── TESTS.md                     # Manual QA walkthrough against the mock LDAP
├── .github/workflows/
│   └── ci.yml                   # Backend CI: ruff + pytest
├── app/                         # FastAPI Backend Application
│   ├── main.py                  # FastAPI initialization, CORS and routers
│   ├── api/
│   │   ├── deps.py              # Security dependencies (get_current_user, require_roles, get_current_professor)
│   │   └── v1/
│   │       ├── auth.py          # Auth endpoints (/login, /me, /logout, /refresh) + account provisioning
│   │       ├── registration.py  # Registration form validation (/auth/register)
│   │       ├── integrations.py  # DOI and ORCID lookup, document upload and extraction
│   │       ├── notifications.py # The professor's own notifications (query and mark as read)
│   │       ├── products.py      # Product registration, ORCID import, council review and the public catalogue
│   │       └── professor.py     # Example private route (/professor/dashboard)
│   ├── core/
│   │   ├── config.py            # Pydantic environment configuration
│   │   └── security.py          # JWT creation, decoding, and validation
│   ├── db/
│   │   ├── base.py              # SQLAlchemy declarative base
│   │   └── session.py           # Engine and per-request session (get_db)
│   ├── models/
│   │   ├── user.py              # User model (professor / reviewer)
│   │   ├── product.py           # Product model (publication / project, status, review data)
│   │   └── notification.py      # Notification model (one per status change)
│   ├── schemas/
│   │   ├── product.py           # Product, ORCID import and review payloads
│   │   ├── catalog.py           # Consolidated catalogue payloads (no owner, no review record)
│   │   ├── notification.py      # Notification query payloads
│   │   └── registration.py      # Registration form payload
│   ├── services/
│   │   ├── ldap_service.py      # LDAP authentication and RBAC logic
│   │   ├── user_service.py      # Account creation on first login, duplicate control
│   │   ├── user_store.py        # In-memory store for /auth/register (not persistent)
│   │   ├── doi_lookup_service.py  # Crossref → OpenAlex fallback rules
│   │   ├── product_service.py   # Saving, duplicate control, ORCID import and review rules
│   │   ├── catalog_service.py   # The single definition of the consolidated catalogue (verified products)
│   │   └── notification_service.py  # Creates and queries the owner's notifications
│   ├── integrations/
│   │   ├── base.py              # HTTP client, timeouts, error translation
│   │   ├── crossref.py          # Crossref adapter
│   │   ├── openalex.py          # OpenAlex adapter
│   │   └── orcid.py             # ORCID works adapter
│   └── utils/
│       ├── identifiers.py       # DOI / ORCID normalization and validation
│       ├── file_validation.py   # Upload type (PDF only), size, magic bytes and SHA-256
│       └── pdf_extractor.py     # Field extraction from PDFs (pdfplumber) + unreadable / partial handling
├── migrations/
│   └── versions/
│       ├── 0001_create_users_table.py
│       └── 0002_create_products_table.py
├── frontend/                    # React Single-Page Application
│   ├── public/assets/           # Yachay Tech logo
│   ├── src/
│   │   ├── App.jsx              # React router configuration
│   │   ├── components/          # ProtectedRoute guard + portal/ (AccessScreen, PortalLayout, Brand logos)
│   │   ├── context/             # AuthContext & TanStack Query wrapper
│   │   ├── pages/               # PublicHomePage, LoginPage, DashboardPage, RegisterProductPage (+ *.test.jsx)
│   │   ├── services/            # api.js (Axios, withCredentials) and productService.js
│   │   ├── utils/               # loginMessages.js (status code → message), fileValidation.js (PDF-only upload checks)
│   │   ├── constants/           # products.js (types, research lines, project states), school.js (ECMC data)
│   │   ├── styles/              # portal.css (look of the prototype)
│   │   └── assets/fonts/        # Bricolage Grotesque and Source Sans 3 (OFL licenses included)
│   ├── vitest.config.js         # Frontend test configuration
│   └── vite.config.js           # Vite build configuration
├── tests/                       # Backend tests (pytest)
│   ├── conftest.py              # Test settings + in-memory SQLite instead of MySQL
│   ├── backend/                 # Unit and integration tests per module
│   ├── acceptance/              # Acceptance tests, one file per Jira test case (PR-HUxx-yy)
│   ├── performance/             # Response-time measurements (T-HU02-07, T-HU05-04, T-HU07-06)
│   └── support/                 # Test doubles: simulated LDAP directory, simulated network, test PDFs
└── docs/
    └── deployment.md            # Deployment notes and limits (Render)
```

---

## API Endpoint Reference

| Method | Endpoint | Protection | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Public | Health check |
| `POST` | `/api/v1/auth/login` | Public | Authenticates credentials with LDAP, checks RBAC, creates the account on first access and sets the `HttpOnly` JWT cookie. Returns `account_created` |
| `GET` | `/api/v1/auth/me` | Professor, dean or `reviewer` session | Validates session cookie and returns user profile details (D-24: the council reviewer got `403` here and the frontend treated them as a visitor) |
| `POST` | `/api/v1/auth/refresh` | Professor, dean or `reviewer` session | Issues a new token before the current one expires (the SPA calls it every 30 min) |
| `POST` | `/api/v1/auth/logout` | Public | Revokes the current token and clears the `access_token` cookie |
| `POST` | `/api/v1/auth/register` | Public | Validates the registration form (institutional email domain, required fields); keeps only a password hash in memory |
| `GET` | `/api/v1/professor/dashboard` | Professor session | Example private route |
| `GET` | `/api/v1/integrations/doi/{doi}` | Professor session | Metadata for a DOI (title, authors, year, venue, abstract). Accepts `https://doi.org/...` links |
| `GET` | `/api/v1/integrations/orcid/{orcid}/works` | Professor session | Public works of an ORCID profile, without duplicates |
| `POST` | `/api/v1/integrations/upload` | Public (session check pending) | Validates an uploaded PDF (type, 25 MB limit, magic bytes, SHA-256) and extracts its fields, reporting which ones are still missing |
| `POST` | `/api/v1/products` | Professor session | Saves a publication or project with status «cargado». `409` if the DOI or project code already exists |
| `GET` | `/api/v1/products/exists` | Professor session | Pre-save existence check by DOI or project code, used by the registration form. `422` if the DOI is malformed |
| `GET` | `/api/v1/products/catalog` | **Public** | Consolidated catalogue: the verified production of the School, newest first. `limit` (1-100) and `offset`. Does not expose the owner or the review record |
| `GET` | `/api/v1/products/catalog/export` | **Public** | Download of the verified production (HU11), `?format=csv\|xlsx\|pdf` + the same HU06 filters as `/catalog`. The whole filtered view (no pagination); `204` if nothing matches, `413` over 10 000 rows |
| `GET` | `/api/v1/products/catalog/{id}` | **Public** | Detail of one catalogue product. `404` if it does not exist or is not verified yet |
| `POST` | `/api/v1/products/orcid-import` | Professor session | Saves ORCID works (source `orcid`) and skips the ones already stored |
| `GET` | `/api/v1/products/mine` | Professor session | The professor's own products in every status, newest first, with the rejection reason («Mis envíos») |
| `GET` | `/api/v1/products/review-queue` | `reviewer` session | Products waiting for the council |
| `PATCH` | `/api/v1/products/{id}/review` | `reviewer` session (active account) | Approves («verificado») or rejects («rechazado», reason required) a pending product. The approval puts it in the consolidated catalogue and both decisions notify the owner. `404` if the product does not exist, `400` if it was already reviewed, `403` if the council account was deactivated |
| `GET` | `/api/v1/notifications` | Professor session | The professor's own notifications with the unread count. `only_unread`, `limit` (1-100) and `offset` |
| `PATCH` | `/api/v1/notifications/{id}/read` | Professor session | Marks one of the professor's own notifications as read. `404` if it does not exist or belongs to someone else |

Login status codes: `401` invalid credentials or not a professor · `403` inactive account, or an email outside `LDAP_ALLOWED_EMAIL_DOMAIN` (`detail.code` = `non_institutional_email`) · `409` email already linked to another account · `502` the directory returned an incomplete identity · `503` directory unreachable. Integration status codes: `400` malformed identifier · `404` no data · `503` external service unavailable. Upload status codes: `400` not a PDF or PDF that cannot be read · `413` over the size limit.

### Frontend Routes

The screens follow the design of the `prototype` branch (ECMC colors, fonts and layout), showing only what already has a backend.

| Route | Access | Screen |
| :--- | :--- | :--- |
| `/` | Public | ECMC access screen with «Iniciar sesión» (the public catalog arrives with HU05) |
| `/login` | Public | Login box over the access screen, with Spanish error messages |
| `/dashboard` | Session required | Professor home: side menu and «Accesos rápidos» (shows a confirmation on the first access) |
| `/products/new` | Session required | Registration window over the home page: DOI autocomplete, document upload with extraction, save. `?tipo=proyecto` opens it as a project |
| `/notificaciones` | Session required | The professor's notifications (HU08): unread counter, «only unread» filter, mark-as-read and pagination |
| any other | — | Redirects to `/` |

### Data Model

* `users` (migration `0001`): UUID `id`, `username` and `email` (unique, lowercase), `full_name`, `role` (`professor` or `reviewer`), `is_active`, `school` (default `ECMC`, not hard-coded), optional academic identifiers (`orcid` unique, Google Scholar, Scopus, Web of Science), self-reported h-indexes, `research_lines` (JSON) and audit timestamps. There is no password column.
* `products` (migration `0002`): UUID `id`, `owner_id` → `users`, `school`, `type` (`publicacion` / `proyecto`), `title`, `authors` (JSON), `year`, `research_line`, `abstract`; for publications `doi` (unique) and `venue`; for projects `project_code` (unique) and `project_status`; `status` (`cargado` → `verificado` / `rechazado`), `source` (`manual` / `orcid`) and `external_id`; review data (`reviewed_by`, `reviewed_at`, `review_reason`) and timestamps. The composite index `ix_products_catalog` on `(status, year, created_at, id)` (migration `0004`) backs the paginated, newest-first reads of the consolidated catalogue (T-HU05-04).
* `notifications` (migration `0003`): `user_id`, optional `product_id`, `title`, `message`, `is_read`, `created_at`, plus the `uq_notification_event` unique constraint on `(user_id, product_id, title)` that backs the duplicate control of CA24.

---

## Project Status

**Sprint 1 (24 Oct – 5 Nov 2026) — closed.** HU01 (professor account), HU02 (sign in and sign out) and HU03 (product registration with DOI autocomplete and saving with status «cargado») are complete in `main`.

**Sprint 2 — in progress.** What is already in `main`:

| User story | Implemented in `main` | Still pending |
| :--- | :--- | :--- |
| **HU04** Autocomplete a research project from its PDF | Upload with type, size and integrity checks (PGPCECMC-42), PDF field extraction (PGPCECMC-43), handling of unrecognized formats and partial extraction (PGPCECMC-91), extraction wired into the registration form (PGPCECMC-45), test PR-HU04-02 | PGPCECMC-40, 41, 44 |
| **HU05** View the scientific production (public) | Public list and detail screens (PGPCECMC-47), catalogue query and pagination optimization (PGPCECMC-97, PGPCECMC-50), and API integration with pagination and empty state (T-HU05-05, PGPCECMC-51) | — |
| **HU06** Filter the scientific production | Combinable filters, server-side filtering and active filter chips in the URL (PGPCECMC-53, PGPCECMC-57) | — |
| **HU07** Check that a product exists before adding it | DOI normalization and duplicate control, pre-save existence check wired into the registration form (PGPCECMC-60, 63), tests PR-HU07-01, PR-HU07-02 and T-HU07-06 | — |
| **HU08** Receive product status notifications | Notifications on save, approval, rejection and ORCID import, with shared templates and uniqueness control (PGPCECMC-93); owner-isolated query with unread count (PGPCECMC-69); `notifications` migration `0003` (PGPCECMC-67); tests PR-HU08-01, PR-HU08-02 and T-HU08-07; notifications screen `/notificaciones` with unread counter, «only unread» filter, mark-as-read and pagination (PGPCECMC-&lt;n&gt;) | — |
| **HU12** Consolidate ORCID and reviewed publications | ORCID import, council review queue and decisions reachable through the API, approval wired to the consolidated catalogue, its queries and the HU08 notifications (PGPCECMC-97), validation of persistence, both entry paths, uniqueness and permissions (PGPCECMC-98), tests PR-HU12-01 to 03 | — |

The frontend follows the design of the `prototype` branch for the screens that already have a backend (public access, login, professor home and product registration).

---

## Testing & QA

The QA suite turns each Jira test case into an automated test and runs the team's real code against simulated external services:

* **Simulated LDAP directory** (`tests/support/directorio_ldap.py`): an in-memory `ldap3` directory with two professors and one student, so login tests exercise the real `LDAPService` (search, bind and group check).
* **Simulated network** (`tests/support/red_simulada.py`): replaces only the HTTP layer, so the full chain endpoint → `DoiLookupService` → Crossref/OpenAlex adapters runs with controlled responses, errors, timeouts and outages.
* **Database:** in-memory SQLite (`tests/conftest.py`). Tables are created from the models, so a missing Alembic migration is not caught by the tests.

| Jira | Test case | File |
| :--- | :--- | :--- |
| PGPCECMC-99 | PR-HU01-01 · Registration with valid and invalid institutional email | `tests/acceptance/test_pr_hu01_01.py` |
| PGPCECMC-100 | PR-HU01-02 · No plain-text credentials in database, token, responses or logs | `tests/acceptance/test_pr_hu01_02.py` |
| PGPCECMC-101 | PR-HU02-01 · Access with valid and invalid credentials | `tests/acceptance/test_pr_hu02_01.py` |
| PGPCECMC-102 | PR-HU02-02 · Private functions denied without a session or after logout | `tests/acceptance/test_pr_hu02_02.py` + `frontend/src/App.test.jsx` |
| PGPCECMC-103 | PR-HU03-01 · Product registration with a valid DOI and prefilled data | `tests/acceptance/test_pr_hu03_01.py` + `frontend/src/pages/RegisterProductPage.test.jsx` |
| PGPCECMC-104 | PR-HU03-02 · External service outage during autocomplete | `tests/acceptance/test_pr_hu03_02.py` + `frontend/src/pages/RegisterProductPage.test.jsx` |
| PGPCECMC-106 | PR-HU04-02 · Non-PDF, damaged and oversized files are rejected without losing the form | `tests/acceptance/test_pr_hu04_02.py` + `frontend/src/pages/RegisterProductPage.hu04.test.jsx` |
| PGPCECMC-105 | PR-HU04-01 · Project PDF upload prefills title, participants, code, line, year and abstract for review, without saving | `tests/acceptance/test_pr_hu04_01.py` + `frontend/src/pages/RegisterProductPage.pr-hu04-01.test.jsx` |
| PGPCECMC-46 | T-HU04-07 · Representative and invalid PDFs: other layouts, scanned files, empty or truncated files, integrity hash and who may upload | `tests/acceptance/test_t_hu04_07_pdfs.py` |
| PGPCECMC-107 | PR-HU05-01 · List and detail without a session and without private data | `tests/acceptance/test_pr_hu05_01.py` + `frontend/src/pages/PublicCatalogPage.pr-hu05-01.test.jsx` |
| PGPCECMC-108 | PR-HU05-02 · Paginated list under normal and double load (RNF02, RNF05) | `tests/performance/test_pr_hu05_02_carga.py` |
| PGPCECMC-52 | T-HU05-06 · Functional, public-access and performance tests of the catalogue | `tests/acceptance/test_t_hu05_06_catalogo.py` |
| PGPCECMC-109 | PR-HU06-01 · Combined filters and the no-match case | `tests/acceptance/test_pr_hu06_01.py` + `frontend/src/pages/PublicCatalogPage.pr-hu06-01.test.jsx` |
| PGPCECMC-110 | PR-HU06-02 · Filters under concurrent visitors (RNF02) | `tests/performance/test_pr_hu06_02_filtros_concurrencia.py` |
| PGPCECMC-58 | T-HU06-06 · Text search, special characters, line and professor filters, and filters removed one by one | `tests/acceptance/test_t_hu06_06_filtros.py` |
| PGPCECMC-45 | T-HU04-06 · Extraction prefills the form by product type, stays editable and saves only on confirmation | `frontend/src/pages/RegisterProductPage.hu04-integracion.test.jsx` |
| PGPCECMC-91 | T-HU04-05 · Unrecognized format rejected with a clear message, and partial extraction reported instead of failing | `tests/backend/test_pdf_extraction.py` + `frontend/src/pages/RegisterProductPage.hu04-extraccion.test.jsx` |
| PGPCECMC-111 | PR-HU07-01 · Duplicate DOI rejected in its different formats | `tests/acceptance/test_pr_hu07_01.py` |
| PGPCECMC-112 | PR-HU07-02 · Product without DOI or project code | `tests/acceptance/test_pr_hu07_02.py` + `frontend/src/pages/RegisterProductPage.hu07.test.jsx` |
| PGPCECMC-64 | T-HU07-06 · DOI and project-code format variants checked by the same rule before and on save, and response time | `tests/acceptance/test_t_hu07_06_verificacion_previa.py` + `tests/performance/test_t_hu07_06_tiempos.py` + `frontend/src/pages/RegisterProductPage.t-hu07-06.test.jsx` |
| PGPCECMC-63 | T-HU07-05 · Existence check integrated into the registration flow (match blocks the save, no identifier warns) | `frontend/src/pages/RegisterProductPage.hu07-verificacion.test.jsx` |
| PGPCECMC-69 | T-HU08-06 · Notification query with unread count, owner isolation and duplicate control | `tests/backend/test_notifications_api.py` |
| PGPCECMC-97 | T-HU12-04 · Approval wired to the consolidated catalogue, its public queries and the HU08 notifications | `tests/backend/test_catalog_api.py` |
| PGPCECMC-98 | T-HU12-05 · Persistence, both entry paths, uniqueness and permissions of the consolidation | `tests/acceptance/test_t_hu12_05_consolidacion.py` |
| PGPCECMC-93 | T-HU08-05 · Verification and rejection events notify the author, with templates, uniqueness and the ORCID import event | `tests/backend/test_notification_events.py` |
| PGPCECMC-113 | PR-HU08-01 · One notification per status change, with the reason on rejection | `tests/acceptance/test_pr_hu08_01.py` |
| PGPCECMC-114 | PR-HU08-02 · Each professor sees only their notifications, without duplicates, and the unread count matches | `tests/acceptance/test_pr_hu08_02.py` |
| PGPCECMC-70 | T-HU08-07 · Notification flow under volume, repeated and concurrent events, failed operations and the migrated database | `tests/acceptance/test_t_hu08_07_confiabilidad.py` |
| PGPCECMC-121 | PR-HU12-01 · ORCID import persists, keeps its source and does not duplicate | `tests/acceptance/test_pr_hu12_01.py` |
| PGPCECMC-122 | PR-HU12-02 · Council approves and rejects manual publications | `tests/acceptance/test_pr_hu12_02.py` |
| PGPCECMC-121 / 122 | HU12 screens · Council review (approve, or reject with a reason, both confirmed), «Mis envíos» with status and rejection reason, ORCID import with a research line per work, and the reviewer's session (D-24) | `frontend/src/pages/ReviewQueuePage.test.jsx` + `frontend/src/pages/MySubmissionsPage.test.jsx` + `frontend/src/pages/OrcidImportPage.test.jsx` + `frontend/src/components/ProtectedRoute.revisor.test.jsx` + `tests/backend/test_revisor_y_mis_envios.py` |
| PGPCECMC-123 | PR-HU12-03 · Review without permission and manual entry of an imported DOI | `tests/acceptance/test_pr_hu12_03.py` |
| PGPCECMC-115 | PR-HU09-01 · Dashboard metrics match the manual calculation (works, citations and h-index, per professor and for the School) | `tests/acceptance/test_pr_hu09_01.py` |
| PGPCECMC-116 | PR-HU09-02 · Dashboard response time with the consolidated base (1015 works, 50 professors) under 10 simultaneous visitors, and the 7 professors without works listed with everything at zero (CA27) | `tests/performance/test_pr_hu09_02_dashboard.py` + `frontend/src/pages/ProfessorsDirectoryPage.ca27.test.jsx` + `frontend/src/pages/ComparePage.ca27.test.jsx` |
| PGPCECMC-74 | T-HU09-04 · Metrics cache: reused while data does not change and invalidated as soon as a product, indicator or user changes | `tests/backend/test_metrics_cache.py` |
| PGPCECMC-31 | T-HU02-07 · Authentication, authorization and response time | `tests/performance/test_t_hu02_07_tiempos.py` |
| PGPCECMC-50 | T-HU05-04 · Pagination and read-query optimization of the consolidated catalogue (composite index and response times under load) | `tests/performance/test_t_hu05_04_tiempos.py` |
| PGPCECMC-118 | PR-HU10-02 · The period total rises by exactly one when a new publication is registered and verified | `tests/acceptance/test_pr_hu10_02.py` |
| PGPCECMC-117 | PR-HU10-01 · The timeline shows years without publications with a total of zero, also inside a filtered period (CA30) | `tests/acceptance/test_pr_hu10_01.py` |
| PGPCECMC-80 | T-HU10-04 · The school total stays consistent with its timeline and quartile breakdown when new products are registered, verified or rejected (and under period filters) | `tests/acceptance/test_t_hu10_04_consistencia_total.py` |
| PGPCECMC-78 | T-HU10-02 · The production timeline chart adapts to mobile and desktop (`useMediaQuery` drives the variant; the head stacks, the height drops and the axis labels thin on a narrow screen) | `frontend/src/components/metrics/TimelineChart.test.jsx` |
| PGPCECMC-89 | T-HU11-07 · The `/catalog/export` route integrates the filtered view with the result codes (204 on an empty result, 422 on an invalid format); public like the catalogue | `tests/acceptance/test_t_hu11_06_07_descarga.py` + `frontend/src/components/catalog/CatalogDownload.test.jsx` |
| PGPCECMC-88 | T-HU11-06 · The export caps a large volume (413 `CatalogExportTooLarge` instead of truncating in silence) and downloads the whole filtered view, not just the visible page (CA16) | `tests/acceptance/test_t_hu11_06_07_descarga.py` + `tests/backend/test_catalog_export_query.py` |
| PGPCECMC-86 | T-HU11-04 · The Excel download is a valid `.xlsx` with the readable header, one row per verified work and integers kept as numbers; respects the HU06 filters | `tests/acceptance/test_t_hu11_04_05_formatos.py` |
| PGPCECMC-87 | T-HU11-05 · The PDF download is a valid document (title, date and applied filters) and shares the empty (`204`) and too-large (`413`) behaviour | `tests/acceptance/test_t_hu11_04_05_formatos.py` |
| PGPCECMC-119 | PR-HU11-01 · The same filtered view downloads in CSV, Excel and PDF; each file opens and matches the on-screen list, and the file date is Ecuador's | `tests/acceptance/test_pr_hu11_01.py` |
| PGPCECMC-120 | PR-HU11-02 · No results (204), a failed or empty generation (500 without traces) and too many rows (413) never hand over an empty or partial file | `tests/acceptance/test_pr_hu11_02.py` |
| PGPCECMC-119 / 120 | D-26 to D-28 · The PDF keeps Greek, Cyrillic and typographic signs; CSV and Excel carry the official project format; the browser can read the server's file name | `tests/acceptance/test_descarga_d26_d28.py` |
| PGPCECMC-99 | D-25 · Only the exact professor and dean groups grant access (a group that merely contains the name does not) | `tests/backend/test_ldap_grupo_exacto.py` |
| PGPCECMC-23 / 24 | T-HU01-06 / 07 · Registration confirmation and result messages | `frontend/src/pages/LoginPage.test.jsx` |

Tests marked `xfail(strict=True)` (pytest) or `it.fails` (Vitest) document a known defect and name the Jira task it belongs to. They do not break CI; when the fix lands, the test reports an unexpected pass and the marker must be removed (`it.fails` becomes `it`). Response times use a provisional threshold of p95 ≤ 500 ms (`RNF02_P95_MS`) until RNF02 defines one.

```bash
pytest                          # backend: unit, integration, acceptance and performance
pytest tests/performance -s     # prints the response-time table
ruff check .                    # backend lint (also run by CI)
cd frontend && npm test         # frontend: Vitest
cd frontend && npm run lint     # frontend lint (ESLint)
cd frontend && npm run build    # frontend production build
```

CI runs the backend (`ruff` + `pytest`) and the frontend (ESLint, Vitest and the build) on every pull request.

### Known defects documented by tests

No defect is open right now: every one found so far has been fixed and its test cases pass.

Closed, in the order they were fixed: **D-05** (review routes answered `403` to council members, so nobody could review through the API and the HU08 verification and rejection notifications never fired), fixed in T-HU08-05 (PGPCECMC-93) with the new `get_current_reviewer` guard — the work Jira had filed under PGPCECMC-96, so note it there; **D-06** (saving without DOI did not warn that duplicates were not checked), fixed in T-HU07-05 (PGPCECMC-63); **D-08** (upload accepted DOCX and ZIP) and **D-09** (a damaged PDF returned `500`), both fixed in T-HU04-05 (PGPCECMC-91). Their test cases — `RegisterProductPage.hu07.test.jsx` CP-07, PR-HU04-02 CP-05 and CP-06, and `RegisterProductPage.hu04.test.jsx` CP-10 — now pass.

**D-07** (the ORCID import did not validate the year or the research line, so a work with an impossible year or a line outside the ECMC catalogue was imported anyway), fixed in T-HU12-02 (PGPCECMC-95) by giving `OrcidItemImport` the same validators as `ProductCreate`; its test case is PR-HU12-01 CP-09.

**D-10** and **D-11**, both found and fixed while validating HU12 in T-HU12-05 (PGPCECMC-98): **D-10** — a DOI or put-code repeated inside a *single* ORCID request lost the whole import, including the valid works, because the works of one batch are not stored yet and so could not be seen by the duplicate check; the unique constraint then fired on commit and the rollback took the batch with it. **D-11** — a council member whose account had been deactivated kept approving, rejecting and reading the review queue with the token already issued to them (it lasts up to an hour), because reviewing never checked `is_active`, unlike saving and importing. Their test cases are T-HU12-05 CP-07, CP-08 and CP-12.

Client decision (13 Dec 2026): the PDF upload limit stays at **25 MB**, as in the code and PR-HU04-02 CP-04. The **10 MB** in T-HU04-03 is superseded (PGPCECMC-42).

**D-18** to **D-21**, found on 8 and 12 Dec 2026 and fixed together in `fix/D18-D21-colaboraciones-y-aviso-cuenta`: **D-18** — with the department filter, the Collaborations co-authorship network showed professors from other departments and links between two people outside it; **D-19** — «Por clasificar» was treated as a research line, in the lines network and as a professor's main line; **D-20** — the network periods were fixed at 2014-2026, so works before 2014 never appeared and an earlier year filter left every period empty; **D-21** — after the first login the browser did not show the account-created notice (CA01), because the redirect to the dashboard lost that state, while the screen test passed because it mounted the dashboard with the state already set. Their test cases are in `tests/backend/test_colaboraciones_filtros.py` (D-18 to D-20) and `frontend/src/pages/LoginPage.primer-acceso.test.jsx` CP-05 (D-21).

**D-22** and **D-23**, found by PR-HU11-01 and PR-HU11-02 and fixed with them: **D-22** — the download file name (and the PDF's generation date) used the UTC date, so a download after 19:00 in Ecuador carried the next day's date, against the HU11 contract (America/Guayaquil); **D-23** — if file generation returned an empty file it was still handed over as a valid download (200 with a file name); now a failed or empty generation answers 500 without internal details. Their test cases are PR-HU11-01 CP-06 and PR-HU11-02 CP-03.

**D-25** to **D-28**, found in the review of 13 Dec 2026 and fixed together: **D-25** (security) — the professor and dean groups were checked by looking for the group name as text inside the `memberOf` DN, so `cn=exdocentes`, `cn=docentes-inactivos` or a group under `ou=docentes` also gave access; now the group's own `cn` must match; **D-26** — the PDF download used fpdf2's core fonts (latin-1 only) and printed «?» for Greek, Cyrillic and signs such as ™ or ′ (11 of the 1015 works of the consolidated base); it now embeds DejaVu Sans (`app/assets/fonts`, free licence); **D-27** — the download did not carry the official project format the client asked for (funding, dates, research group, CINE field, network, intercultural approach and members); they are now the last columns of CSV and Excel; **D-28** — CORS did not expose `Content-Disposition`, so the browser could not read the file name sent by the server (with Ecuador's date, D-22) and used its own.

---

## Local Setup & Quickstart

### Prerequisites
* Python 3.10+
* Node.js 22 & npm
* Docker & Docker Compose

### 1. Environment Configuration
Copy the template and adjust it if needed. It already points to the mock LDAP and the MySQL container:

```bash
cp .env.example .env      # Windows PowerShell: Copy-Item .env.example .env
```

Key variables: `SECRET_KEY`, `ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `DATABASE_URL`, `LDAP_*`, `INTEGRATIONS_CONTACT_EMAIL`, `INTEGRATIONS_TIMEOUT_SECONDS` and `BACKEND_CORS_ORIGINS`.

### 2. Backend Initialization
```bash
# Start the mock LDAP directory and MySQL
docker compose up -d

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create the database tables
alembic upgrade head

# Start FastAPI server
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Initialization
```bash
cd frontend

# Install dependencies
npm install

# Start Vite development server
npm run dev
```

Visit `http://localhost:5173` to access the portal. With the mock directory, sign in as `professor` / `professor` (see [`TESTS.md`](TESTS.md) for the other test accounts). Keep the backend and the frontend running in two separate terminals.

### Windows (PowerShell)

The same steps work in PowerShell with these differences:

```powershell
.\venv\Scripts\python -m pip install -r requirements.txt
.\venv\Scripts\alembic upgrade head
.\venv\Scripts\python -m uvicorn app.main:app --reload --port 8000

cd frontend
npm.cmd install      # use npm.cmd / npx.cmd if the execution policy blocks npm.ps1
npm.cmd run dev
```

### Troubleshooting

| Symptom | Cause and fix |
| :--- | :--- |
| `Access denied for user 'simapci'@'localhost'` in the backend | A local MySQL service (for example `MySQL84` on Windows) is using port 3306 instead of the Docker container. Stop it (`Stop-Service MySQL84` as administrator), then `docker compose restart` |
| `Lost connection to MySQL server` right after starting Docker | MySQL is still starting. Wait until `docker compose ps` shows `healthy` |
| The login screen says «No hay conexión con el servidor» | The backend is not running, or it failed with `500` (the browser then hides the response). Check the backend terminal |
| Vite starts on port 5174 | Another `npm run dev` is still open. Close it: the backend only accepts `http://localhost:5173` (`BACKEND_CORS_ORIGINS`) |
| `lucide-react` could not be resolved | Run `npm install` again inside `frontend/` |
| `No matching distribution found for networkx` or `ModuleNotFoundError: No module named 'networkx'` | The virtual environment is on Python < 3.12 and the old pin `networkx==3.7` only published wheels for 3.12+. `requirements.txt` now asks for `networkx>=3.4`, which installs on Python 3.10+. Re-run `pip install -r requirements.txt` |

---

## Known issues

* **Upload without session check.** `POST /api/v1/integrations/upload` does not require a professor session yet.
* **Defect D-07** (see [Known defects documented by tests](#known-defects-documented-by-tests)).
* **The extractor does not read the project code yet.** T-HU04-02 lists the institutional code among the fields to extract and the form already prefills it, but `app/utils/pdf_extractor.py` has no heuristic for it, so it always arrives empty (T-HU04-04, PGPCECMC-43).
* **A council member cannot register their own production.** An account has a single role, so the `reviewer` account only reviews: registering and importing answer `403` (validated in T-HU12-05 CP-15). A council member who also publishes needs their production to go in through a professor account. Worth confirming with the client.

---

## Deployment

* **Prototype:** published to GitHub Pages from the `prototype` branch (its `.github/workflows/pages.yml`): <https://demivn15.github.io/SIMAPCI-YT/>.
* **Portal API:** `render.yaml` describes a Render web service, but it is not deployed yet: it needs an LDAP directory and a MySQL database reachable from the internet. See [`docs/deployment.md`](docs/deployment.md).

---

## Contributors

| Member | Main contributions |
| :--- | :--- |
| Demian Viteri (`demivn15`) | LDAP login and JWT session, FastAPI and React scaffold, CI workflow |
| Jhony Peñaherrera (`ShonyALV`) | Users table and migrations, account provisioning, login UI, product form, DOI/ORCID integrations, PR-HU01-01 |
| Alejandro Ortiz (`Aleortz`) | CI lint and test pipeline, Render deployment blueprint |
| Camilo Vásquez (`Camimilo-11`) | RED PAPERS prototype (`prototype` branch), QA suite for Sprints 1 and 2 (acceptance, security, resilience and performance tests), account-created confirmation, Sprint 1 closure fixes, frontend design based on the prototype, Scrum Master in Sprint 2 |

# Listing link intake and real property workspaces

The home-page form accepts an Immoweb listing URL or a property address when link intake is enabled. It reads a complete published address as an **UNVERIFIED lookup hint**, checks that address through the existing GRAR resolver, and shows the official result for confirmation. Creating the private dossier independently revalidates the official selection. Each creation has a separate workspace, document/evidence history and owner-scoped access. “Add another property” returns to the start page from the dossier sidebar or footer.

Only the selected public Immoweb listing family on `www.immoweb.be` / `immoweb.be` is supported: NL `/nl/zoekertje/…`, FR `/fr/annonce/…`, EN `/en/classified/…`. Tracking queries/fragments are discarded before fetching. The parser reads the published `window.classified` JSON object for the exact URL's listing ID; it never executes JavaScript. Complete street/number/postcode/locality and optional box become a search query. Missing/hidden/approximate/conflicting addresses require user input. Other sites and unsupported layouts have a manual-address fallback. No address is invented from the URL's municipality, map coordinates, recommendations or advertising prose.

The listing does not establish EPC/condition/price/ownership/transaction facts. HTML, contacts, images, descriptions and full source objects are not stored or imported into evidence. The link/address hint remains transient; the private workspace stores the independently resolved official identity and subsequent user documents through existing services. The listing URL is not currently saved as a dossier bookmark. This avoids a new persistence/retention model in this change.

## Local real-property launch

Use a dedicated migrated database and private storage, separated from `viesett_m6_demo` / its objects. The current local launch uses `viesett_local_live` and `.local/live-objects`, on the same PostgreSQL Unix socket/port as the demo. Demo data remains intact. Real workspaces have no DemoWorkspace marker and use the existing current Europe/Brussels evaluation date; the fixed synthetic scenario date remains unchanged for demo workspaces.

Relevant settings, in addition to the documented local DB/session/storage configuration:

```sh
export VIESETT_DEMO_MODE=false
export VIESETT_LISTING_INTAKE_ENABLED=true
export VIESETT_ALLOW_DEVELOPMENT_WEB_SESSIONS=true
export VIESETT_BROWSER_SESSIONS_ENABLED=true
export VIESETT_BROWSER_COOKIE_SECURE=false
export VIESETT_ALLOW_DEVELOPMENT_SAFETY=true
export VIESETT_WEB_ORIGINS='["http://127.0.0.1:5173","http://localhost:5173"]'
export VIESETT_ASSISTANT_PROVIDER=simulated
PYTHONPATH=src .venv/bin/alembic upgrade head
PYTHONPATH=src .venv/bin/uvicorn viesett.api.app:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --log-config .local/demo-launch/logging.json
```

Check that `VIESETT_DATABASE_URL` and `VIESETT_STORAGE_ROOT` point to the intended local instance before running the commands. After backend changes, restart Uvicorn even if Vite has already refreshed the UI. Check `/health/ready` and the Assistant tab. The [local simulator](../private-beta/buyer-assistant.md) uses the current dossier without calling an external model. Omit the assistant setting to keep generation disabled.

Those development flags are loopback-only testing settings, not a production safety profile. Vite remains on 5173. Refresh the browser after switching modes and start a new private evaluation session: credentials/accounts from the separate demo DB are not copied into the real-property DB. After confirming the official preview, choose “Create buyer dossier”, then Documents to upload PDF files. No demo PDFs are seeded into real workspaces. An address may also be entered directly without listing import.

## Access and source controls

`POST /api/v1/listing-preview` shares the bounded public-preview IP limiter, creates no account/workspace/history and is disabled by default or in demo mode. Responses contain only a status, canonical public URL, optional address query and UNVERIFIED authority. `GET /api/v1/web-config` advertises `listing_links`. The established property-preview/create APIs retain their independent identifier/relationship validation and ambiguity behavior.

Outbound listing access is one verified-TLS GET to an exact allowlisted host/path, with no redirects, proxy inheritance, credentials, cookies, external scripts, image requests or speculative URLs. Limits: 1 MiB decoded HTML, 8-second operation budget, 2/4/2/1-second connect/read/write/pool timeouts, one attempt. Provider bodies and exception details do not reach the API response or application logs. Only a public listing URL leaves the service for Immoweb, followed by its address/selected IDs for the official lookup; account identity and uploaded documents are not sent to either service.

## Production and provider terms

The [Immoweb terms](https://www.immoweb.be/nl/page/gebruiksvoorwaarden), reviewed 2026-11-30, expressly restrict automated extraction. The selected public page was accessible during the local, user-requested compatibility check; HTTP access and robots rules do not establish permission for a commercial integration. Obtain appropriate written/provider API access and complete recipient/privacy/licensing review before offering automatic import publicly. Production settings fail if listing intake is enabled without `VIESETT_LISTING_SOURCES_REVIEWED=true`; setting that flag is an operator assertion, not a licence. Existing production document-safety, processor, authentication/deployment and private-beta gates remain in force.

Live compatibility was checked with the user-supplied NL listing and the existing GRAR adapter (official reference API 2026-11-23, shell 8.19.2). FR/EN URL families and unavailable/hidden layouts are fixture-tested, not live-corpus certified. No CAPTCHA/login/paywall bypass, background crawling, server-rendered listing PDF, AI extraction or new regulatory rule was introduced.

## Verification

2026-11-30: **532 backend tests / 92.74% branch-aware coverage**, seven backend gates; **87 frontend tests**, contract/type/lint/format/build; **eight deterministic Chromium desktop/tablet/mobile/WebKit browser cases** plus **one opt-in real-link browser preview**. The real preview stopped before account/dossier creation. Synthetic browser cases exercise two different official addresses, separate workspaces, actual PDF intake/analysis, reload/list restoration and rejection of a document ID under a different workspace. The backend integration likewise verifies different address IDs, ownership and current-date behavior. No customer PDF was acquired or committed. README, rules, resolver, parsers, calculations, source/notary/provenance improvements and existing date hotfix remain unchanged.

The new startup guard waits for configuration/session restoration before rendering the form, preventing early input from being lost during startup. The existing App tests now wait for the intentionally asynchronous ready UI; no assertion/case was removed. Source fallback and older-request rejection are covered for both listing and address stages.

Private evidence: `.local/listing-intake/` (`current-gates`, `frontend-gates`, `e2e.log`, `live-browser.log`, source-safe live probe JSON, screenshot, entry/final hashes). Full backend: 532 passed in 79.73s; final frontend: 87 passed in 10.34s; deterministic browser: 8 passed in 16.6s; real-link preview: 1 passed in 5.0s. Tests use synthetic transports and separate databases; no new hosted CI result, commit, push or deployment is claimed. Local in-app Browser discovery returned no browser; the existing repository Playwright runner was used. The existing host Firefox limitation remains documented; its enabled CI case was not disabled or claimed locally.

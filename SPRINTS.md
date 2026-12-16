# Creator Link Audit — Sprint plan

**Vision:** Give creators and small agencies a safe way to find monetization links needing attention, with the fewest manual actions possible. Independent repository and Docker stack.

## Sprint 0 — Local MVP (completed)
- [x] Independent login, organizations, scoped projects, source imports and initial scanning
- [x] Restricted DNS-pinned HTTP checking, Lychee offline extraction and exact affiliate parameters
- [x] Reports, CSV/print outputs, reviews and owner-approved retest
- [x] Local Compose with persistent SQLite and isolated backup verification
**Acceptance:** Core HTTP workflows and isolation tests passed in original MVP PRs; full production and browser QA remains outstanding.

## Sprint 1 — Better evidence and workflow (implemented; browser QA ongoing; synthetic project/report/CSV acceptance added in review)
- [x] Public YouTube description loading/import, saved previews and error recovery (merged)
- [x] Explain redirects and suspected wrong landing pages (merged)
- [x] Detect explicit Amazon product ID redirection mismatch (merged)
- [x] PR #14: Content-aware heuristics, unique-link prioritization and shared preview-confirm review; merged and CI verified
- [x] PR #15: Accessibility templates, discount-code register and migration integration merged with CI; browser visual validation remains in Sprint 2
**Acceptance:** Creator can view one ranked unique-link review queue; original affiliate URLs are never silently rewritten; full test suite, migration checks and LAN smoke pass.

## Sprint 2 — Reliability, security and standards (current parallel sprint)
- [x] Resolve default-branch CI failure (green main checks after PR #14/#16)
- [x] Align Django 5.2 LTS manifest and locked version (PR #17; CI verified)
- [x] Adopt central standards with verified badges, root Agile documents, Security and release policy (PR #16)
- [ ] Complete invitation/recovery/MFA delivery and admin browser QA. Administrator-assisted one-hour single-use password recovery is in review; email self-service and MFA enforcement remain disabled.
- [x] Consistent preview SQLite backup + disposable restore verified before 8043 upgrades; verified host export merged (#25) and offline Docker disaster recovery drill merged (#35). Separate encrypted device, actual replacement-stack test and measured RPO/RTO remain outstanding.
- [ ] Real browser mobile, keyboard, accessibility and print smoke tests (headless Chrome implementation in review; print report still needs representative scan fixture)
**Acceptance:** CI green on merged main, reproducible locked container build and documented rollback; no regression in project/customer isolation; application usable over trusted LAN.

## Sprint 3 — Time-saving pilot (current)
- [x] Group repeated exact original + tested URLs and prioritize evidence-backed actions (PR #14)
- [x] One-click tenant-scoped CSV action queue (PR #21, merged and tested)
- [x] Transparent repeated-appearance and manual-decision counts (PR #22); actual time savings and usefulness still require consent-based pilot measurement
- [ ] Trial with consenting creator or agency; collect willingness-to-pay feedback
**Acceptance:** Pilot can ingest authorized source descriptions, identify likely issues, and produce a readable action report with low repeated manual work.

## Sprint 4 — Production-readiness decision (planned)
- [ ] Choose appropriate app-level open-source license after owner decision; check dependencies
- [ ] Invitation/reset/MFA end-to-end security, documented retention and recovery
- [ ] Durable scan leasing and database scale plan if pilot demand warrants it
- [ ] Document hosting, pricing and support model before a public paid offering

After each sprint, record verified completion here, update BACKLOG.md, test evidence, and release notes; start the next ready backlog item rather than waiting at a sprint boundary.

### Sprint 3 sign-out regression (in review)
- Fixed the header sign-out control to POST with CSRF, preserving Django's safe logout contract; added Django and Chrome end-to-end tests.

### Sprint 2 follow-up — invitation session and cache guard
- [ ] CI verify signed-in invitation refusal, pending invite preservation, no-store/no-referrer for acceptance and invalid-state pages. HTTPS/public production not claimed.

### Sprint 4 — white-label foundation (PR under review)
- [ ] Add single-installation owner GUI branding, validated CSS colors, shared branding across login/dashboard/report layouts, privilege checks, migration and regression tests. Do not claim per-tenant branding or email theming yet.

### Sprint 4 — branded report files (PR under review)
- [ ] Verify branded printable HTML, working HTML download, filename safety, CSV schema compatibility and report authorization in Django CI; existing LAN preview unchanged.

### Sprint 4 — brand logo upload (PR review)
- [ ] Verify validated small PNG upload and replace/remove through owner UI, correct no-sniff image response, print/header integration, tenant-safe privileges and database migration in CI. Preserve LAN volume and back it up before applying migration.

### Sprint 4 — offline branded HTML report
- [ ] Verify self-contained PNG in downloaded report, unchanged online same-origin logo delivery, no-logo handling and tenant authorization in CI before merge.

### Sprint 4 — branded CSV action queue
- [ ] Verify customized action filenames, stable legacy CSV headers/data and tenant isolation with Django CI; no schema or deployment changes.

### Sprint 4 — visible licensing and redistribution notices (PR under review)
- [ ] Validate public notices, MIT/application attribution, third-party notices, branded UI accessibility and downloadable HTML preservation in CI. Do not claim full license clearance or deployed LAN verification.

### Sprint 4 — first tenant-specific report branding (PR review)
- [ ] Verify admin-only per-customer settings, safe theme colors, audit trail, source-scoped report/print rendering, reset/default fallback and no cross-customer leaks. Requires migration 0011 and verified backup before LAN rollout.

# Creator Link Audit — Prioritized backlog

| Priority | Item | Sprint | State / acceptance |
| --- | --- | --- | --- |
| P0 | Maintain green main CI and consistent Django 5.2 LTS manifest/lock | 2 | Completed in PRs #14, #16 and #17; ongoing validation in CI |
| P0 | Integrate PR #15 accessibility and explicit discount-code reviews | 2 | Merged with green CI; visual/mobile browser QA remains P1 |
| P0 | Merge PR #14 scoped auto-triage and shared unique-link reviews | 1 | Completed and verified in main |
| P0 | Adopt docs/badges/central validation and LAN Compose defaults | 2 | Completed in PR #16; ongoing maintenance required |
| P1 | Verify invitation/MFA/reset/admin features and safe migration path | 2 | Unverified; no production-user claims |
| P1 | Secure host snapshot export and external-device recovery | 2 | Operator-controlled host export with SHA256/isolated restore is in review; actual external-device/whole-stack restore still outstanding |
| P1 | Browser/mobile/keyboard/print accessibility | 2 | Open; no visual QA claim until executed |
| P1 | Unique-link review workload indicators | 3 | Implemented in PR #22; actual time-savings measurement requires pilot evidence |
| P1 | Creator-facing concise actionable report | 3 | One-click grouped CSV action list in PR #21, merged; full evidence report retained |
| P1 | First authorized creator/agency demo and $149 pilot hypothesis test | 3 | No customer validation yet |
| P2 | Versioned source edits and reversible suggested corrections | 4 | Planned |
| P2 | Durable worker recovery and PostgreSQL scale decision | 4 | Demand-dependent |
| P2 | Select application-level open-source license | 4 | Owner authorization needed; no license assumed |

See [docs/BACKLOG.md](docs/BACKLOG.md) for historical delivered work and unresolved technical tasks. Work through P0 issues first; after each PR merge, continue with the next ready task.

## Sprint 2 security discovery
- Self-service invitation, password reset and MFA interfaces existed without working delivery or second-factor verification; explicitly unavailable until secure implementations and end-to-end tests exist.
- Account status changes must synchronize the Django active-user flag; manual membership changes must never manufacture usernames or email addresses.
- Follow-up: implement secure single-use invitation flow, verified recovery delivery, enforced TOTP at login, repeated membership history, audit-event correctness and complete browser/admin templates before paid customer use.

- Completed P0: PR #20 aligned Gunicorn 27.0.1 lock with its manifest and passed Docker/CI tests; future dependency PRs must update both files.

## Sprint 3 — action queue export (implemented)
- One-click, tenant-scoped CSV with **one row per exact original + tested URL**, affected source titles, evidence summary, suggested creator action, manual status/notes, original affiliate parameters, and review URL.
- Filter the export by the same attention/review bucket shown on the page; preserve original affiliate URLs and apply CSV injection escaping to fields. No external publication or state changes.
- Success criterion: a creator can hand off a compact actionable list without manually copying duplicates; record measured usage only after a real pilot.

- Sprint 3 follow-up: show transparent counts of duplicate appearances consolidated and unique-link groups with any recorded manual decision. Do not claim measured time saved, final review completion, or customer results without evidence.
- Dependency housekeeping: Renovate can suggest patch/minor releases within the verified Django 5.2 LTS line; major Django 6 must have an independent planned migration and pinned lock update. Keep locked dependency and declared constraints consistent in PRs.

## Next authorized priorities
- Complete the LAN web/browser keyboard, mobile, focus, print and export workflow acceptance tests on realistic non-sensitive fixtures.
- Add off-device encrypted backup/retention instructions and a documented restore exercise, with no automatic deletion of existing data.
- Trial the no-publication action export with a consenting creator and measure actual reviews avoided, time and willingness to pay. No prior demand validation is assumed; product coding continues regardless.

## Backup implementation (Sprint 2 hardening)
- Added a no-overwrite host export command using the application's SQLite online snapshot and isolated restore verification. It deliberately never changes live data or cleans old files.
- A Mac host folder is off-volume **not** off-device; an external encrypted drive or secured NAS and a replacement-stack browser recovery exercise remain pending.

## Real-browser accessibility QA (Sprint 2, in review)
- Fixed headings that previously rendered white on light paper; Chrome confirmed the existing failure and corrected contrast at 11.23:1 on login/dashboard/profile.
- Corrected duplicate main landmark on login, malformed profile/dashboard card sections, and dead `/contact/` account-request link.
- Added no-dependency Chrome CDP smoke for desktop/mobile authenticated pages, skip-link keyboard access, print header CSS and overflow checks. Needs CI verification and representative scan/report browser fixture later.

## Gunicorn 27 read-only runtime compatibility
- Observed Gunicorn 27 attempting to create its optional control socket under non-writable /home/audit/.gunicorn in Docker. App HTTP remained responsive, but emitted an ERROR at startup. Dockerfile now disables this optional interface; the application server still runs with read-only root filesystem and drops all Linux capabilities.

## Sprint 3 — synthetic full-report browser acceptance

- In progress: explicit synthetic-only, empty-database fixture command for deterministic completed scan evidence, three source uses, two unique affiliate URLs and a private QA volume.
- Extend authenticated Chrome smoke to verify the project, Quick Review deduplication, CSV export preserving exact affiliate IDs, and printable evidence report, including mobile layout and print-header behavior.
- Still outstanding: automated scan-worker network tests with controlled local HTTP fixtures, real customer consent-based evaluation, full keyboard/screen-reader audit.

## Sprint 3 — worker/database integration regression

- In review: integration tests post a real scan request, run the actual persistent worker loop, stub only outbound HTTP (no internet), and assert one request per unique exact URL, correct result fanout across three sources, distinct affiliate IDs, report CSV/print and cross-customer 404s.
- Also verify unexpected checker failures are recorded as failed scans while preserving original content. This is a controlled network simulation, not a claim about real merchant availability or successful commission tracking.

## Sprint 3 — automated browser acceptance in CI
- Introduce an ephemeral local-only synthetic fixture server and Chrome run in GitHub Actions. Each run uses random test administrator credentials, a temporary SQLite database, and simulated completed scan evidence, so it cannot read or modify production creator data.
- Check sign-in, mobile dashboard/project/Quick Review, exact-affiliate-URL deduplication, CSV export, print layouts, contrast, landmarks and keyboard skip link on every PR.

## First-run organization onboarding — P1 UI refinement

- In review: show the exact first action when an administrator has no customer organization, instead of displaying an unusable Create Project form with an empty required select.
- Give customer users with no assigned organizations a clear administrator-contact instruction. Restore the project creation form immediately when membership/customer access exists.
- Correct previously malformed organization-admin card markup and add real desktop/mobile Chrome smoke coverage.

- Extend browser CI to verify the zero-organization state before the synthetic fixture is seeded, then repeat the populated project/report flow. No customer records outside the ephemeral runner.

## CI Chrome startup reliability
- In review: recent Renovate GitHub Actions runs showed intermittent `Chrome did not start its debugging endpoint` failures on Ubuntu runners while other runs passed. Add isolated startup retries with bounded wait and diagnostic Chrome stderr, retain browser sandbox, and never ignore content/contrast assertions.

## Sprint 2 — administrator-assisted account recovery (in review)
- Admins may issue an expiring, single-use-on-password-change reset link for an active account; no SMTP/email integration is claimed. Staff can only reset staff accounts when acting as a superuser. A new signed-out user can choose a new password using Django's validated SetPasswordForm.
- Record issuance in the existing admin action log without persisting the token; require POST/CSRF and no-store responses. Normal self-service email reset and MFA remain unavailable pending enforced delivery/second factor.
- This local pilot uses plaintext HTTP on a trusted LAN. **Require HTTPS before publicly sharing reset links or accepting production customers.**

## Sprint 2 — off-device recovery (in review)
- Implement a local read-only, network-disabled Docker recovery drill for a
  private exported backup and exact application image; validate SQLite checksum,
  Django system/migration compatibility and FK integrity on an ephemeral database.
- Provide APFS Encrypted/external NAS export and recovery instructions, without
  claiming off-device protection until an actual independent mount is used.
- Pending: operator-selected external storage, recovery tested on a replacement
  machine, confirmed retention schedule and measured full-stack RPO/RTO.

- Add CI restore rehearsal against a throwaway migrated fixture database and the newly built image; continue to use separate, manually verified snapshots for actual Mac recovery.

## Sprint 3 — sign-out reliability (in review)
- Fixed Django 5.2 sign-out navigation: LogoutView only accepts POST, while the header previously linked to GET /logout/ and returned HTTP 405. Nav now uses a CSRF-protected form styled as a text link, without introducing a state-changing GET endpoint.
- Three Django regressions cover logged-in logout, GET refusal, CSRF refusal, and logged-out dashboard redirect. Real Chrome smoke now submits the logout form and verifies the login page after both empty and populated synthetic QA journeys.

## P0 — privileged-account authorization boundary
- Addressed in review: staff-level administrators must not create new staff accounts or disable/reactivate any existing privileged account; only superusers may change staff account status. Guard the direct-disable endpoint against disabling the acting administrator's own session.
- Added focused Django regressions for denied privilege escalation, permitted creator provisioning, superuser-approved administration, unchanged login state and audit behavior on denied writes.
- Invitation delivery, production HTTPS, full MFA and external customer onboarding remain outstanding and must not be claimed as available.

## Sprint 2 — manual creator invitation (in review)
- Implement administrator-generated, privately delivered creator signup links with configurable 1–14-day expiry, separate username selection, validated password, atomic single-use claim and unprivileged membership in only the invited organization.
- Rotate tokens on explicit reissue, revoke pending invitations, reject already-registered emails, and never add existing users to an organization merely because an invite link is presented.
- Eight regressions cover staff authorization, CSRF, tenant-scoped revocation, password mismatch, expiry, replay, email collisions, privileged-account avoidance and token rotation. No SMTP integration or automatic email transmission is configured.
- Outstanding: verified email delivery/identity workflow, enforced MFA, secure public HTTPS deployment and customer acceptance. Do not describe this pilot as self-service email onboarding.

## P1 — repeatable tenant membership and audit history (in review)
- Remove the incorrect unique constraint on append-only membership history via migration 0008. A customer may add, remove and re-add the same creator, preserving every event.
- Make the Manage membership, Add member and Remove member endpoints share one atomic transition helper, record the correct action and reject duplicates without fake logs. Validate against the actual membership relationship, not stale event history.
- Restore customer membership administration/confirmation templates and link them from each organization. Four regressions cover repeated cycles, scope forgery, both alternate routes, CSRF and no-op behavior.
- Keep invitation/login security and the original customer data intact; a database migration and new preview image require fresh backup plus real post-deploy checks.

## Invitation follow-up: prevent mixed authenticated identities
- Block signed-in users from accepting bearer invitation links into a second account; require sign-out before signup. Mark both normal and invalid invitation pages no-store/no-referrer so token-bearing URLs do not leak through cache or referrer headers. Add tests for admin, staff and creator sessions, validation failure and expiry.
- Still pending: externally verified HTTPS/identity proof and browser walkthrough; retain disabled email/MFA.

## White-label branding foundation (Sprint 4)
- Owner-only GUI configures a single installation's product name, company name, tagline, brand mark, safe hex colors and footer copy, persisted in SQLite and applied by a shared template context. Settings are escaped, validated, and audited; no env-file edits required.
- Follow-ups: verified same-origin logo uploads, branded printable/export metadata, per-tenant themes if one installation hosts multiple independently branded customers, custom domains, email templates after delivery verification, licensing/third-party notices.

## White-label follow-up — export and printable report branding
- Printable report includes the configured company/product name, tagline and footer while preserving evidence and caveats. Replace nonfunctional Download HTML JavaScript button with an actual same-origin file download. Full CSV and HTML filenames incorporate sanitized product branding when customized; default CSV names and columns remain unchanged. New tests cover exports and tenant access.
- Pending: logo upload, downloadable action-queue naming, legal attribution notice page, per-tenant branding and actual end-to-end print QA.

## White-label secure logo (Sprint 4)
- Add owner-only uploaded raster logo, validated PNG chunks/checksums/dimensions/decompressed size; no SVG or externally hosted image and no new dependencies. Store bytes with branding in persistent SQLite, stream same-origin via dedicated no-store PNG endpoint, show on shared nav and printed reports. Regression coverage for invalid inputs and unauthorized mutation.
- Next: portable downloaded HTML with embedded logo, per-tenant themes, brand-aware remaining exports, migration/backup verification on LAN before deployment.

## Offline white-label HTML report (Sprint 4)
- Standalone downloaded HTML now embeds the installation's already-validated PNG as a bounded data URI in header and report body, avoiding broken relative logo URLs when shared offline. Online pages retain the same-origin image endpoint. Tenant-scoped download authorization and legacy no-logo behavior are tested.
- Pending: vendor attribution notice verification in offline packages, other links/assets needed for genuinely standalone interaction, multi-tenant brand resolution and branded action exports.

## Sprint 4 — branded action queue export
- Use existing sanitized product-name file stem for Quick Review CSV action exports; preserve default filename, exact CSV schema, source/affiliate values. Add filename, schema, and tenant permission regressions.
- Next: independent tenant branding, accessible legal notices and offline report attribution.

## Sprint 4 — legal notice visibility and offline redistribution
- Correct outdated proprietary-license claim: root LICENSE is MIT; preserve project copyright/permission, and keep upstream notices in THIRD_PARTY_NOTICES.md.
- Public, branded legal notices page reads packaged canonical LICENSE and THIRD_PARTY_NOTICES.md and is linked from global footer. Downloaded standalone HTML carries those same notices as non-printing text so offline redistribution does not omit attribution. Add public/anonymous and tenant-scoped report regressions.
- Pending: full transitive dependency, Rust and OS license/SBOM verification before commercial redistribution; multi-tenant branding.

## Sprint 4 — customer-scoped report brand overrides
- Separate optional CustomerBranding rows let a superuser configure each organization's report product/company/title/theme/footer, with per-customer ownership derived from a validated Scan → Project → Customer relationship. All report renders use the scoped theme; an installation-default fallback preserves existing behavior. Privilege, CSS, audit, reset and report isolation tests included.
- **Explicitly not yet included:** per-tenant login/domain themes, report logos, tenant-branded CSV filenames or authenticated shared navigation, which can be ambiguous for users belonging to multiple customers. Never select customer from query parameters. Preserve shared MIT/upstream notices.

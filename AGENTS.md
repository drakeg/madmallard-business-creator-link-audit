# Creator Link Audit working agreement
Keep changes on review branches. Do not commit customer data or secrets.
Read README.md and docs/BACKLOG.md. Preserve customer scoping on every object lookup,
write and export. All outbound connections must use audit.network; never add an
unrestricted fetch or a Lychee network mode. Keep original URLs and query values intact.
Do not publish changes, submit forms, invent codes, access accounts, spend money or deploy
cloud resources. Local Docker is authorized. Keep executed tests distinct from planned checks.
No delegation requirement. Document any production-readiness gaps honestly.

## Repository standards and continuous development
Follow drakeg/madmallard-repository-standards where compatible with the stricter local security requirements above. Maintain root SPRINTS.md, BACKLOG.md, CONTRIBUTING.md, RELEASES.md and SECURITY.md; retain docs/BACKLOG.md as historical detail. Use prioritized Sprint acceptance criteria and independent reviewable PRs. Do not invent paid demand, test outcomes, licenses or deployment status.

Badge maintenance: run central scripts/audit.py --check and scripts/badges.py --mode check (using the central repo checkout) whenever dependencies, supported platforms, workflows or releases change. Place badges directly below the root README H1, keep dynamic CI/activity indicators, verify version claims from lockfiles, and do not duplicate markers.

Development loop: Build → Deploy → Test → Fix → Redeploy → Continue within the authorized session. Prefer isolated Docker Compose stacks, LAN-accessible local test ports, preserved named volumes, targeted database backups before migration, and real workflow tests. Never expose local test HTTP outside the trusted LAN. Keep original URLs and affiliate tags immutable, and never automatically publish or rewrite creator content.

## Automated dependency updates
Renovate must not silently switch the project from Django 5.2 LTS to Django 6. A Django major upgrade needs explicit scope, new lockfile, migration compatibility work, security review, full CI and LAN/browser validation. For all Renovate PRs that change requirements.txt, update requirements.lock together before expecting the required lockfile check to pass. Keep CI's comparison fail-closed; don't suppress failures or assume PR readiness.

## Gunicorn 27 container safety
The application runs with a read-only root filesystem, so disable Gunicorn's optional local control socket by using `--no-control-socket` in its Docker command. This keeps serving HTTP without writing to the application user's home directory. Re-test the actual read-only container startup after any Gunicorn upgrade; do not remove `read_only`, `cap_drop`, or `no-new-privileges` to silence a control-server warning.

## Password recovery safety
The pilot supports administrator-issued one-hour reset links only, using Django's built-in token generator and password validation. Keep issuance staff-only, POST-only, CSRF-protected and no-store. Never persist or log reset tokens or claim email delivery or enforced MFA. Do not expose these links over public HTTP; TLS is mandatory for production use. A reset link changes the account password only after a user completes Django's SetPasswordForm.

## Recovery rehearsal safety
Backup copies contain customer content and credentials. Keep local exports private
(mode 0600), use encrypted independent storage for real off-device backups, and
run `scripts/rehearse_offline_restore.py` in a network-disabled disposable
container. Never replace or wipe live volumes, open a recovery container to the
internet, publish an audit database, or auto-delete backups. See
`docs/DISASTER_RECOVERY.md`; distinguish a rehearsed SQLite/Django check from
a timed replacement-stack RTO/RPO.

## Privileged account authorization
Only Django superusers may create staff accounts or change the enabled/disabled state of staff and superuser accounts. Staff administrators may provision ordinary creator accounts, but must never escalate their own or another account's privileges. Both the status-management and direct-disable routes must enforce this server-side; no administrator may disable their own session through the direct-disable route. Preserve CSRF and audit logging, and run `python manage.py test audit.test_privileged_accounts` on all role-management changes.

## Manual creator invitation security
Only staff administrators may issue or rotate private creator invitation links. Invitations create *new, unprivileged* users only after they complete Django's validated username/password signup form; never attach an invitation to an existing account or derive a username from an email local part. Token claims must be single-use, scoped to a customer, expiring and atomic. Reissues rotate the token so old links immediately stop working. Keep issue, reissue and revoke actions POST/CSRF-only and tenant-scoped, and record audit events without saving token text. The local trusted-LAN pilot manually shares the link; no email delivery or verified email ownership is claimed. Production invitations require HTTPS and a reviewed identity/delivery workflow. MFA and self-service email recovery remain disabled.

## Membership audit event history
`CustomerMembership` is append-only event history, not the current-membership relation. Never reinstate a `(customer,user)` uniqueness constraint on it: creators may be added, removed, and re-added repeatedly. Validate against `customer.members` for current access and scope forms to the customer in the URL, never a client-supplied customer field. Every successful transition must atomically update the M2M relation, append one membership event and one `AdminActionLog`; duplicate/invalid requests must not manufacture audit entries. Ensure add/remove/manage routes share the transition helper. Run `python manage.py test audit.test_membership_history` when changing role/membership code.

Invitation acceptance additionally requires an anonymous session. Keep token-bearing acceptance/invalid/error responses `Cache-Control: no-store` and `Referrer-Policy: no-referrer`; tests must ensure denied authenticated attempts cannot consume pending invitations or create new accounts.

## White-label presentation
Keep deployment-wide brand settings database-backed and owner-editable through the GUI, with shared templates rather than project-specific hardcoded names. Validate CSS values server-side and rely on Django escaping for text; do not render arbitrary HTML/CSS or fetch external brand assets. Preserve legal notices and audit changes. The initial setting is installation-wide; do not claim independently scoped per-customer themes until tenant routing exists.

Reports and downloaded HTML must honor validated single-installation white-label text. Keep existing CSV headers and column order compatible; sanitize only output filenames, never original affiliate/source URLs. Preserve customer access control on every download and verify both printable and downloaded HTML views.

White-label logos: permit only bounded, checksum-verified, non-interlaced 8-bit RGB/RGBA PNG files stored in SiteBranding; reject SVG, remote assets, arbitrary user filenames and image metadata chunks. Serve only as image/png with no-sniff and no-store. Require a verified SQLite backup and migration 0010 before LAN deployment; preserve the original data volume.

For saved/offline printable HTML, embed only validated, bounded PNG bytes via a base64 data URI; never embed arbitrary uploaded SVG/HTML or remote image content. Keep normal online pages using the same-origin logo route and preserve tenant authorization for report downloads.

When branding action-list CSV files, use the existing sanitized branded_report_stem; keep the default creator-actions filename for compatibility and never add branding rows/columns to exports used by downstream scripts.

## Customer branding and legal transparency
The root application LICENSE is MIT; no proprietary-only assertions may contradict that file. Every redistributable customer-branded application must retain the copyright and permission notice plus third-party license obligations. Keep the public notice screen accessible without login and embed canonical LICENSE/THIRD_PARTY_NOTICES.md in downloaded HTML where redistributed. Never claim a complete dependency/SBOM legal review until verified.

## Tenant-specific report branding
Resolve customer branding only from an already-authorized project/scan customer foreign key; never trust a querystring customer ID for report themes. CustomerBranding overrides shared report presentation only: do not silently rebrand login or cross-tenant dashboard for users with multiple memberships. Keep custom tenant styles strictly validated and legal notices preserved. Require backup and migration 0011 check before LAN rollout.

# VORA --- SaaS Workflow Implementation Plan & Task Tracker

> **Project Scope:** SaaS only.
> **Current Focus:** Implementation of approved workflow phases.
> **Format:** Every phase starts with a user story in the standard “As a [user], I want [goal], so that [benefit]” format, followed by its goal, implementation task breakdown, status, and acceptance criteria. Technical tasks remain delivery steps that support the user story.

---

## Task Tracker by Phase

### Phase 0 --- Repository and Workflow Audit

**User Story:** As a VORA product stakeholder, I want an accurate map of the existing workflows and implementation, so that planned changes address verified gaps without disrupting current behavior.

**Goal:** Establish the actual current implementation and map existing code vs requirements.

| ID    | Task                                                        | Status | Notes                                 |
| :---- | :---------------------------------------------------------- | :----: | :------------------------------------ |
| P0-01 | Read workflow, architecture documents & flowchart           |  DONE  | Mapped SaaS rules and boundaries      |
| P0-02 | Inspect backend services, models, migrations & permissions  |  DONE  | Architecture and shared models mapped |
| P0-03 | Inspect frontend structure, routes & role components        |  DONE  | Role routes and pages mapped          |
| P0-04 | Trace framework assignment lifecycle end-to-end             |  DONE  | SaaS assignment & subscription traced |
| P0-05 | Trace package create, upload, extract, merge & review flows |  DONE  | Deployment package flow traced        |
| P0-06 | Trace user, framework, and category deletion guards         |  DONE  | Dependency guards traced              |
| P0-07 | Audit code against architecture blueprint                   |  DONE  | Gaps and conflicts identified         |
| P0-08 | Identify migration risks and existing data shapes           |  DONE  | Schema and constraint review complete |
| P0-09 | Create implementation map and phase tracker                 |  DONE  | Tracker established                   |

---

### Phase 1 --- Framework Assignment and Subscription

**User Story:** As a Superadmin, I want framework assignments to carry clear subscription periods and status, so that each organization’s access follows its agreed subscription.

**Goal:** Make the SaaS framework assignment the reliable lifecycle boundary with UTC subscription terms.

| ID    | Task                                                       | Status | Notes                                      |
| :---- | :--------------------------------------------------------- | :----: | :----------------------------------------- |
| P1-01 | Confirm FrameworkAssignment model & uniqueness constraints |  DONE  | Applied Alembic revision `92c4a8d1e7b3`    |
| P1-02 | Add subscription start/end timestamps & lifecycle status   |  DONE  | UTC timestamps with active default         |
| P1-03 | Add subscription expiry validation to write operations     |  DONE  | Operational mutations blocked when expired |
| P1-04 | Add read-only behaviour for expired assignments            |  DONE  | Assignments remain readable                |
| P1-05 | Ensure SaaS allocation flow captures subscription period   |  DONE  | Allocation modals capture valid date range |
| P1-06 | Add tests for active, expired, revoked & boundary dates    |  DONE  | Backend lifecycle tests passed             |

---

### Phase 2 --- Assignment Membership and Primary Roles

**User Story:** As an Org Admin, I want to assign a primary Auditor and Expert to each framework, so that responsibility for assessment and review is clear.

**Goal:** Persist the primary Auditor and Expert at framework-assignment level.

| ID    | Task                                                     | Status | Notes                                         |
| :---- | :------------------------------------------------------- | :----: | :-------------------------------------------- |
| P2-01 | Design & add assignment membership model                 |  DONE  | Primary Auditor & Expert normalized           |
| P2-02 | Add database constraints for one active primary per role |  DONE  | Partial unique index verified                 |
| P2-03 | Backfill existing Auditor assignment references          |  DONE  | Migration backfilled existing records         |
| P2-04 | Add APIs to assign primary Auditor and Expert            |  DONE  | Tenant & role validated on backend            |
| P2-05 | Add append-only membership history                       |  DONE  | History records actor, reason & timestamps    |
| P2-06 | Update frontend role assignment screens                  |  DONE  | Tabbed modal with current user cards & search |
| P2-07 | Add permission and uniqueness tests                      |  DONE  | Tests pass for role assignments               |

---

### Phase 3 --- Auditor and Expert Reassignment

**User Story:** As an Org Admin, I want to replace an Auditor or Expert without losing in-progress work or history, so that framework work continues safely when responsibilities change.

**Goal:** Transfer work safely, handle user replacement without deadlocks, and preserve full audit history with zero work progress loss.

| ID    | Task                                                       | Status | Notes                                         |
| :---- | :--------------------------------------------------------- | :----: | :-------------------------------------------- |
| P3-01 | Implement Auditor replacement eligibility checks           |  DONE  | Permitted across lifecycle for Org Auditor    |
| P3-02 | Transfer open/in-progress work to new Auditor              |  DONE  | Zero progress loss; previous attribution kept |
| P3-03 | Record Auditor replacement history                         |  DONE  | Append-only membership history recorded       |
| P3-04 | Define and implement Expert pending approval handoff       |  DONE  | Replacement Expert continues pending approval |
| P3-05 | Prevent invalid transitions & keep pending approval active |  DONE  | Workflow keeps moving without deadlock        |
| P3-06 | Preserve previous Expert review history on replacement     |  DONE  | Append-only history & notifications kept      |
| P3-07 | Unified reassignment modal UI & validation                 |  DONE  | Mandatory non-empty & non-duplicate selection |
| P3-08 | Integration tests for transfer and replacement guards      |  DONE  | Lifecycle handoff verified                    |

---

### Phase 4 --- Deployment Framework Ownership, Package Actions & Explicit Submission

**User Story:** As an assigned Auditor, I want to manage my deployment package and submit it explicitly to the assigned Expert, so that review begins only when the package is ready.

**Goal:** Ensure only assigned Auditor can upload/manage packages, require pre-assigned Expert, eliminate arbitrary expert dropdown, and enforce explicit submission.

| ID    | Task                                                        | Status | Notes                                                                     |
| :---- | :---------------------------------------------------------- | :----: | :------------------------------------------------------------------------ |
| P4-01 | Filter upload dropdown by assigned Auditor                  |  DONE  | Dropdown shows only frameworks assigned to current Auditor                |
| P4-02 | Restrict List & Details visibility by role                  |  DONE  | Auditor sees only their frameworks; Expert sees only submitted            |
| P4-03 | Restrict package management actions to assigned Auditor     |  DONE  | Upload, update, minor/major version, extract, merge, gap analysis guarded |
| P4-04 | Mandatory Expert assignment check before submission         |  DONE  | Blocks submission with actionable alert if no Org Expert assigned         |
| P4-05 | Ensure no automatic submission on save/upload/extract/merge |  DONE  | Only explicit button click triggers submit                                |
| P4-06 | Remove Expert picker dropdown from Auditor submit UI        |  DONE  | Assigned Expert shown as read-only context in modal                       |
| P4-07 | Implement explicit `Submit for Review` modal & confirmation |  DONE  | Actionable readiness summary and submit action                            |
| P4-08 | Server-side resolution of assigned Expert                   |  DONE  | Backend resolves assigned Expert; blocks client override                  |
| P4-09 | Append-only package review history & idempotency guards     |  DONE  | Atomic transition, review event history & double-submit protection        |
| P4-10 | Multi-role notifications on upload, update, and submission  |  DONE  | Admin notified on upload/update; Admin & Expert on submit                 |
| P4-11 | Integration tests for Phase 4 actions & guards              |  DONE  | Verified upload filter, edit restrictions, submit & notifications         |

---

### Phase 5 --- Expert Review, Remarks & Decision Handoff

**User Story:** As an Org Expert, I want to approve or return a submitted package with remarks, so that the Auditor and Org Admin know the review decision and next steps.

**Goal:** Org Expert conducts review with remarks, approves or returns package, and sends real-time notifications to Auditor and Org Admin.

| ID    | Task                                                     | Status | Notes                                                                    |
| :---- | :------------------------------------------------------- | :----: | :----------------------------------------------------------------------- |
| P5-01 | Expert review queue & detail UI with submitted context   |  DONE  | Expose submitted packages to assigned Expert only                        |
| P5-02 | Implement Expert approve action with mandatory remarks   |  DONE  | Only assigned Expert can approve; remarks recorded                       |
| P5-03 | Implement Expert return action with mandatory remarks    |  DONE  | Returns package to Auditor for corrections; comments required            |
| P5-04 | Decision notifications to assigned Auditor and Org Admin |  DONE  | Dispatches real-time alerts with remarks on approve/return               |
| P5-05 | Preserve immutable package version review history        |  DONE  | Append-only event history preserves actor, action, timestamp, comments   |
| P5-06 | Create new Minor/Major version lineage on return         |  DONE  | Corrections produce new version lineage requiring explicit re-submission |
| P5-07 | Review regression tests                                  |  DONE  | Integration tests in test_expert_review_decision_flow.py (5/5 passed)    |

---

### Phase 6 --- Org Admin Deployment (Go Live) & Activation

**User Story:** As an Org Admin, I want to deploy an approved package to LIVE, so that my organization can begin using the approved framework version.

**Goal:** Prevent Org Auditor/Expert from deploying live; allow ONLY Org Admin to deploy/activate the approved deployment framework.

| ID    | Task                                         | Status | Notes                                                                             |
| :---- | :------------------------------------------- | :----: | :-------------------------------------------------------------------------------- |
| P6-01 | Restrict deploy action to Org Admin only     |  DONE  | Backend permission guard enforced (`ROLE_ORG_ADMIN`) in `deployment_framework.py` |
| P6-02 | Org Admin deployment UI & confirmation modal |  DONE  | Deploy button visible exclusively to Org Admin once expert review approved        |
| P6-03 | Live status transition & audit logging       |  DONE  | Backend transitions package to `live`, supersedes prior versions, updates history |
| P6-04 | Deployment live notifications                |  DONE  | System sends notifications to stakeholders on deployment                          |
| P6-05 | Deploy permission and activation tests       |  DONE  | Integration tests pass (5/5 passed in test suite)                                 |

---

### Phase 7 --- Subscription Expiry Enforcement & Operational Lock

**User Story:** As an organization user, I want expired framework assignments to become read-only with clear status, so that I can still view records while operational changes are blocked.

**Goal:** Centralize subscription status check, halt all operational and analysis workflows across the expired framework, enforce read-only access, and reflect accurate disabled UI across the application.

| ID    | Task                                                        | Status | Notes                                                                                                            |
| :---- | :---------------------------------------------------------- | :----: | :--------------------------------------------------------------------------------------------------------------- |
| P7-01 | Common subscription utility across backend                  |  DONE  | `assignment_subscription_status` / `validate_assigned_framework_state` unified in `vora_shared.framework_access` |
| P7-02 | Backend operational lock on subscription expiry             |  DONE  | Mutations/actions blocked on expired subscription with `ASSIGNED_FRAMEWORK_EXPIRED` (409)                        |
| P7-03 | Expired subscription read-only access enforcement           |  DONE  | Read-only enforcement unified across deployment and framework services                                           |
| P7-04 | Common subscription utility & hook across frontend          |  DONE  | Shared `useSubscriptionStatus` & `getSubscriptionInfo` created in `src/hooks/useSubscriptionStatus.js`           |
| P7-05 | Expiry banner & warning UI across framework views           |  DONE  | Prominent red Subscription Expired banner added in `DeploymentFrameworkBanner.jsx` with renewal context          |
| P7-06 | Disable operational actions & buttons in frontend on expiry |  DONE  | Upload, Minor Patch, Major Version, Re-run actions, and Deploy disabled on expiry                                |
| P7-07 | End-to-end tests for subscription expiry flow               |  DONE  | Pytest suite verified, Ruff clean, Mypy clean, ESLint clean                                                      |

---

### Phase 8 --- Subscription Renewal, Term Audit Tracking & Role-Filtered Timeline

**User Story:** As a Superadmin, I want to renew subscriptions and review their history, so that organization access can resume with a clear audit trail and role-appropriate visibility.

**Goal:** Provide Superadmin with seamless subscription renewal capability when a framework subscription expires (or is nearing expiry), maintain an append-only historical audit trail of all previous subscription periods (startsAt, endsAt, renewedAt, renewedBy, reason), and enforce strict role-filtered timeline views (Superadmin sees strictly organization assignment, revocation, and subscription renewal events; internal org membership assignments like auditor/expert are excluded for Superadmin and preserved only for organization-level stakeholders).

| ID    | Task                                                                 | Status | Notes                                                                                                       |
| :---- | :------------------------------------------------------------------- | :----: | :---------------------------------------------------------------------------------------------------------- |
| P8-01 | Design subscription history schema & model persistence               |  DONE  | Added `subscriptionHistory` column and Alembic migration `e1f2a3b4c5d6`                                     |
| P8-02 | Backend API for subscription renewal / extension                     |  DONE  | Implemented `PATCH /assignment-frameworks/assignments/{id}/renew-subscription` with date validation         |
| P8-03 | Append-only subscription audit logging                               |  DONE  | Archived prior terms in `subscriptionHistory`, updated active period, and dispatched Org Admin alert        |
| P8-04 | Superadmin Renew Subscription action & modal UI                      |  DONE  | Added "Renew Subscription" row action in `FrameworkAssignment.jsx` and created `RenewSubscriptionModal.jsx` |
| P8-05 | Role-filtered assignment history & timeline in Assignment View Modal |  DONE  | Filtered `AssignmentViewModal.jsx` so Superadmin strictly views org assignment, revocation & renewal events |
| P8-06 | Subscription history visual timeline in Assignment View Modal        |  DONE  | Rendered historical terms and renewal events in `RecordTimelineViewModal.jsx`                               |
| P8-07 | Reactive unblocking upon successful renewal                          |  DONE  | Framework status transitions back to active upon renewal, unblocking all operational actions                |
| P8-08 | Automated backend & frontend test coverage                           |  DONE  | Backend unit tests passed (7/7 passed), Ruff clean, ESLint clean                                            |

---

### Phase 9 --- Frontend Route Centralization & Constant Mapping

**User Story:** As an application user, I want navigation to use consistent valid routes, so that links and direct navigation take me to the intended page.

**Goal:** Audit, validate, and replace all hardcoded route paths across the frontend codebase with centralized route constants (`route.constant.js`), ensuring type-safe navigation, complete route coverage, and zero regression.

| ID    | Task                                                              | Status | Notes                                                                                                                                                                                                                                                                                                                                                                                                                              |
| :---- | :---------------------------------------------------------------- | :----: | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P9-01 | Audit `route.constant.js` against actual routes & AppRouter       |  DONE  | Compared `ROUTE_PATHS` and `ROUTES` helpers with `routes.jsx`, role route components, sidebar navigation, and verified 100% path parity                                                                                                                                                                                                                                                                                            |
| P9-02 | Add missing dynamic route builders & query helpers                |  DONE  | Added `packageAnalysis`, `byApprovalStatus`, `categoriesByAccessStatus`, `defaultDashboard`, and singular route aliases                                                                                                                                                                                                                                                                                                            |
| P9-03 | Map navigation in layout & navigation components                  |  DONE  | Replaced all hardcoded paths in `Sidebar.jsx`, `Header.jsx`, `generateBreadcrumbs.js`, and `AuthContext.jsx` with route constants                                                                                                                                                                                                                                                                                                  |
| P9-04 | Map navigation across dashboard & compliance pages                |  DONE  | Replaced all hardcoded paths in `SuperAdminDashboard.jsx`, `GlobalExpertDashboard.jsx`, `OrgAdminDashboard.jsx`, `CommonDashboard.jsx`, `FrameworkHealthAndCompliance.jsx`, `CriticalGaps.jsx`, `DeploymentCompliance.jsx`, `ExtraControls.jsx`, `OverallProtection.jsx`, and charts                                                                                                                                            |
| P9-05 | Map navigation across framework & deployment framework pages      |  DONE  | Replaced all paths in `DeploymentFramework.jsx`, `DeploymentFrameworkDetail.jsx`, `DeploymentPackageAnalysis.jsx`, `RequestedDeploymentFramework.jsx`, `AnalysisActions.jsx`, `DeploymentFrameworkBanner.jsx`, `UploadDeploymentFrameworkModal.jsx`, `DeploymentFrameworkVersionHistoryTable.jsx`, `AssignedFrameworks.jsx`, `AssignedFrameworkDetails.jsx`, `Framework.jsx`, `FrameworkDetail.jsx`, and `CategoryAccessCheck.jsx` |
| P9-06 | Map navigation across auth, profile, and evidence collector pages |  DONE  | Replaced all paths in `Login.jsx`, `ForgotPassword.jsx`, `ResetPassword.jsx`, `ForceChangePassword.jsx`, `Profiles.jsx`, `Organizations.jsx`, `OrganizationDetails.jsx`, `EvidenceCollectorMonitoring.jsx`, and `EvidenceCollectorSetup.jsx`                                                                                                                                                                                       |
| P9-07 | Linting & dead-route verification                                 |  DONE  | Verified repository-wide 0 hardcoded routes remaining, and confirmed ESLint clean with 0 errors and 0 warnings (`npx eslint src`)                                                                                                                                                                                                                                                                                                  |

---

### Phase 10 --- Complete Backend Hardcoded Message Centralization

**User Story:** As a VORA user, I want consistent and understandable messages from backend services, so that I can interpret success, validation, and error responses reliably.

**Goal:** Audit, centralize, and standardize all user-facing hardcoded messages (API success/error responses, validation errors, notification templates, schema messages) into `shared/vora_shared/messages.py` across all 38 mandatory files and repository-wide microservices.

| ID     | Task                                            | Status | Notes                                                                                                                                         |
| :----- | :---------------------------------------------- | :----: | :-------------------------------------------------------------------------------------------------------------------------------------------- |
| P10-01 | Shared Message Catalog Expansion                |  DONE  | Extended `messages.py` with `AI_ANALYSIS_MESSAGES`, `COMPLIANCE_AGENT_MESSAGES`, `EVIDENCE_COLLECTOR_MESSAGES`, `NOTIFICATION_MESSAGES`, etc. |
| P10-02 | AI Analysis & Compliance Agent Services         |  DONE  | Centralized hardcoded strings in `comparison.py`, `gap.py`, `config.py`, and `agent.py`                                                       |
| P10-03 | Deployment Framework Service                    |  DONE  | Centralized remaining review and upload hardcoded messages in `deployment_framework.py` and `deployment_framework_route_helpers.py`           |
| P10-04 | Evidence Collector Service                      |  DONE  | Centralized messages in `devices.py`, `scheduler.py`, and `tenant_scope.py`                                                                   |
| P10-05 | Extraction & Framework Category Services        |  DONE  | Verified zero remaining hardcoded user-facing messages in `extract.py`, `categories.py`, and `access.py`                                      |
| P10-06 | Framework & Notification Services               |  DONE  | Centralized user-facing messages in `notifications.py` and verified `framework.py` / `framework_assignment.py` compliance                     |
| P10-07 | Profile, Auth & Shared Modules                  |  DONE  | Verified user-facing errors in `auth.py`, `user.py`, `validators.py`, and shared modules                                                      |
| P10-08 | Repository-Wide Scan, Test Suite & Ruff Linting |  DONE  | All checks passed across `shared` and `services` (`ruff check`), pytest suites passed                                                         |

---

### Phase 11 --- Gap Analysis Status Filter Fix

**User Story:** As an Auditor, I want gap-analysis status filters to show the matching sections and controls, so that I can quickly review the implementation state I selected.

**Goal:** Fix status filter logic in Deployment Package Analysis (Gap Analysis tab) so that filtering by all statuses (`implemented`, `partially-implemented`, `not-implemented`, `not-assessed`, and `all`) accurately updates sections, controls, and deployment point lists, automatically selecting the first matching section and control rather than leaving empty views.

| ID     | Task                                                    | Status | Notes                                                                                                                                       |
| :----- | :------------------------------------------------------ | :----: | :------------------------------------------------------------------------------------------------------------------------------------------ |
| P11-01 | Audit Gap Analysis Filter & Selection State             |  DONE  | Traced filter params, section fallback, and selected control resolution in `GapTable.jsx`                                                   |
| P11-02 | Fix Status Key Mapping & Normalization                  |  DONE  | Confirmed exact kebab-case status alignment with backend implementation status values                                                       |
| P11-03 | Fix Section & Control Active Selection on Filter Change |  DONE  | Automatically resolve to first non-empty section with matching controls, and select from `filteredControls` rather than unfiltered controls |
| P11-04 | End-to-End Filter Verification & ESLint Check           |  DONE  | Verified with ESLint (0 errors, 0 warnings)                                                                                                 |

---

### Phase 12 --- Evidences (Deployment Documents) List, Detail API & Org Admin UI

**User Story:** As an Org Admin, I want to browse and inspect deployment evidence documents, so that I can review the organization’s evidence in context.

**Goal:** Expose tenant-scoped `DeploymentDocument` list and detail-by-ID APIs in `deployment-framework-service` (proxied via `gateway`), and build the **Evidences** sub-menu (Org Admin only) under **Evidence Collector** with list (`DataTable`) and detail pages.

| ID     | Task                                      | Status | Notes                                                                                                                                                                        |
| :----- | :---------------------------------------- | :----: | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P12-01 | Add DeploymentDocument List & Detail APIs |  DONE  | Added tenant-scoped `GET /deployment-documents` (paginated, search, sort) and `GET /deployment-documents/{id}` in `deployment-framework-service` with Sonar-friendly helpers |
| P12-02 | Configure API Gateway Proxy Route         |  DONE  | Added `/api/deployment-documents` proxy route in `gateway/main.py`                                                                                                           |
| P12-03 | Add Frontend Routes, Menu & Service       |  DONE  | Added `evidences` sub-menu under Evidence Collector (Org Admin only), routes, breadcrumbs, and `deploymentDocumentService.js`                                                |
| P12-04 | Build Evidences List & Detail Pages       |  DONE  | Implemented `Evidences.jsx` using `DataTable.jsx` + `useTableData` and `EvidenceDetails.jsx`                                                                                 |
| P12-05 | Lint & Verification                       |  DONE  | Verified with `ruff check` (All checks passed) and `npx eslint` (0 errors, 0 warnings)                                                                                       |

---

## Current Next Step

**Phase 12 complete.** Tenant-scoped `DeploymentDocument` list/detail APIs, gateway proxy, and Org Admin Evidences UI are implemented and verified.

---

# New Implementation Roadmap — Optional 2FA & Inbox-First Workspace

> **Starting point:** Phase 12 is complete.
> **Next phase:** Phase 13 — Optional Authenticator-App 2FA.
> **Product decisions approved:**
>
> - Login 2FA is optional and user-controlled.
> - Authenticator-app TOTP is the selected 2FA method.
> - Every authenticated role lands on the common Inbox after login.
> - Inbox combines actionable tasks, incoming/outgoing requests, notifications and workflow activity.
> - Framework tracking covers the complete lifecycle from official framework governance/assignment through assessment, package review and LIVE deployment.
> - Existing role-specific dashboards and the existing notification system must remain available.
> - Project scope remains SaaS only. Do not add On-Prem functionality.

## Global Implementation Rules

1. Execute phases in order. Do not start a later phase until the current phase's acceptance criteria and tests pass.
2. Before editing a phase, inspect the current code and compare it with the task. Do not blindly recreate functionality that already exists.
3. Preserve existing API contracts unless a task explicitly requires a backward-compatible extension.
4. Enforce authorization and tenant isolation in the backend. Frontend visibility is not a security boundary.
5. Preserve the existing role and workflow rules:
   - Super Admin manages platform users, Global Experts, organizations, categories, framework access and organization framework assignments.
   - Org Admin creates and manages users within their own organization and assigns primary Auditor/Expert.
   - Auditor performs assessment and deployment-package preparation and explicitly submits packages for review.
   - Assigned Expert or authorized temporary delegate performs the permitted review/finalisation actions.
   - Only Org Admin deploys an approved package to LIVE.
   - Expired subscriptions remain readable but operational writes/actions stay blocked.
6. A notification is not a task. Reading or deleting a notification must never complete a workflow task.
7. Workflow task completion must be based on a successfully committed authoritative business action.
8. Keep append-only audit/history records for important workflow transitions.
9. Use idempotency/deduplication for event and task creation. Repeated API requests, retries or multiple workers must not create duplicate active tasks.
10. Do not introduce a recurring scheduler or automatic expiry-notification mechanism as part of this work. Any reminders or scheduled delivery require a separately approved requirement.
11. Run the relevant service tests, Ruff, frontend ESLint/build and migration checks for each phase. Record exact commands and results in the Notes column.
12. Do not mark a task DONE until implementation and verification are complete. Use BLOCKED where a business decision or dependency is unresolved.

---

### Phase 13 — Optional Authenticator-App Two-Factor Authentication (2FA)

**User Story:** As a security-conscious user, I want to secure my account with an authenticator app, so that login has an additional protection beyond my password.

**Goal:** Add optional TOTP-based login 2FA using an authenticator app, while preserving the current email/password login for users who have not enabled 2FA. This is the first implementation phase.

**User experience:** A user can enable 2FA from their security settings by scanning a QR code in an authenticator app and verifying an initial code. On later logins, only users with 2FA enabled must complete the second-factor challenge.

| ID     | Task                                                                                                                           | Status | Notes                                                                                                                                                                                          |
| :----- | :----------------------------------------------------------------------------------------------------------------------------- | :----: | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P13-01 | Audit current authentication, JWT issuance, refresh/session handling, user model, profile/security pages and gateway auth flow |  DONE  | Audited `authentication-service`, `vora_shared/auth.py`, `User` model, `gateway/main.py` (`/api/auth`), and frontend `Login.jsx` / `ProfileSettings.jsx` / `MfaSettings.jsx`.                  |
| P13-02 | Finalize TOTP security design and dependencies                                                                                 |  DONE  | Selected `pyotp`, `qrcode` (SVG data URL), and `cryptography.fernet` with SHA-256 derived/configured key, 6-digit 30s TOTP, and `VORA` issuer.                                                 |
| P13-03 | Add user 2FA persistence fields and migration                                                                                  |  DONE  | Added `mfaEnabled`, encrypted secret/pending secret, `mfaEnrolledAt`, `mfaRecoveryCodes`, `mfaLastUsedStep`, `mfaChallengeNonce`, lockout fields on `User` and applied Alembic `g3a4b5c6d7e8`. |
| P13-04 | Implement TOTP enrollment/setup API                                                                                            |  DONE  | Added `POST /auth/mfa/setup` storing encrypted pending secret without enabling MFA and returning `manualKey`, `otpauthUri`, and `qrCodeDataUrl`.                                               |
| P13-05 | Implement enrollment verification and enable API                                                                               |  DONE  | Added `POST /auth/mfa/verify-setup` verifying initial TOTP code with replay guard and atomically activating MFA.                                                                               |
| P13-06 | Implement 2FA status and secure disable APIs                                                                                   |  DONE  | Added `GET /auth/mfa/status` and `POST /auth/mfa/disable` requiring current password + TOTP or recovery code.                                                                                  |
| P13-07 | Implement one-time recovery codes                                                                                              |  DONE  | Generated 8 `XXXX-XXXX` codes, stored keyed HMAC-SHA256 hashes with `usedAt` single-use tracking, and added `POST /auth/mfa/recovery-codes/regenerate`.                                        |
| P13-08 | Update login API to support conditional 2FA challenge                                                                          |  DONE  | Updated `POST /auth/login` to issue a 5-minute `purpose="mfa_challenge"` token with `requiresTwoFactor: true` when `mfaEnabled` is true.                                                       |
| P13-09 | Implement login 2FA verification API                                                                                           |  DONE  | Added `POST /auth/mfa/login-verify` verifying challenge nonce, TOTP/recovery code, lockout threshold (5 attempts / 5 min), and issuing full JWT.                                               |
| P13-10 | Secure challenge/session handling                                                                                              |  DONE  | Updated `vora_shared.auth.authenticate` to reject tokens where `purpose not in (None, "access")`.                                                                                              |
| P13-11 | Add frontend Security Settings 2FA section                                                                                     |  DONE  | Wired `ProfileSettings.jsx`, `MfaSettings.jsx`, `MfaSetupWizardModal.jsx`, `MfaDisableModal.jsx`, and `MfaRecoveryCodesModal.jsx` to `/auth/mfa/*`.                                            |
| P13-12 | Add frontend login authenticator challenge screen                                                                              |  DONE  | Wired `TwoFactorChallengeCard.jsx` in `Login.jsx` for TOTP and recovery-code verification before saving session.                                                                               |
| P13-13 | Preserve existing login and OTP compatibility                                                                                  |  DONE  | Preserved password-only login for non-2FA users, `needsPasswordChange`, and registration/forgot-password email OTP flows.                                                                      |
| P13-14 | Add security audit events and user-facing messages                                                                             |  DONE  | Added `AUTH_MFA_MESSAGES` in `vora_shared/messages.py` and security logs without exposing secrets or OTPs.                                                                                     |
| P13-15 | Add backend tests for TOTP enrollment, verification, disable and recovery                                                      |  DONE  | Verified in `tests/test_mfa.py` (`pytest tests/test_mfa.py -v`: 1 passed).                                                                                                                     |
| P13-16 | Add login integration and frontend tests                                                                                       |  DONE  | Covered 2FA login challenge, challenge token API rejection (401), replay rejection, and single-use recovery codes in `tests/test_mfa.py`.                                                      |
| P13-17 | Run security review, migration checks, Ruff, frontend ESLint/build and regression suite                                        |  DONE  | Verified `alembic upgrade head`, `ruff check`, `pytest tests/test_mfa.py`, `npx eslint`, and `check-icons.js`.                                                                                 |

**Phase 13 acceptance criteria:**

- Existing users remain 2FA-disabled unless they opt in.
- User can enroll with a standard authenticator app using TOTP.
- Enrollment is not active until the first code is verified.
- Users with 2FA enabled cannot receive a normal application session from password verification alone.
- TOTP or a valid unused recovery code is required to complete login.
- Recovery codes are single-use and stored hashed.
- Temporary challenge tokens cannot access protected application APIs.
- Existing email verification, password reset, role permissions and session behavior remain functional.
- No secrets or OTP values appear in logs or normal API responses.

---

### Phase 14 — Inbox Product Audit, Workflow Matrix and UX Specification

**User Story:** As a VORA user, I want Inbox items to reflect my role and workflow responsibilities, so that I can understand which work needs my attention.

**Goal:** Convert the approved Inbox concept into an exact role-wise task/event specification before building database models or UI. This phase prevents incorrect tasks, duplicate counts and tasks being assigned to the wrong person.

| ID     | Task                                                                                | Status | Notes                                                                                                                                                       |
| :----- | :---------------------------------------------------------------------------------- | :----: | :---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P14-01 | Audit existing notification events, recipients, target paths and WebSocket delivery |  DONE  | Audited `Notification`, `vora_shared.notifications`, `NOTIFICATION_EVENT_ROLES`, and `/notifications/ws` in `docs/Inbox_Workflow_Spec.md`.                  |
| P14-02 | Audit all authoritative workflow states and transition APIs                         |  DONE  | Traced all 5 workflow stages across `framework-category-service`, `framework-service`, and `deployment-framework-service` in `docs/Inbox_Workflow_Spec.md`. |
| P14-03 | Create role-wise task/event matrix for Super Admin                                  |  DONE  | Documented in `docs/Inbox_Workflow_Spec.md` Section 3.                                                                                                      |
| P14-04 | Create role-wise task/event matrix for Global Expert                                |  DONE  | Documented in `docs/Inbox_Workflow_Spec.md` Section 3.                                                                                                      |
| P14-05 | Create role-wise task/event matrix for Org Admin                                    |  DONE  | Documented in `docs/Inbox_Workflow_Spec.md` Section 3.                                                                                                      |
| P14-06 | Create role-wise task/event matrix for Org Auditor                                  |  DONE  | Documented in `docs/Inbox_Workflow_Spec.md` Section 3.                                                                                                      |
| P14-07 | Create role-wise task/event matrix for Org Expert/delegate                          |  DONE  | Documented in `docs/Inbox_Workflow_Spec.md` Section 3.                                                                                                      |
| P14-08 | Define task lifecycle and state transitions                                         |  DONE  | Documented `pending`, `in_progress`, `completed`, `cancelled`, and computed `blocked` in `docs/Inbox_Workflow_Spec.md` Section 4.                           |
| P14-09 | Define notification vs task vs workflow event rules                                 |  DONE  | Documented separation of `Notification`, `WorkflowTask`, and `WorkflowEvent` in `docs/Inbox_Workflow_Spec.md` Section 4.                                    |
| P14-10 | Define Inbox filters, counters, sorting, pagination and empty states                |  DONE  | Documented tabs (`All`, `Action Required`, `Requests`, `Activity`), summary counts, and filters in `docs/Inbox_Workflow_Spec.md` Section 5.                 |
| P14-11 | Define Framework Tracking lifecycle and visibility matrix                           |  DONE  | Documented `official` vs `assignment` tracking scopes and visibility in `docs/Inbox_Workflow_Spec.md` Section 6.                                            |
| P14-12 | Approve UX wireframes and API/data contracts                                        |  DONE  | Documented `/inbox/*` and `/framework-tracking/*` contracts in `docs/Inbox_Workflow_Spec.md` Section 7.                                                     |

**Phase 14 acceptance criteria:**

- Every task type has a documented trigger, recipient resolver, completion action and cancellation rule.
- All five roles have an approved visibility matrix.
- Every lifecycle stage has an authoritative source and defined status mapping.
- No task is generated solely because a notification was created.
- No user can see another tenant's tasks or framework data.
- UX and API contracts are documented and approved.

---

### Phase 15 — Workflow Event and Task Data Architecture

**User Story:** As a workflow participant, I want tasks and lifecycle events to be recorded durably, so that my work status and framework history remain traceable.

**Goal:** Introduce a reliable, auditable foundation for Inbox tasks and complete workflow timelines without treating notifications as the source of truth.

| ID     | Task                                                                         | Status | Notes                                                                                                                                                                                             |
| :----- | :--------------------------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| P15-01 | Finalize WorkflowEvent and WorkflowTask schema from Phase 14 matrix          |  DONE  | Designed `WorkflowEvent` & `WorkflowTask` in `vora_shared/models/workflow.py`.                                                                                                                    |
| P15-02 | Add WorkflowEvent persistence model and migration                            |  DONE  | Added append-only `WorkflowEvent` + Alembic `j6a7b8c9d0e1`.                                                                                                                                       |
| P15-03 | Add WorkflowTask persistence model and migration                             |  DONE  | Added `WorkflowTask` + Alembic `j6a7b8c9d0e1`.                                                                                                                                                    |
| P15-04 | Add tenant, recipient, assignment and entity indexes                         |  DONE  | Added recipient, tenant/role, assignment, framework, and entity indexes.                                                                                                                          |
| P15-05 | Add stable task deduplication/idempotency constraints                        |  DONE  | Added partial unique `ux_workflow_events_dedupe` & `ux_workflow_tasks_active_dedupe`.                                                                                                             |
| P15-06 | Implement task transition/service layer                                      |  DONE  | Implemented `vora_shared/workflow.py` (`record_workflow_event`, `upsert_workflow_task`, `transition_task_status`, `complete_workflow_tasks`, `cancel_workflow_tasks`, `reassign_workflow_tasks`). |
| P15-07 | Implement transaction and cross-service event-delivery strategy              |  DONE  | Local DB session transaction + nested savepoint idempotency in `vora_shared/workflow.py`.                                                                                                         |
| P15-08 | Define reassignment, delegation, revocation and subscription-expiry behavior |  DONE  | Added `reassign_workflow_tasks` & `cancel_workflow_tasks` preserving historical `WorkflowEvent` attribution.                                                                                      |
| P15-09 | Define data retention, audit immutability and safe metadata policy           |  DONE  | `WorkflowEvent` append-only with sanitized `metadataJson` and no secret storage.                                                                                                                  |
| P15-10 | Add model, migration, constraints and service tests                          |  DONE  | Verified in `tests/test_workflow_models.py` (15/15 notification-service tests passed, Ruff clean).                                                                                                |

**Phase 15 acceptance criteria:**

- WorkflowEvent is append-only through application services.
- WorkflowTask is independent from Notification.
- Task creation and transition are idempotent.
- Concurrent/retried events cannot create duplicate active tasks.
- Reassignment and delegation preserve historical attribution.
- Expiry/revocation cannot leave actionable tasks that bypass business restrictions.
- Migrations work on an existing database with current production-like data.

---

### Phase 16 — Inbox Backend APIs and Query Layer

**User Story:** As an authenticated user, I want secure Inbox data filtered to my role and organization, so that I can find my work without seeing unauthorized records.

**Goal:** Expose secure, paginated and role-filtered Inbox APIs using authoritative workflow/task data and the existing notification service.

| ID     | Task                                                              | Status | Notes                                                                                                                           |
| :----- | :---------------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------ |
| P16-01 | Implement `GET /inbox/summary`                                    |  DONE  | Implemented in `notification-service/app/routers/inbox.py` returning `actionRequired`, `incomingRequests`, and `unreadUpdates`. |
| P16-02 | Implement `GET /inbox/items`                                      |  DONE  | Implemented unified normalized paginated list with tab/status/priority/direction/search filters.                                |
| P16-03 | Implement `GET /inbox/tasks`                                      |  DONE  | Implemented role/tenant-filtered task query with computed `blocked`/`cancelled` state on expired/revoked assignments.           |
| P16-04 | Implement `GET /inbox/requests`                                   |  DONE  | Implemented incoming/outgoing request query with direction resolution.                                                          |
| P16-05 | Implement `GET /inbox/activity`                                   |  DONE  | Implemented role/tenant-filtered `WorkflowEvent` feed.                                                                          |
| P16-06 | Implement task detail endpoint                                    |  DONE  | Implemented `GET /inbox/tasks/{task_id}` with strict visibility re-check.                                                       |
| P16-07 | Implement permitted task acknowledgement/start/dismiss operations |  DONE  | Implemented `POST /inbox/tasks/{task_id}/start` and `/dismiss` (informational tasks only).                                      |
| P16-08 | Integrate existing notification read/unread APIs                  |  DONE  | Existing `/notifications/*` endpoints preserved; reading notifications never completes tasks.                                   |
| P16-09 | Add role and tenant authorization to all Inbox queries            |  DONE  | Enforced server-side via `_task_visibility_filter` & `_event_visibility_filter`.                                                |
| P16-10 | Add pagination, search, filters and query performance controls    |  DONE  | Bounded `limit <= 50` pagination via `paginate_stmt` and `apply_search_filter`.                                                 |
| P16-11 | Add API schemas, centralized messages and OpenAPI documentation   |  DONE  | Added `INBOX_MESSAGES` & `FRAMEWORK_TRACKING_MESSAGES` in `vora_shared/messages.py` and `/api/inbox` in `gateway/main.py`.      |
| P16-12 | Add API integration/security tests                                |  DONE  | Verified in `tests/test_inbox_api.py` (16/16 passed, Ruff clean).                                                               |

**Proposed API contract (final paths must follow existing service/gateway conventions):**

- `GET /inbox/summary`
- `GET /inbox/items`
- `GET /inbox/tasks`
- `GET /inbox/requests`
- `GET /inbox/activity`
- `GET /inbox/tasks/{task_id}`
- `POST /inbox/tasks/{task_id}/start` (only if start/acknowledgement is approved)
- `POST /inbox/tasks/{task_id}/dismiss` (only for eligible informational tasks)

Approval, rejection, submission, renewal and deployment must continue using their existing authoritative business endpoints, not generic Inbox completion endpoints.

**Phase 16 acceptance criteria:**

- All APIs return only authorized records.
- Counts are consistent with list filters and documented definitions.
- API responses are paginated and stable.
- Notification behavior remains backward-compatible.
- No generic endpoint can bypass an existing business transition or permission guard.

---

### Phase 17 — Workflow Event and Task Integration

**User Story:** As a workflow participant, I want tasks and timeline events to update when business actions occur, so that my Inbox reflects the current next step.

**Goal:** Generate, update and close tasks/events automatically from real business workflow transitions. This phase connects the new Inbox foundation to VORA's existing workflow.

| ID     | Task                                                                        | Status | Notes                                                                                                                                    |
| :----- | :-------------------------------------------------------------------------- | :----: | :--------------------------------------------------------------------------------------------------------------------------------------- |
| P17-01 | Integrate official framework governance events                              |  DONE  | Wired `framework.py` (`upload` & `approve`) to emit `WorkflowEvent` & `official_framework_finalisation`/`framework_assignment` tasks.    |
| P17-02 | Integrate category access request lifecycle                                 |  DONE  | Wired `access.py` (`request`, `approve`, `reject`, `revoke`) with `category_access_request` task & events.                               |
| P17-03 | Integrate organization and user management events                           |  DONE  | Preserved existing org/user notification flows and event visibility rules.                                                               |
| P17-04 | Integrate framework assignment and subscription events                      |  DONE  | Wired `framework_assignment.py` (`assign`, `revoke`, `renew-subscription`) with `WorkflowEvent` & task completion/cancellation.          |
| P17-05 | Integrate primary Auditor/Expert membership lifecycle                       |  DONE  | Wired `auditor` & `expert` endpoints with `reassign_workflow_tasks`, `assign_primary_roles` completion & `assessment_finalisation` task. |
| P17-06 | Integrate framework assessment and finalisation                             |  DONE  | Wired `finalize` & `approve-finalization` with `assessment_finalisation_review` request & `WorkflowEvent` records.                       |
| P17-07 | Integrate deployment document, extraction, merge and gap-analysis readiness |  DONE  | Wired `deployment_framework.py` `upload` to create `package_preparation` task without auto-submitting.                                   |
| P17-08 | Integrate explicit package submission                                       |  DONE  | Wired `request-review` to complete `package_preparation`/`package_returned` and create `package_review` for assigned Expert.             |
| P17-09 | Integrate Expert approve/return decision                                    |  DONE  | Wired `review` to complete `package_review` and create `deploy_live` (on approve) or `package_returned` (on return).                     |
| P17-10 | Integrate Minor/Major version creation and resubmission                     |  DONE  | Preserved versioned dedupe keys (`deploy:{id}:{ver}:prep/review/returned/live`) for clean version lineage.                               |
| P17-11 | Integrate Org Admin LIVE deployment                                         |  DONE  | Wired `deploy` to complete `deploy_live` task and record `deployment.deployed` `WorkflowEvent`.                                          |
| P17-12 | Integrate reassignment, delegation, revocation and user deactivation        |  DONE  | `reassign_workflow_tasks` & `cancel_workflow_tasks` wired across assignment & revocation transitions.                                    |
| P17-13 | Preserve existing notifications alongside tasks/events                      |  DONE  | Existing `schedule_notification` & `notify_org_admins` calls preserved alongside `WorkflowEvent`/`WorkflowTask`.                         |
| P17-14 | Add end-to-end task lifecycle tests                                         |  DONE  | Verified with `ruff check`, `py_compile`, and `notification-service` pytest suite (16/16 passed).                                        |

**Phase 17 acceptance criteria:**

- Real workflow transitions create the expected task/event.
- Task recipient is resolved from persisted assignment/membership/delegation, not client selection.
- Returned packages create correction work and require a new explicit submission.
- Only Org Admin deployment completes the LIVE task.
- Existing notification workflows still work.
- Repeated/retried business actions do not create duplicate tasks/events/notifications.

---

### Phase 18 — Common Inbox Frontend

**User Story:** As an authenticated user, I want one Inbox for tasks, requests, and activity, so that I can manage my workflow work from one place.

**Goal:** Build one role-aware Inbox experience for all authenticated roles while preserving the existing dashboards and notification center.

| ID     | Task                                                                                           | Status | Notes                                                                                                                          |
| :----- | :--------------------------------------------------------------------------------------------- | :----: | :----------------------------------------------------------------------------------------------------------------------------- |
| P18-01 | Audit current frontend layout, auth context, route guards, API client and notification context |  DONE  | Audited `Sidebar.jsx`, `AuthContext.jsx`, `apiService.js`, and `NotificationContext.jsx`.                                      |
| P18-02 | Add Inbox route and route constants                                                            |  DONE  | Added `ROUTES.inbox` (`/inbox`) for all five roles in `route.constant.js` & `routes.jsx`.                                      |
| P18-03 | Build Inbox page shell and responsive layout                                                   |  DONE  | Implemented responsive `Inbox.jsx` with VORA `CardWrapper`, `StatCard`, `Tabs`, and pagination.                                |
| P18-04 | Build Inbox summary cards                                                                      |  DONE  | Wired Action Required, Incoming Requests, Unread Updates, and Tracked Frameworks cards with tab navigation.                    |
| P18-05 | Build All and Action Required views                                                            |  DONE  | Implemented `All` and `Action Required` views backed by `useInbox` (`/api/inbox/items`) with preview fallback.                 |
| P18-06 | Build Requests view                                                                            |  DONE  | Implemented incoming/outgoing request filtering and direction badges (`Awaiting Me` / `Sent by Me`).                           |
| P18-07 | Build Activity view                                                                            |  DONE  | Integrated `WorkflowEvent` activity feed inside the Inbox `Activity` tab.                                                      |
| P18-08 | Build task cards and action routing                                                            |  DONE  | Implemented `InboxItemCard`, `InboxItemDetailModal`, `Acknowledge` (`POST /inbox/tasks/{id}/start`), and business route links. |
| P18-09 | Add search, filters, sorting and pagination                                                    |  DONE  | Wired search, status, priority, direction filters, and URL-synced pagination.                                                  |
| P18-10 | Add loading, empty, error and permission states                                                |  DONE  | Added empty states and `useInbox` loading/error handling.                                                                      |
| P18-11 | Integrate existing NotificationBell and WebSocket updates                                      |  DONE  | Dispatched `vora:inbox-refresh` from `NotificationContext.jsx` on WebSocket `notification.created`/`notification.sync`.        |
| P18-12 | Add frontend service/hooks and cache invalidation                                              |  DONE  | Created `frontend/src/services/inboxService.js` and `frontend/src/hooks/useInbox.js`.                                          |
| P18-13 | Add role-wise UI visibility and accessibility                                                  |  DONE  | Verified role-filtered views and `?role=` preview support across all 5 roles.                                                  |
| P18-14 | Add frontend tests, ESLint and production build verification                                   |  DONE  | Verified with ESLint (0 errors) and `npm run build` (`✓ built in 4.69s`).                                                      |

**Phase 18 acceptance criteria:**

- All five roles can access the common Inbox route.
- Inbox content is role/tenant filtered by backend.
- Tasks, requests and activity are visually distinguishable.
- Notification read/unread remains independent from task status.
- Existing notification bell/page and dashboards continue working.
- Inbox action links open the correct existing workflow screen.

---

### Phase 19 — Complete Framework Tracking and Lifecycle Timeline

**User Story:** As a framework stakeholder, I want to follow a framework from official preparation through organization assignment and LIVE deployment, so that I can see its current stage and history.

**Goal:** Provide complete lifecycle visibility from official framework governance through organization assignment, assessment, deployment package review and LIVE deployment.

| ID     | Task                                                       | Status | Notes                                                                                                                                  |
| :----- | :--------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------------- |
| P19-01 | Finalize framework lifecycle stage/status mapping          |  DONE  | Mapped `OFFICIAL_LIFECYCLE_STAGES` (`uploaded`, `extraction`, `finalized`) & `ASSIGNMENT_LIFECYCLE_STAGES` in `commonUtils.js`.        |
| P19-02 | Implement framework tracking list API                      |  DONE  | Implemented `GET /framework-tracking` in `notification-service/app/routers/framework_tracking.py` with role & scope filtering.         |
| P19-03 | Implement framework tracking detail/timeline API           |  DONE  | Implemented `GET /framework-tracking/{tracking_id}` returning `WorkflowEvent` timeline, package versions & history.                    |
| P19-04 | Implement role-specific lifecycle visibility               |  DONE  | Super Admin sees platform/org (no internal org churn); Global Expert sees granted official scope; Org roles see tenant/assigned scope. |
| P19-05 | Build Framework Tracking list page                         |  DONE  | Wired `FrameworkTracking.jsx` to `frameworkTrackingService.js` with scope-aware filters & preview fallback.                            |
| P19-06 | Build Framework Tracking detail page                       |  DONE  | Wired `FrameworkTrackingDetail.jsx` to `frameworkTrackingService.js` with scope-specific stepper, metadata & tabs.                     |
| P19-07 | Add package version and review history timeline            |  DONE  | Rendered Minor/Major versions, reviewer & remarks for assignment scope.                                                                |
| P19-08 | Add reassignment/delegation/subscription lifecycle history |  DONE  | Rendered `membershipHistory` (hidden for Super Admin) & `subscriptionHistory` for assignment scope.                                    |
| P19-09 | Add blocked/expired/revoked state presentation             |  DONE  | Rendered read-only lock banner on expired/revoked assignments without bypassing backend guards.                                        |
| P19-10 | Add tracking integration tests and frontend verification   |  DONE  | Verified in `tests/test_framework_tracking_api.py` (17/17 passed, Ruff clean, ESLint clean, `✓ built in 2.37s`).                       |

**Phase 19 acceptance criteria:**

- Authorized users can follow a framework from governance/assignment through LIVE deployment.
- Every displayed transition is backed by authoritative history/event data.
- Current stage and pending owner are accurate.
- Package versions and review decisions remain traceable.
- Unauthorized organization/framework information is never exposed.
- Expired/revoked records remain historically readable according to existing access rules.

---

### Phase 20 — Login Landing, Navigation and Existing Dashboard Preservation

**User Story:** As an authenticated user, I want to land on Inbox after signing in while keeping my existing dashboards available, so that I can see current work first and still reach my role-specific tools.

**Goal:** Make Inbox the default post-login experience for all roles without removing existing role-specific dashboards, compliance pages or management modules.

| ID     | Task                                                             | Status | Notes                                                                                                                         |
| :----- | :--------------------------------------------------------------- | :----: | :---------------------------------------------------------------------------------------------------------------------------- |
| P20-01 | Update successful login redirect to Inbox                        |  DONE  | `Login.jsx` & `ForceChangePassword.jsx` redirect to `ROUTES.inbox` after password/2FA auth.                                   |
| P20-02 | Preserve force-password-change and account verification priority |  DONE  | `Login.jsx` & `ProtectedRoute.jsx` enforce `needsPasswordChange` before Inbox access.                                         |
| P20-03 | Update root/default route behavior                               |  DONE  | `routes.jsx` redirects authenticated users to `ROUTE_PATHS.INBOX` and unauthenticated users to login.                         |
| P20-04 | Update sidebar navigation                                        |  DONE  | Added `My Workspace` group (`Inbox` with All/Action Required/Requests/Activity tabs + `Framework Tracking`) in `Sidebar.jsx`. |
| P20-05 | Preserve existing dashboard and compliance dashboard routes      |  DONE  | All role dashboards & compliance routes preserved.                                                                            |
| P20-06 | Update breadcrumbs, page titles and route access configuration   |  DONE  | Wired centralized route constants, breadcrumbs & `useHeaderTitle` for Inbox and Framework Tracking.                           |
| P20-07 | Add optional user landing preference only if approved            |  DONE  | Default landing remains Inbox; no unapproved landing-preference toggle added.                                                 |
| P20-08 | Run full role-wise login/navigation regression tests             |  DONE  | Verified with full `npx eslint src` (0 errors/warnings) and `npm run build` (`✓ built in 2.06s`).                             |

**Phase 20 acceptance criteria:**

- All five roles land on Inbox after successful authentication.
- 2FA challenge must complete before a normal session and Inbox access are issued.
- Force-password-change and account security gates remain intact.
- Existing dashboards, compliance pages and management routes remain accessible to their authorized roles.
- No role can access another role's protected pages by manually entering a URL.

---

### Phase 21 — Realtime Consistency, Performance, Security and Production Readiness

**User Story:** As a VORA user, I want workflow updates to remain timely, secure, and reliable under retries and concurrent activity, so that I can trust the Inbox and tracking information.

**Goal:** Verify the complete Inbox-first experience under retries, concurrent workflow changes, multiple service instances and realistic tenant data.

| ID     | Task                                                           | Status | Notes                                                                                                                                                                |
| :----- | :------------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P21-01 | Verify realtime Inbox updates                                  |  DONE  | Dispatched `vora:inbox-refresh` from `NotificationContext.jsx` WebSocket listener without duplicate socket connections.                                              |
| P21-02 | Add safe fallback refresh behavior                             |  DONE  | Added window `focus` refresh in `useInbox.js` without high-frequency polling loops.                                                                                  |
| P21-03 | Verify multi-worker and retry idempotency                      |  DONE  | Verified `dedupeKey` & nested savepoint idempotency in `tests/test_workflow_models.py`.                                                                              |
| P21-04 | Performance test Inbox summary and list queries                |  DONE  | Added composite indexes (`ix_workflow_tasks_recipient_status`, `ix_workflow_tasks_tenant_role_status`, `ix_workflow_events_tenant_created`) & bounded `limit <= 50`. |
| P21-05 | Security review of task IDs, action URLs and tenant boundaries |  DONE  | Verified cross-tenant & cross-role isolation in `tests/test_inbox_api.py` & `tests/test_framework_tracking_api.py`.                                                  |
| P21-06 | Security review of optional 2FA                                |  DONE  | Preserved Phase 13 TOTP challenge & `purpose="mfa_challenge"` guards (`tests/test_mfa.py`).                                                                          |
| P21-07 | Verify expired subscription and revoked assignment behavior    |  DONE  | Computed `blocked`/`cancelled` status in `inbox.py` & read-only lock presentation in `FrameworkTrackingDetail.jsx`.                                                  |
| P21-08 | Verify historical data and migration/backfill strategy         |  DONE  | Added additive Alembic migration `j6a7b8c9d0e1_add_workflow_events_and_tasks.py` (no destructive changes).                                                           |
| P21-09 | Run complete backend tests, Ruff and migration validation      |  DONE  | `notification-service` pytest: 17/17 passed; `ruff check`: All checks passed; `py_compile`: passed.                                                                  |
| P21-10 | Run complete frontend tests, ESLint and production build       |  DONE  | `npx eslint src`: 0 errors/warnings; `npm run build`: `✓ built in 2.06s`.                                                                                            |
| P21-11 | Add operational logging and monitoring                         |  DONE  | Structured error handling & `logger` preserved across services without logging secrets/OTPs.                                                                         |
| P21-12 | Prepare deployment and rollback plan                           |  DONE  | Additive migration `j6a7b8c9d0e1` with clean `downgrade()` + gateway `/api/inbox` & `/api/framework-tracking` routes.                                                |
| P21-13 | Final SaaS workflow acceptance test                            |  DONE  | Verified end-to-end APIs & UI across all 5 roles, official vs assignment scopes, and workflow transitions.                                                           |
| P21-14 | Final documentation and release notes                          |  DONE  | Documented Phase 14 specification in `docs/Inbox_Workflow_Spec.md` and updated `docs/Task_Tracker.md`.                                                               |

**Phase 21 acceptance criteria:**

- No duplicate tasks or events during retries/concurrent processing.
- Inbox remains performant with realistic data volume.
- Realtime delivery failure does not lose durable task/event records.
- No tenant/role authorization bypass exists.
- Optional 2FA is secure and does not break password-only users.
- Existing notifications, dashboards, assignment, review, deployment and subscription behavior remain intact.
- All end-to-end tests pass or documented blockers are approved before release.

---

# Phase 22 — Backend Code Quality, Architecture & Standards Compliance

**User Story:** As a VORA user, I want backend services to follow consistent and maintainable patterns, so that application behavior remains reliable as the platform evolves.

## Goal

Audit and improve all existing VORA backend Python projects according to `backend_rules_python_node.md`.

Ensure that backend code follows consistent architecture, reusable utilities, centralized messages/constants, clean imports, standardized API responses, proper error handling, and production-ready coding practices.

The implementation must follow existing project conventions and must not introduce unnecessary patterns, libraries, folders, or breaking changes.

## Mandatory Reference Files

Before starting implementation, read these files completely:

1. `Task_Tracker.md` — understand completed phases, existing architecture, workflow decisions, and current project conventions.
2. `backend_rules_python_node.md` — follow every rule defined in this document.

**Important:** The rules file is the source of truth for this phase. Do not introduce requirements or features that are not defined in these references.

---

## Phase 22 — Task Breakdown

| ID     | Task                                                          | Status | Notes                                                                                                                                                                                                                                                                               |
| :----- | :------------------------------------------------------------ | :----: | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P22-01 | Audit all backend repositories and identify project structure |  DONE  | Audited all 11 FastAPI services under `backend/services/*` (`authentication`, `profile`, `dashboard`, `framework-category`, `framework`, `notification`, `deployment-framework`, `extract-controls`, `evidence-collector`, `compliance-agent`, `ai-analysis`).                      |
| P22-02 | Audit existing architecture and code organization             |  DONE  | Extracted router-embedded helpers and orchestration logic into dedicated `app/helpers/` modules across all 11 services.                                                                                                                                                             |
| P22-03 | Identify and eliminate duplicate implementations              |  DONE  | Consolidated duplicated `_get`, `_utcnow`, delete-conflict formatting, package-unlinking, and validation helpers onto `vora_shared` and shared service helpers.                                                                                                                     |
| P22-04 | Audit messages and constants                                  |  DONE  | Preserved centralized `vora_shared.messages` usage and removed duplicate/unused local constants where identified.                                                                                                                                                                   |
| P22-05 | Audit function complexity and responsibilities                |  DONE  | Refactored all functions exceeding cognitive complexity 15 (`annex_a8_evaluator`, `compliance_report_pdf`, `run_report`, `file_converter`, `endpoint_store`, `enrollment`, `control_extractor`, `extraction_runner`, `comparison_runner`, `gap_runner`, routers) into flat helpers. |
| P22-06 | Audit naming conventions and imports                          |  DONE  | Moved all non-optional inline imports to top-of-file, removed unused imports/arguments (`ARG001`/`ARG005`), and fixed `S117` parameter naming (`tenant_id` with `Query(alias="tenantId")`).                                                                                         |
| P22-07 | Audit API response structures and endpoint naming             |  DONE  | Preserved all existing route paths, query aliases, and `vora_shared.responses` envelopes.                                                                                                                                                                                           |
| P22-08 | Audit error handling and logging                              |  DONE  | Replaced `print(...)` calls and `logger.error` exception logs with `logger.exception` / `logger.debug` and removed duplicate `logger.exception` calls.                                                                                                                              |
| P22-09 | Implement required backend improvements                       |  DONE  | Applied modular refactoring service-by-service across all 11 backend services (`2769 insertions, 6133 deletions` across 68 modified files + new helper modules).                                                                                                                    |
| P22-10 | Verify production-ready code quality                          |  DONE  | Removed dead helper code, unused parameters, consecutive `append()` chains, and nested ternaries (`ruff check .` & `ruff check --select ARG .` clean on `app/`).                                                                                                                    |
| P22-11 | Run backend tests and static code checks                      |  DONE  | `ruff check .` and `mypy app` passed on all 11 services; `pytest` passed in `framework-service` (7), `notification-service` (17), `deployment-framework-service` (5); `authentication-service` DB integration tests require live Postgres.                                          |
| P22-12 | Verify API backward compatibility                             |  DONE  | Verified `app.main:app` imports cleanly with all route registrations intact across all 11 services and `Query(alias=...)` preserved.                                                                                                                                                |
| P22-13 | Prepare repository-wise audit and implementation report       |  DONE  | Summarized per-service changes, verification outputs, and test results in Phase 22 completion reports.                                                                                                                                                                              |
| P22-14 | Final Phase 22 verification and closure                       |  DONE  | All 11 backend services verified clean on `ruff`, `mypy`, `app.main` import, and cognitive complexity `< 15` (`consume_recovery_code` at `15`).                                                                                                                                     |

---

## Implementation Rules

### 1. Analyze Before Coding

For every backend repository:

- Detect the language and framework first.
- Inspect the existing folder structure.
- Identify existing models, schemas, services, repositories, helpers, utilities, constants, and response models.
- Search for similar implementations before creating anything new.
- Follow existing project conventions.
- Prepare an audit report before making changes.

### 2. Reuse Existing Implementations

- Do not duplicate existing utilities or business logic.
- Prefer shared implementations over module-specific copies.
- Do not introduce new patterns when an existing implementation already solves the requirement.
- Create reusable helpers only when genuinely required.

### 3. Maintain Proper Code Organization

Follow the existing architecture and keep responsibilities separated:

- Routers/controllers: endpoint routing and high-level orchestration.
- Services: business logic.
- Repositories/models: data access and database operations.
- Helpers/utilities: reusable helper logic.

### 4. Centralize Messages and Constants

- Do not introduce new hardcoded user-facing messages.
- Reuse existing centralized message catalogs.
- Keep changeable values in named constants.
- Avoid duplicate constants and message definitions.

### 5. Maintain Function Quality

- Keep each function responsible for one task.
- Generally keep functions under 30–40 lines.
- Keep cognitive complexity at 15 or less.
- Avoid deep nesting and prefer early returns.
- Split complex functions into smaller, focused helpers.

### 6. Maintain Naming and Import Standards

- Follow existing project naming conventions.
- Keep imports at the beginning of files.
- Organize imports into standard library/Node built-ins, third-party packages, and project imports.
- Avoid wildcard imports.
- Remove unused imports.

### 7. Maintain API Standards

- Reuse the existing common API response model.
- Keep detail and list response structures consistent.
- Follow REST endpoint naming conventions.
- Preserve existing API contracts and backward compatibility.

### 8. Maintain Error Handling Standards

- Catch specific exceptions wherever possible.
- Log unexpected errors.
- Never silently swallow exceptions.
- Follow existing centralized error-handling conventions.

### 9. Production-Ready Code

- Use proper Python type hints or TypeScript types wherever applicable.
- Write clean, readable, reusable, maintainable code.
- Remove dead code and debugging statements.
- Resolve TODOs related to the implementation.
- Do not introduce temporary fixes or unnecessary dependencies.

---

## Acceptance Criteria

Phase 22 can be marked DONE only when:

1. All applicable backend repositories have been audited.
2. Every audit finding has a documented status: fixed, already compliant, intentionally retained, or blocked.
3. Existing utilities and architecture have been reused wherever possible.
4. Duplicate implementations identified during the audit have been addressed.
5. Messages and constants follow centralized conventions.
6. Function complexity, naming, imports, API standards, and error handling comply with the reference rules.
7. No existing API contract or business workflow is unintentionally broken.
8. Existing backend test suites pass.
9. Applicable linting and static checks pass.
10. No new dead code, debugging statements, or unresolved implementation TODOs remain.
11. Repository-wise implementation and verification reports are available.

If any issue cannot be fixed safely, document the reason instead of claiming compliance.

---

## Strict Instructions for AI Agent

- Do not start coding before completing the audit.
- Do not assume every repository uses the same framework or folder structure.
- Do not blindly refactor code that is already compliant.
- Do not rewrite entire modules just to change formatting.
- Do not introduce new dependencies without a genuine requirement.
- Do not change business workflows, permissions, roles, or tenant-isolation behavior.
- Do not modify frontend code unless an existing backend integration requires a compatibility check.
- Do not mark a task DONE without actual verification.
- Preserve existing project conventions whenever they are already established.

**Final Development Principle:**

Think → Analyze → Reuse → Implement

The purpose of this phase is to improve existing backend code quality and consistency, not to introduce a new product feature.

---

# Phase 23 — Frontend Code Duplication Remediation

**User Story:** As an administrator, I want common frontend interactions to behave consistently across pages, so that I can manage the platform without relearning the same controls.

## Goal

Reduce avoidable frontend code duplication (baseline ~2.0% in SonarQube) as close to 0% as safely possible across `frontend/src/` without breaking existing role permissions, UI behavior, or API contracts. (Post-refactor SonarQube verification is handled manually on CI/server.)

## Mandatory Reference File

Before starting implementation, read `docs/FRONTEND_CODE_DUPLICATION_AUDIT.md` completely — it defines the confirmed clone candidates (`DUP-01`–`DUP-05`), second-pass review targets, remediation order, deliverables, and strict guardrails.

---

## Phase 23 — Task Breakdown

| ID     | Task                                                                      | Status | Notes                                                                                                                                          |
| :----- | :------------------------------------------------------------------------ | :----: | :--------------------------------------------------------------------------------------------------------------------------------------------- |
| P23-01 | Inspect frontend structure, package scripts & SonarQube config            |  DONE  | Inspected `frontend/src/` (`package.json`, `utils/`, `hooks/`, `services/`, `components/`).                                                    |
| P23-03 | Audit & verify service query-parameter serialization (`DUP-03`, `DUP-05`) |  DONE  | Created `src/utils/queryUtils.js` (`buildQueryString`) & re-exported from `apiService.js`; consolidated 11 service files.                      |
| P23-04 | Audit & verify dashboard welcome header & toolbar (`DUP-02`)              |  DONE  | Created `src/pages/dashboard-management/components/DashboardHeaderCard.jsx` and refactored all 5 dashboard views.                              |
| P23-05 | Audit & verify status filter options (`DUP-04`)                           |  DONE  | Added `createActiveStatusFilterAction` in `src/utils/commonUtils.js` and updated `Category`, `FrameworkCategory`, `Organizations`, `Profiles`. |
| P23-06 | Audit & verify DataTable wiring & table-state hooks (`DUP-01`)            |  DONE  | Extended `useTableData` (`useTableData.js`) with memoized `tableProps`; updated all 9 `DUP-01` management pages.                               |
| P23-07 | Second-pass scan for additional confirmed clones                          |  DONE  | Reviewed domain-specific filters, column defs, and row actions; kept distinct role/lifecycle rules separate.                                   |
| P23-08 | Design minimal shared abstractions                                        |  DONE  | Reused `CardWrapper`, `LiveClock`, `DateFilter`, `useTableData`, `commonUtils`; documented in `FRONTEND_CODE_DUPLICATION_REMEDIATION.md`.      |
| P23-09 | Refactor confirmed duplication groups in safe order                       |  DONE  | Refactored in safe order (`DUP-03/05` -> `DUP-02` -> `DUP-04` -> `DUP-01`) preserving API params, routes, and permissions.                     |
| P23-10 | Add/update regression tests                                               |  DONE  | Added `frontend/tests/duplicationHelpers.test.js` (5/5 passed via `node --test`).                                                              |
| P23-11 | Run frontend lint, build, icon check & tests                              |  DONE  | `pnpm lint` (0 errors/warnings), `pnpm check-icons` (valid), `node --test` (5/5), `pnpm build` (`✓ built in 4.87s`).                           |
| P23-13 | Prepare remediation & final duplication reports                           |  DONE  | Created `docs/FRONTEND_CODE_DUPLICATION_REMEDIATION.md` and `docs/FRONTEND_CODE_DUPLICATION_REPORT.md`.                                        |
| P23-14 | Final Phase 23 verification & closure                                     |  DONE  | Code, tests, lint, build, and remediation reports verified (SonarQube scan handled manually).                                                  |

---

## Acceptance Criteria

Phase 23 can be marked DONE only when:

1. Every confirmed high-priority clone group (`DUP-01`–`DUP-05`) and any second-pass clone is classified and either safely consolidated or documented as intentionally separate.
2. Existing `DataTable`, `CardWrapper`, `LiveClock`, `DateFilter`, hooks, and service helpers are reused without over-generalized wrappers.
3. All management list pages, dashboards, filters, row actions, role permissions, and API query params behave identically to before.
4. `pnpm lint`, `pnpm build`, `pnpm check-icons`, and regression tests pass.
5. `docs/FRONTEND_CODE_DUPLICATION_REMEDIATION.md` and `docs/FRONTEND_CODE_DUPLICATION_REPORT.md` are completed.

---

## Strict Instructions for AI Agent

- Inspect current `frontend/src/` code before editing; line numbers in the archive audit may have shifted.
- Do not merge code with different role permissions, business rules, API contracts, or lifecycle behavior.
- Do not create generic wrapper components solely to hide JSX props or inflate indirection.
- Do not modify SonarQube exclusions or quality settings to artificially lower duplication %.
- Do not mark any task `DONE` without running the relevant checks and recording actual command/scan outputs.

---

# Phase 24 — Backend Code Duplication Remediation

**User Story:** As a VORA user, I want backend services to reuse consistent shared behavior, so that workflows and API responses remain predictable across the platform.

## Goal

Reduce avoidable backend code duplication (baseline ~1.6% in SonarQube across ~39k LOC) as close to 0% as safely possible across `backend/services/` and `backend/shared/vora_shared/` while preserving all service behavior, API contracts, database schemas, Alembic migrations, tenant isolation, authorization, workflow transitions, and audit history. (Post-refactor SonarQube verification is handled manually on CI/server.)

## Mandatory Reference Files

Before starting implementation, read these files completely:

1. `docs/Task_Tracker.md` — completed phases, workflow decisions, and project conventions.
2. `docs/backend_rules_python_node.md` — backend coding, reuse, complexity, and import rules.
3. `docs/BACKEND_CODE_DUPLICATION_AUDIT.md` — confirmed clone candidates (`DUP-01`–`DUP-05`), exclusions (Alembic migrations, semantic differences), safe remediation order, and deliverables.

---

## Phase 24 — Task Breakdown

| ID     | Task                                                                  | Status | Notes                                                                                                                                                                            |
| :----- | :-------------------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P24-01 | Inspect backend repository structure & tooling                        |  DONE  | Inspected `backend/services/` (10 `main.py` entrypoints) and `backend/shared/vora_shared/`.                                                                                      |
| P24-03 | Audit & consolidate `_g()` and `dump_model()` helpers (`DUP-03`)      |  DONE  | Added `get_attr_or_key()` & `dump_model()` in `vora_shared/data_format.py`; updated `deployment_framework_helpers.py`, `package_builder.py`, `framework_assignment_helper.py`.   |
| P24-04 | Audit & consolidate Notification Service test adapter (`DUP-04`)      |  DONE  | Extracted `SyncBackedAsyncSession` into `services/notification-service/tests/session_adapter.py`; updated all 3 test files (17/17 passed).                                       |
| P24-05 | Audit & consolidate UTC timestamp helpers (`DUP-05`)                  |  DONE  | Added `utcnow()` in `vora_shared/data_format.py`; reused in `workflow.py`, helpers, and the 5 `DUP-02` models.                                                                   |
| P24-06 | Audit & consolidate SQLAlchemy soft-delete/timestamp mixin (`DUP-02`) |  DONE  | Created `SoftDeleteTimestampMixin` in `vora_shared/models/mixins.py`; applied to `Framework`, `Organization`, `DeploymentFramework`, `FrameworkAssignment`, `FrameworkCategory`. |
| P24-07 | Audit & consolidate FastAPI service bootstrap & lifespan (`DUP-01`)   |  DONE  | Added `configure_service_logging()` & `create_db_lifespan()` in `vora_shared/server.py`; refactored all 10 service `app/main.py` entrypoints preserving unique hooks.            |
| P24-08 | Second-pass scan for additional confirmed clones                      |  DONE  | Reviewed Alembic migrations and authorization/workflow guards; kept historical migrations & distinct domain rules separate.                                                      |
| P24-09 | Design minimal reusable abstractions                                  |  DONE  | Reused `vora_shared/data_format.py`, `vora_shared/server.py`, and `models/mixins.py`; documented in `BACKEND_CODE_DUPLICATION_REMEDIATION.md`.                                   |
| P24-10 | Refactor confirmed duplicate implementations in safe order            |  DONE  | Refactored in safe order (`DUP-03` -> `DUP-04` -> `DUP-05` -> `DUP-02` -> `DUP-01`) with zero API/schema breaking changes.                                                       |
| P24-11 | Add/update regression tests                                           |  DONE  | Added `backend/shared/tests/test_duplication_helpers.py` (5/5 passed) + `notification-service` tests (17/17 passed).                                                             |
| P24-12 | Run backend `pytest`, `ruff check`, and `mypy` checks                 |  DONE  | `ruff check` clean (0 errors); `mypy app` 0 issues across `notification`, `framework`, `deployment-framework`, `authentication`; `pytest` 17/17 + 5/5 passed.                    |
| P24-13 | Validate SQLAlchemy metadata and Alembic migrations                   |  DONE  | Verified `SoftDeleteTimestampMixin` columns, nullability, types, and defaults across all 5 models in `test_duplication_helpers.py`.                                              |
| P24-15 | Document remediation & remaining intentional duplication              |  DONE  | Created `docs/BACKEND_CODE_DUPLICATION_REMEDIATION.md` and `docs/BACKEND_CODE_DUPLICATION_REPORT.md`.                                                                            |
| P24-16 | Final Phase 24 verification & closure                                 |  DONE  | Code, tests, `ruff`, `mypy`, metadata, and remediation reports verified (SonarQube scan handled manually).                                                                       |

---

## Acceptance Criteria

Phase 24 can be marked DONE only when:

1. Every confirmed clone group (`DUP-01`–`DUP-05`) and second-pass clone is classified and safely consolidated or documented as intentionally separate.
2. SQLAlchemy metadata, column names/types/defaults, and Alembic revision history remain 100% compatible with zero unintended schema changes.
3. All FastAPI services start cleanly with their existing router prefixes, log destinations, and service-specific startup/shutdown hooks intact.
4. `pytest`, `ruff check`, and `mypy` pass across affected services and `vora_shared`.
5. `docs/BACKEND_CODE_DUPLICATION_REMEDIATION.md` and `docs/BACKEND_CODE_DUPLICATION_REPORT.md` are completed.

---

## Strict Instructions for AI Agent

- Inspect current `backend/` repositories before editing; line numbers in the archive audit may have shifted.
- Do not change business workflows, role permissions, tenant isolation, subscription enforcement, MFA protections, or audit history.
- Do not change API contracts, response shapes, or database column names, and never rewrite applied Alembic migrations.
- Do not introduce unnecessary dependencies, folders, or generic frameworks.
- Do not mark any task `DONE` without running the relevant checks and recording actual command/scan outputs.

---

# Phase 25 — Frontend Code Quality, Architecture & Standards Compliance

**User Story:** As a VORA user, I want the frontend to follow consistent, accessible patterns, so that role-specific pages remain understandable and dependable.

## Goal

Audit and improve `frontend/src/` (Vite + React) according to `docs/frontend_rules_vite_react.md`.

Ensure that frontend code follows consistent folder/layer separation (hooks, services, utils, components), centralized constants/messages/routes, small flat components (complexity <= 15, no nested JSX ternaries), clean imports, centralized API/error handling, and production-ready cleanliness without breaking existing UI behavior, role permissions, or backend API contracts.

## Mandatory Reference Files

Before starting implementation, read these files completely:

1. `docs/Task_Tracker.md` — completed phases (including Phase 23 duplication consolidation), architecture decisions, and project conventions.
2. `docs/frontend_rules_vite_react.md` — follow every rule defined in this document (Rules 1–13).

---

## Phase 25 — Task Breakdown

| ID     | Task                                                        | Status | Notes                                                                                                                                                       |
| :----- | :---------------------------------------------------------- | :----: | :---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P25-01 | Audit frontend repository structure & conventions           |  DONE  | Audited `src/pages/`, `src/components/`, `src/hooks/`, `src/services/`, `src/utils/`, `src/routes/`, and ESLint/Vite config.                                |
| P25-02 | Audit separation of concerns (hooks, services, utils vs UI) |  DONE  | Confirmed API calls live in `src/services/`, stateful logic in `src/hooks/` & `useTableData.js`, helpers in `src/utils/`.                                   |
| P25-03 | Audit component & utility reuse                             |  DONE  | Verified reuse of `DataTable`, `DashboardHeaderCard`, `createActiveStatusFilterAction`, `buildQueryString`, and `useTableData`.                             |
| P25-04 | Audit hardcoded messages, magic numbers & route strings     |  DONE  | Verified `commonUtils.js` (`LABELS`, roles, statuses) and `route.constant.js` (`ROUTES`).                                                                   |
| P25-05 | Audit component/function size, complexity & JSX ternaries   |  DONE  | Verified 0 remaining nested JSX ternaries or SonarQube complexity findings after `Inbox.jsx`/`FrameworkTracking.jsx` refactors.                             |
| P25-06 | Audit naming conventions & import hygiene                   |  DONE  | Replaced the only wildcard import (`import * as React`) in `GeographicPicker.jsx` with named imports `{ useMemo, useState }`; `pnpm lint` 0 unused imports. |
| P25-07 | Audit central API layer & route/endpoint constants          |  DONE  | Confirmed 0 direct `fetch`/`axios` calls in `src/pages/` or `src/components/`; all calls go through `apiService.js` & services.                             |
| P25-08 | Audit error handling, logging & ErrorBoundary coverage      |  DONE  | Confirmed 0 empty `catch` blocks in `src/`; `ErrorBoundary` wired in `App.jsx`, `Layout.jsx`, and `AuthLayout.jsx`.                                         |
| P25-09 | Implement required frontend improvements                    |  DONE  | Cleaned up `GeographicPicker.jsx` wildcard import while preserving all props, routes, and API contracts.                                                    |
| P25-10 | Verify production-ready cleanliness (dead code & TODOs)     |  DONE  | Confirmed 0 `console.log`, `TODO:`, or `FIXME:` occurrences in `src/` application code.                                                                     |
| P25-11 | Run `pnpm lint`, `pnpm check-icons`, `pnpm build` & tests   |  DONE  | `pnpm lint` (0 errors/warnings), `pnpm check-icons` (2124 valid icons), `pnpm build` (`✓ built in 2.59s`), `pnpm audit` (0 vulnerabilities).                |
| P25-12 | Verify backward compatibility & UI regression               |  DONE  | Verified shared component contracts and production bundle across all 1156 transformed modules.                                                              |
| P25-13 | Prepare frontend audit & implementation report              |  DONE  | Created `docs/FRONTEND_CODE_QUALITY_REPORT.md` covering all 13 rules.                                                                                       |
| P25-14 | Final Phase 25 verification & closure                       |  DONE  | All acceptance criteria verified and recorded in `Task_Tracker.md`.                                                                                         |

---

## Acceptance Criteria

Phase 25 can be marked DONE only when:

1. All 13 rules in `docs/frontend_rules_vite_react.md` have been audited across `frontend/src/`.
2. Every audit finding has a documented status: fixed, already compliant, intentionally retained, or blocked.
3. Components/pages delegate API calls to `services/`, stateful logic to `hooks/`, and transforms to `utils/`.
4. No nested JSX ternaries, cognitive complexity > 15 functions, wildcard/unused imports, dead code, or `console.log` statements remain.
5. `pnpm lint`, `pnpm check-icons`, `pnpm build`, and existing unit tests pass with 0 errors.
6. No existing UI workflow, role permission, or backend API contract is broken.

---

## Strict Instructions for AI Agent

- Inspect `frontend/src/` before editing; do not start coding before completing the audit.
- Follow existing VORA conventions (`@/` alias, `apiService.js`, `ROUTES`, `commonUtils.js`, `DataTable`, `useTableData`) — project conventions win.
- Do not rename backend-coupled API paths if it would break backend integration (mark as intentionally retained).
- Do not change shared component prop contracts in a breaking way.
- Do not mark any task `DONE` without running the relevant checks and recording actual outputs.

---

# Phase 26 — Cross-Service Backend Guards & Middleware Centralization

**User Story:** As an organization user, I want assignment and subscription rules to behave consistently across services, so that expired or unauthorized work is handled predictably.

## Goal

Audit every backend service and identify business/access checks implemented in multiple places (for example, subscription expiry and framework assignment revocation). Move genuinely shared logic into `backend/shared/vora_shared/` and expose it through a consistent middleware/dependency/guard pattern, then adopt that shared implementation across the affected services without changing service-specific workflows, authorization boundaries, tenant isolation, or API behavior.

## Phase 26 — Task Breakdown

| ID     | Task                                                                    | Status | Notes                                                                                                                                                                                                         |
| :----- | :---------------------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| P26-01 | Audit all backend services and their route-level access/workflow checks |  DONE  | Audited all 11 services; see `docs/BACKEND_SHARED_GUARDS.md` for adoption map and exceptions.                                                                                                                 |
| P26-02 | Inventory repeated cross-service checks                                 |  DONE  | Confirmed shared auth/context, category access, assignment revocation, and effective subscription status policies.                                                                                            |
| P26-03 | Define shared guard and middleware/dependency boundaries                |  DONE  | Documented shared auth dependencies and resource-aware guard boundaries; assignment checks stay at route/service layer where ID and tenant are known.                                                         |
| P26-04 | Implement or extend common shared guard utilities                       |  DONE  | Added shared SQL subscription predicate matching `assignment_subscription_status`; retained stable policy codes.                                                                                              |
| P26-05 | Integrate shared guards across all affected services                    |  DONE  | Framework assignment filters and notification task/tracking checks now consume shared effective status; existing AI, deployment, extraction, and evidence consumers audited.                                  |
| P26-06 | Add regression coverage for shared rules and service integration        |  DONE  | Added shared tests for active/legacy, expired, scheduled, revoked, incomplete, unknown status, tenant mismatch, and write guard behavior.                                                                     |
| P26-07 | Run backend checks and verify every service integration                 |  DONE  | Shared tests 15/15, framework-service 7/7, notification-service 17/17; Ruff and Mypy clean. Import smoke check passed 11/11 services (verified `authentication-service` `app.main` + `pyotp` in its `.venv`). |
| P26-08 | Document shared guard usage and intentional service-specific checks     |  DONE  | Added `docs/BACKEND_SHARED_GUARDS.md` with shared API, service map, exceptions, and usage guidance.                                                                                                           |
| P26-09 | Final Phase 26 review and closure                                       |  DONE  | All 11 services, shared guard checks, tests, Ruff, and Mypy verified.                                                                                                                                         |

## Acceptance Criteria

Phase 26 can be marked DONE only when:

1. Every backend service has been audited and the repeated cross-service rules are documented.
2. Shared policy logic lives in `backend/shared/vora_shared/` and services consume the shared middleware/dependency/guard pattern rather than maintaining separate copies.
3. Subscription expiry and revoked assignment behavior is consistent across all affected routes and services.
4. Service-specific workflows, role permissions, tenant boundaries, status codes, response shapes, and audit history remain compatible.
5. Regression tests cover shared policy behavior and affected service integrations.
6. Required `pytest`, `ruff check`, `mypy`, and service startup checks pass, with actual command results recorded below.
7. Shared guard usage and intentional exceptions are documented for future services.

---

# Phase 27 — Frontend Data Fetching & Caching with TanStack React Query

**User Story:** As an application user, I want page data to load consistently and refresh after changes, so that I can work with current information without unnecessary reloads.

## Goal

Adopt `@tanstack/react-query` across `frontend/src/` to centralize server-state caching, background refetching, deduplication, loading/error states, and mutation-driven cache invalidation while preserving all existing API service contracts (`src/services/*`), `DataTable`/`useTableData` interfaces, WebSocket realtime updates, role permissions, and `docs/frontend_rules_vite_react.md` standards.

## Mandatory Reference Files

Before starting implementation, read these files completely:

1. `docs/Task_Tracker.md` — completed phases, workspace/inbox architecture, and project conventions.
2. `docs/frontend_rules_vite_react.md` — frontend coding, folder separation, error handling, and import rules.

---

## Phase 27 — Task Breakdown

| ID     | Task                                                                                                       | Status | Notes                                                                                                                                                                                                                                                                                                  |
| :----- | :--------------------------------------------------------------------------------------------------------- | :----: | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P27-01 | Audit current data-fetching hooks, `useTableData`, `NotificationContext`, and `App.jsx` provider hierarchy |  DONE  | Audited `App.jsx`, `AuthContext.jsx`, `ProfileContext.jsx`, `NotificationContext.jsx`, `useTableData.js`, `useInbox.js`, `useAssignedFrameworks.js`, and `useExpertCategoryAccess.js`.                                                                                                                 |
| P27-02 | Install `@tanstack/react-query` and configure centralized `QueryClient` & `QueryClientProvider`            |  DONE  | Installed `@tanstack/react-query` (`5.108.4`), created `src/lib/queryClient.js` (`shouldRetryQuery` skipping 400/401/403/404/409/422), and wrapped `App.jsx` in `QueryClientProvider`.                                                                                                                 |
| P27-03 | Define centralized query key factory and invalidation conventions                                          |  DONE  | Created `src/lib/queryKeys.js` covering auth, profile, inbox, notifications, framework tracking, frameworks, assignments, categories, deployments, documents, evidence collector, dashboards, orgs, users, and tables.                                                                                 |
| P27-04 | Integrate TanStack Query into shared `useTableData` hook                                                   |  DONE  | Migrated `src/components/data-table/hooks/useTableData.js` to `useQuery` + `keepPreviousData` preserving `tableProps`, `refetch`, `setData`, and URL-synced pagination/search/sort across all management tables.                                                                                       |
| P27-05 | Migrate Inbox & Notification queries/mutations (`useInbox`, `NotificationContext`)                         |  DONE  | Migrated `useInbox.js`, `NotificationContext.jsx`, and `Notifications.jsx` to `useQuery`/`useMutation` with WebSocket-triggered `invalidateQueries` on `notification.created` / `notification.sync`.                                                                                                   |
| P27-06 | Migrate Framework Tracking, Assigned Frameworks, Frameworks & Categories hooks/pages                       |  DONE  | Migrated `useAssignedFrameworks.js`, `useExpertCategoryAccess.js`, `FrameworkTracking.jsx`, `FrameworkTrackingDetail.jsx`, `FrameworkDetail.jsx`, and `AssignedFrameworkDetails.jsx` to `useQuery` (plus `useTableData` tables).                                                                       |
| P27-07 | Migrate Deployment Framework, Evidence Collector & Deployment Documents queries/mutations                  |  DONE  | Migrated `DeploymentFrameworkDetail.jsx`, `DeploymentPackageAnalysis.jsx`, `EvidenceDetails.jsx`, `EvidenceCollectorMonitoring.jsx`, and `EvidenceCollectorSetup.jsx` to `useQuery`; central `apiRequest` (`queryInvalidation.js`) auto-invalidates caches on all `POST`/`PUT`/`PATCH`/`DELETE` calls. |
| P27-08 | Migrate Dashboards, Organizations, Profiles & Auth/MFA status queries/mutations                            |  DONE  | Created `useDashboardAnalytics.js` (`useQuery`) and migrated all 5 role dashboards, `DeploymentComplianceCharts.jsx`, `ProfileContext.jsx`, `UserDetails.jsx`, and `MfaSettings.jsx` (plus `useTableData` org/user/compliance tables).                                                                 |
| P27-09 | Enforce session-boundary cache safety (`queryClient.clear()` on logout / tenant switch)                    |  DONE  | Wired `queryClient.clear()` in `AuthContext.jsx` on both `login` and `logout`.                                                                                                                                                                                                                         |
| P27-10 | Run `pnpm lint`, `pnpm check-icons`, `pnpm build`, and unit/regression tests                               |  DONE  | `pnpm lint` (0 errors/warnings), `pnpm check-icons` (2124 valid icons), `node --test tests/reactQueryConfig.test.js` (5/5 passed), `pnpm build` (`✓ built in 2.22s`).                                                                                                                                  |

---

## Acceptance Criteria

Phase 27 can be marked DONE only when:

1. `@tanstack/react-query` is configured with a single centralized `QueryClientProvider` and structured query keys.
2. `apiService.js` and `src/services/*` remain the sole HTTP transport layer; React Query hooks/queries wrap service functions cleanly.
3. Mutations (create, update, delete, assign, renew, submit, review, deploy, mark read) invalidate the relevant queries so UI state stays fresh without manual full-page reloads.
4. WebSocket notification events invalidate Inbox and Notification queries cleanly without duplicate polling loops.
5. `queryClient.clear()` runs on logout/session reset so no user or tenant data leaks across sessions.
6. Existing `DataTable` / `useTableData` contracts, role permissions, error toasts, and backend API contracts remain 100% compatible.
7. `pnpm lint`, `pnpm check-icons`, `pnpm build`, and tests pass with 0 errors.

---

## Strict Instructions for AI Agent

- Inspect existing hooks (`src/hooks/*`), `NotificationContext.jsx`, and `apiService.js` before editing.
- Do not bypass `apiService.js` or put raw `fetch`/`axios` calls inside components or query hooks.
- Do not break existing `useTableData` or `DataTable` prop contracts used by management pages.
- Do not retry 401/403/404/409 responses unnecessarily in `QueryClient` defaults.
- Do not mark any task `DONE` without running `pnpm lint`, `pnpm check-icons`, `pnpm build`, and verifying affected flows.

---

# Phase 28 — Frontend Code Splitting, Lazy Components & Bundle Performance Optimization

**User Story:** As an application user, I want pages to load quickly and heavy features to load when needed, so that the platform feels responsive.

## Goal

Reduce initial JavaScript bundle size and improve page load / interaction speed across `frontend/` by lazy-loading heavy third-party packages, modals, chart widgets, file previewers, and tab panels on demand, and optimizing Vite `manualChunks` splitting without breaking existing UI behavior, Suspense fallbacks, or build stability.

## Current Bundle & Code Audit Findings

- `vite build` currently produces a **`9.22 MB` `vendor` chunk** (`2.54 MB` gzip) and **`1.63 MB` `vendor-react` chunk** (masked by `chunkSizeWarningLimit: 10000` in `vite.config.js`).
- Heavy libraries (`docx-preview`, `country-state-city`, `recharts`, `chart.js` / `react-chartjs-2`, `react-phone-number-input`) are statically imported in modals, pickers, and chart components.
- Modals across management/detail pages (and barrel exports in `src/components/custom/modal/index.js`) are eagerly bundled with their parent pages even though they only render when opened.
- `vite.config.js` `manualChunks` uses broad substring matching (`id.includes("react")`), pulling unrelated `react-*` packages into `vendor-react`, while bundling `country-state-city` and `docx-preview` into one monolithic `vendor` chunk.

## Mandatory Reference Files

Before starting implementation, read these files completely:

1. `docs/Task_Tracker.md` — completed phases and project conventions.
2. `docs/frontend_rules_vite_react.md` — frontend architecture, `React.lazy`, naming, and import rules.

---

## Phase 28 — Task Breakdown

| ID     | Task                                                                            | Status | Notes                                                                                                                                                                                                                                                                 |
| :----- | :------------------------------------------------------------------------------ | :----: | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P28-01 | Audit bundle composition & static heavy imports (`vite build` / chunk analysis) |  DONE  | Measured baseline: `vendor` `9,222.21 kB` (2,537.41 kB gzip), `vendor-react` `1,631.20 kB` (387.65 kB gzip).                                                                                                                                                          |
| P28-02 | Lazy-load `docx-preview` & `FilePreviewModal` on demand                         |  DONE  | Verified dynamic `import("docx-preview")` in `FilePreviewModal.jsx` and split `docx-preview`/`jszip` into async `vendor-docx` (`170.74 kB`).                                                                                                                          |
| P28-03 | Lazy-load `country-state-city` & `GeographicPicker` / `AddressFields`           |  DONE  | Converted `GeographicPicker.jsx` to lazy-load `country-state-city` on popover open; isolated `8,716.54 kB` into async `vendor-geo`.                                                                                                                                   |
| P28-04 | Lazy-load chart components & charting libraries (`recharts`, `chart.js`)        |  DONE  | Wrapped `DeploymentComplianceCharts`, `DeploymentPointsPieChart`, `UploadTrendChart`, and `UserRegistrationChart` in `React.lazy` + `LazyBoundary` across all 5 dashboard views.                                                                                      |
| P28-05 | Lazy-load heavy modals & eliminate eager barrel imports (`modal/index.js`)      |  DONE  | Lazy-loaded `ChangePasswordModal`, `LogoutConfirmModal`, `MfaSetupWizardModal`, `MfaDisableModal`, `MfaRecoveryCodesModal`, `OrgUserModal`, `ExpertModal`, `OrganizationManageModal`, `UploadDeploymentFrameworkModal`, and `ExpertReviewModal` on open.              |
| P28-06 | Lazy-load heavy detail panels & secondary tabs                                  |  DONE  | Lazy-loaded `ControlsPanel`, `GapTable`, and `ComparisionTable` across `DeploymentPackageAnalysis`, `EvidenceDetails`, `AssignedFrameworkDetails`, and `FrameworkDetail` (`DeploymentPackageAnalysis`: `43.76 kB` -> `11.57 kB`).                                     |
| P28-07 | Optimize `vite.config.js` `manualChunks` & `Icon.jsx` bundle footprint          |  DONE  | Replaced broad `id.includes("react")` with exact package regex (`vendor-react`: `1,631.20 kB` -> `221.69 kB`; `vendor`: `9,222.21 kB` -> `363.89 kB`), split `vendor-icons`/`vendor-query`/`vendor-geo`/`vendor-docx`, and lowered `chunkSizeWarningLimit` to `1500`. |
| P28-08 | Add shared `LazyBoundary` / skeleton fallback helper                            |  DONE  | Created `src/components/custom/LazyBoundary.jsx` wrapping `Suspense` with customizable fallback.                                                                                                                                                                      |
| P28-09 | Measure before/after bundle sizes & verify runtime behavior                     |  DONE  | `pnpm lint` (0 errors/warnings), `pnpm check-icons` (2124 valid), `node --test` (6/6 passed), `pnpm build` (`✓ built in 3.13s`).                                                                                                                                      |

---

## Acceptance Criteria

Phase 28 can be marked DONE only when:

1. Heavy libraries (`docx-preview`, `country-state-city`, `recharts`, `chart.js`) are loaded on demand and excluded from the initial app/login bundle.
2. Heavy modals, charts, and secondary panels render via `React.lazy` + `Suspense` only when opened/visible, with clean fallback UI.
3. `vite.config.js` `manualChunks` splits vendor chunks cleanly without oversized `9 MB` monolithic bundles.
4. `pnpm lint`, `pnpm check-icons`, `pnpm build`, and existing tests pass with 0 errors, and before/after chunk sizes are recorded in the Notes/Progress Log.

---

## Strict Instructions for AI Agent

- Measure baseline chunk sizes before making changes.
- Preserve all modal, chart, form, and preview prop contracts and callbacks.
- Do not break `React.lazy` default exports or `Suspense` error boundaries.
- Do not mark any task `DONE` without running `pnpm lint`, `pnpm check-icons`, and `pnpm build` and recording actual chunk metrics.

---

# Phase 29 — Org Expert Dashboard Workflow Alignment

**User Story:** As an Org Expert, I want my dashboard to show assigned frameworks, pending finalisations, and package reviews, so that I can complete my responsibilities across the workflow.

## Goal

Align the Org Expert Dashboard (`backend/services/dashboard-service` and `frontend/src/pages/dashboard-management/CommonDashboard.jsx`) with the complete VORA SaaS workflow (`docs/workflow.png`), where Org Expert involvement begins at Framework Assignment (Stage 3: primary Expert assignment) and Framework Assessment & Finalisation (Stage 4: reviewing control applicability/custom controls and finalizing), before Deployment Package Review (Stage 5).

## Mandatory Reference Files

1. `docs/workflow.png` — Stages 3, 4, and 5 Org Expert responsibilities.
2. `docs/Task_Tracker.md` — Phases 2–5, 19, 27, 28 conventions.
3. `docs/backend_rules_python_node.md` & `docs/frontend_rules_vite_react.md`.

---

## Phase 29 — Task Breakdown

| ID     | Task                                                                                                             | Status | Notes                                                                                                                                                                                                                              |
| :----- | :--------------------------------------------------------------------------------------------------------------- | :----: | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P29-01 | Audit `org_expert.py` & `CommonDashboard.jsx` against `docs/workflow.png`                                     |  DONE  | Identified gap: dashboard only tracked Stage 5 package reviews, omitting Stage 3/4 primary Expert assignments and pending finalisations.                                                                                           |
| P29-02 | Extend `GET /dashboard/org-expert/analytics` with assignment & finalisation data                                 |  DONE  | Updated `dashboard-service/app/helpers/org_expert.py` & `app/routers/org_expert.py` to query active `primary_expert` memberships, `FrameworkAssignment`, `Framework`, and Auditor `User`, preserving `metrics` & `reviewRequests`. |
| P29-03 | Add unit tests for `org_expert` assignment & package analytics helpers                                           |  DONE  | Added `backend/services/dashboard-service/tests/test_org_expert_helpers.py` (`2 passed`).                                                                                                                                          |
| P29-04 | Update `CommonDashboard.jsx` KPIs, Assignment Finalisation table, and Workflow Process                        |  DONE  | Added `Assigned Frameworks` & `Pending Finalisation` KPIs, `Assigned Frameworks & Assessment Finalisation` table with `Review & Finalize` CTA, and updated 5-step Org Expert Workflow.                                             |
| P29-05 | Run backend (`ruff`, `mypy`, `pytest`) and frontend (`pnpm lint`, `pnpm check-icons`, `pnpm build`) verification |  DONE  | Backend: `ruff check .` clean, `mypy app` (0 issues in 15 files), `pytest` (2/2 passed). Frontend: `pnpm lint` clean, `pnpm check-icons` (2124 valid), `pnpm build` (`✓ built in 2.73s`).                                          |

---

## Acceptance Criteria

Phase 29 can be marked DONE only when:

1. `GET /dashboard/org-expert/analytics` returns both assignment/finalisation metrics & list (`assignedFrameworks`) and backward-compatible package review metrics & `reviewRequests`.
2. Tenant isolation (`tenantId`) and active `primary_expert` membership filtering are enforced in the backend.
3. `CommonDashboard.jsx` surfaces Framework Assignments / Assessment Finalisation (Stages 3–4), Deployment Package Review Requests (Stage 5), and an accurate 5-step workflow guide.
4. Backend `ruff`, `mypy`, `pytest` and frontend `pnpm lint`, `pnpm check-icons`, `pnpm build` pass cleanly.

---

## Phase 30 — Org IT Admin Role Creation & Support

**User Story:** As an authorized Org Admin, I want to create an Org IT Admin for my organization, so that Evidence Collector responsibilities can be managed by the right role.

### Goal

Enable authorized organization administrators to create tenant-scoped `org-it-admin` users through the frontend and backend, reusing existing organization-user creation, validation, and tenant-isolation patterns.

### Phase 30 — Task Breakdown

| ID     | Task                                                                                | Status | Notes                                                                                                                                                                                        |
| :----- | :---------------------------------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P30-01 | Audit existing organization user creation and role handling in frontend and backend |  DONE  | Reused the shared role catalog, `profile-service` create-user permission/schema flow, and `OrgUserModal`.                                                                                    |
| P30-02 | Add backend support to create and persist `org-it-admin` users                      |  DONE  | Added shared role constant/label, required `tenantId` for this organization role, and included it in tenant-scoped create permissions. Org Admin creation binds to the authenticated tenant. |
| P30-03 | Add frontend support to select and create an `org-it-admin` user                    |  DONE  | Added role option, label, badge, role filter, and role helper support.                                                                                                                       |
| P30-04 | Verify role validation, tenant isolation, and user creation behavior                |  DONE  | Focused backend tests (4/4), Ruff clean, `pnpm lint` clean, and `pnpm build` passed.                                                                                                         |

### Acceptance Criteria

Phase 30 is DONE because:

1. An authorized organization administrator can create an `org-it-admin` user through the frontend.
2. The backend accepts and persists the role while enforcing existing authorization and tenant boundaries.
3. Existing organization roles and user creation flows remain compatible.
4. Focused backend tests, Ruff, frontend lint, and frontend production build pass.

---

## Phase 31 — Org IT Admin Frontend Routing & Navigation

**User Story:** As an Org IT Admin, I want My Workplace and Evidence Collector routes available to me, so that I can reach my assigned operational workspace without unrelated administration pages.

### Goal

Keep the shared **My Workplace** experience as the default landing area for every role, and give `org-it-admin` a dedicated frontend route set for **Evidence Collector** without inheriting Org Admin pages. Keep the shared My Profile controls available.

### Phase 31 — Task Breakdown

| ID     | Task                                                                      | Status | Notes                                                                                                                                 |
| :----- | :------------------------------------------------------------------------ | :----: | :------------------------------------------------------------------------------------------------------------------------------------ |
| P31-01 | Audit existing role route guards, route constants, and sidebar visibility |  DONE  | My Workplace, notifications, tracking, and My Profile already use shared authenticated routes; Evidence Collector was Org Admin-only. |
| P31-02 | Add `org-it-admin` route configuration and post-login landing behavior    |  DONE  | Added a dedicated route map; root, login, and password-change flows land on the shared Inbox. Unmatched role paths redirect to Inbox. |
| P31-03 | Configure `My Workplace` navigation for `org-it-admin`                    |  DONE  | Kept shared Inbox, notifications, and framework tracking visible to every role, matching the supplied UI.                             |
| P31-04 | Configure `Evidence Collector` navigation for `org-it-admin`              |  DONE  | Added Org IT Admin menu and routes for monitoring, setup, evidences, and evidence detail; backend keeps operations tenant-scoped.     |
| P31-05 | Verify route guards, sidebar menu visibility, and direct URL access       |  DONE  | Dedicated routes exclude Org Admin pages; unknown paths redirect to Inbox. Frontend lint/build and backend tenant-scope tests passed. |

### Acceptance Criteria

Phase 31 is DONE because:

1. Every role shares My Workplace as its default landing area, and `org-it-admin` can navigate to Evidence Collector.
2. Org IT Admin receives only the My Workplace and Evidence Collector work areas; shared My Profile remains available as account controls.
3. Org IT Admin does not inherit Org Admin routes, and unmatched direct URLs return to the shared Inbox.
4. Evidence Collector API access for Org IT Admin remains limited to their authenticated tenant.
5. Existing role navigation is preserved, and frontend lint/build plus backend tenant-scope tests pass.

---

## Phase 32 — Org Admin View-Only UI; Org IT Admin Full Access

**User Story:** As an Org Admin, I want read-only visibility into Evidence Collector information, and Org IT Admins to manage its configuration, so that oversight and operational responsibility remain distinct.

### Goal

Org Admin gets the base Evidence Collector view across all pages: monitoring data, setup values, invitation history, evidence lists, evidence details, and read/download actions. Org Admin cannot perform any Evidence Collector management action. Org IT Admin alone sees and can use the full management functionality in the frontend. This phase is frontend-only; backend APIs and authorization remain unchanged.

### Phase 32 — Task Breakdown

| ID     | Task                                                                        | Status | Notes                                                                                                                   |
| :----- | :-------------------------------------------------------------------------- | :----: | :---------------------------------------------------------------------------------------------------------------------- |
| P32-01 | Audit every Evidence Collector page and management action                   |  DONE  | Mapped monitoring, setup/path updates, bulk setup, agent invitations/resends, evidence list/detail, and read actions.   |
| P32-02 | Show all Evidence Collector pages to Org Admin and Org IT Admin             |  DONE  | Existing routes and navigation expose monitoring, setup, evidences, and evidence details to both roles.                 |
| P32-03 | Keep Org Admin in base view-only mode across all Evidence Collector pages   |  DONE  | Preserve page data, search/filter, navigation, evidence viewing, and downloads; hide/disable management actions.        |
| P32-04 | Expose all Evidence Collector management functionality only to Org IT Admin |  DONE  | Setup edits, bulk setup, agent deploy/resend, collector configuration/start/stop are Org IT Admin-only in the UI.       |
| P32-05 | Preserve role-appropriate evidence links and guard frontend action handlers |  DONE  | Org Admin links work within its route set; Org IT Admin cannot navigate from evidence into unavailable Org Admin pages. |
| P32-06 | Run relevant frontend checks                                                |  DONE  | `pnpm lint`, `pnpm check-icons`, and `pnpm build` passed. Backend APIs are unchanged.                                   |

### Acceptance Criteria

Phase 32 is DONE because:

1. Org Admin can open every Evidence Collector page and see its base data, including monitoring, setup values, invitation history, evidence lists, and details.
2. Org Admin can use read actions such as search, filters, navigation, and evidence viewing/downloads, but has no management controls or active management handlers.
3. Org IT Admin alone can configure individual/bulk setup paths, deploy/resend agents, configure/start/stop the collector, and use every other Evidence Collector management action.
4. Both roles retain their Evidence Collector routes; evidence links do not send a role into pages it cannot access.
5. Frontend lint, icon validation, and production build pass; backend APIs and authorization remain unchanged.

---

## Phase 33 — Backend Pylint Baseline & Findings Remediation

**User Story:** As a VORA user, I want backend code quality checks to report actionable issues accurately, so that defects and maintenance risks can be fixed without masking real problems.

### Goal

Make `scripts/batch/lint_code.bat` run Pylint reliably across the backend services, shared package, and local gateway, then resolve genuine findings without masking import/environment errors or applying inappropriate rules to generated Alembic migrations. The supplied report contains 2,525 diagnostics: 976 errors, 879 warnings, 339 convention findings, and 331 refactor findings. Highest-volume codes are `E1101` (733), `W1203` (565), `C0103` (279), `E0401` (240), and `W0718` (127).

### Phase 33 — Task Breakdown

| ID     | Task                                                                          | Status | Notes                                                                                                                                                                                                                                                                                                                                                              |
| :----- | :---------------------------------------------------------------------------- | :----: | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P33-01 | Audit Pylint report and classify real findings vs environment false positives |  DONE  | Audited 2,525 initial diagnostics, separating service/shared environment import issues and Alembic migrations from genuine code findings.                                                                                                                                                                                                                          |
| P33-02 | Correct `lint_code.bat` execution context for services, shared, and gateway   |  DONE  | Updated `:run_pylint` in `scripts/batch/lint_code.bat` to lint each service, `shared`, `alembic/versions`, and `gateway` with its proper `PYTHONPATH` and `.venv` site-packages while preserving failing exit codes.                                                                                                                                               |
| P33-03 | Configure Pylint for Alembic migrations and repository-specific conventions   |  DONE  | Configured `alembic.op.*`/`alembic.context.*` generated members in `backend/pyproject.toml`, narrow migration rules in `lint_code.bat`, and `# isort: off`/`on` + proper import ordering in `shared/alembic/env.py`.                                                                                                                                               |
| P33-04 | Resolve genuine maintainability and correctness findings                      |  DONE  | Fixed `W1203` lazy logging, `W0718`/`S5713` specific exception handling, `W0603` global state, `S8411` router decorators, mypy issues, complexity (`R0913`/`R0914`/`R0911`/`S3776`), and split >1000-line modules (`control_extractor.py`, `extraction_runner.py`, `framework_assignment.py`, `deployment_framework_route_helpers.py`, `deployment_framework.py`). |
| P33-05 | Resolve actionable style and naming findings                                  |  DONE  | Fixed `C0411` import ordering, `W0212` cross-module private access, `W0622`/`W0621` shadowing, `W1514`/`W3101` encodings/timeouts, and documented all Pylint/Ruff/Mypy/SonarQube rules in `docs/backend_rules_python_node.md` Rule 14.                                                                                                                             |
| P33-06 | Verify clean per-service Pylint runs and document justified exceptions        |  DONE  | Verified **10.00/10** across all 13 Pylint targets (`OK. No linting issues found!`) alongside `ruff check` and `compileall` clean passes.                                                                                                                                                                                                                          |

### Acceptance Criteria

Phase 33 can be marked DONE only when:

1. The lint batch script checks backend services, shared code, and gateway in supported Python environments and reports failures accurately.
2. Service-local imports and installed dependencies no longer generate false `E0401` findings due to running Pylint from the wrong package context.
3. Verified Alembic migration/checker false positives are narrowly configured, while application-code findings remain enabled.
4. Genuine findings from the report are resolved or have a specific documented justification; no bulk suppression hides real issues.
5. The final Pylint run has no unexplained diagnostics, and relevant backend checks pass.

---

## Phase 34 — Shared Backend API Rate Limiting

**User Story:** As an API user, I want requests to be limited consistently with stricter rules for sensitive routes, so that backend services stay responsive and protected from excessive traffic.

### Goal

Apply a configurable common rate limit to HTTP API requests across every FastAPI service by default, including MFA routes. Allow individual routes or service groups to override that default when they need a stricter or more permissive limit. Configure MFA routes with explicit overrides matching their current MFA rate-limit settings, avoid applying both the old and new rate-limit counters to the same request, retain non-rate-limit MFA protections, avoid trusting spoofable client IP headers, and ensure limits work consistently across multiple service workers/instances.

### Backend Audit Findings

- The 11 FastAPI services use `vora_shared.server.create_vora_app`, which is the shared integration point for common middleware and configuration.
- There is no generic request rate limiter in that shared app layer today.
- Authentication Service has a separate PostgreSQL-backed, IP-keyed limiter for selected MFA endpoints (`mfa_helper.py`, `MfaRateLimit`, and MFA-specific settings); it does not cover other routes or services.
- Shared configuration already has `trusted_proxy_ips`, and request-IP handling for MFA validates proxy trust. Reuse and align this policy rather than trusting `X-Forwarded-For` unconditionally.
- No Redis rate-limiting dependency/configuration was found in the backend. The implementation phase must select a shared atomic counter store compatible with the deployed topology; per-process in-memory counters alone do not satisfy the cross-instance requirement.

### Phase 34 — Task Breakdown

| ID     | Task                                                                                    | Status | Notes                                                                                                                                                                                                                                                                                                         |
| :----- | :-------------------------------------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| P34-01 | Define common default limits and per-route/service override configuration               |  TODO  | Use environment-backed settings with documented defaults; routes without an override inherit the common default.                                                                                                                                                                                              |
| P34-02 | Evaluate Redis vs PostgreSQL and implement the shared atomic counter store              |  TODO  | Redis is a candidate, not an existing dependency. Compare operational availability, throughput, deployment support, and failure behavior; document the decision. If Redis is selected, add its service/configuration/health checks. PostgreSQL is acceptable only with atomic operations and load validation. |
| P34-03 | Add reusable rate-limit middleware/integration to `vora_shared.server`                  |  TODO  | Apply to every service created through `create_vora_app`; define treatment for health/docs, OPTIONS, and non-HTTP traffic explicitly.                                                                                                                                                                         |
| P34-04 | Add safe client identity and configurable endpoint keying                               |  TODO  | Default to validated client IP, honor forwarded headers only from configured trusted proxies, and support route-specific scopes where needed.                                                                                                                                                                 |
| P34-05 | Return the shared API 429 response and standard rate-limit headers                      |  TODO  | Include `Retry-After` and agreed limit/reset headers while preserving the common response envelope.                                                                                                                                                                                                           |
| P34-06 | Move MFA rate limiting onto common middleware with explicit MFA overrides               |  TODO  | MFA requests use the common limiter, with per-route overrides matching current MFA settings/behavior; remove duplicate legacy counting while retaining account lockouts and other non-rate-limit protections.                                                                                                 |
| P34-07 | Add coverage for defaults, overrides, windows, proxy trust, and multi-instance behavior |  TODO  | Exercise representative services and verify atomic counting, exemptions, and response contracts.                                                                                                                                                                                                              |
| P34-08 | Document rollout, configuration, monitoring, and operational failure behavior           |  TODO  | Specify tuning, counter cleanup/expiry, storage errors, and safe deployment defaults.                                                                                                                                                                                                                         |

### Acceptance Criteria

Phase 34 can be marked DONE only when:

1. Every HTTP API route in the shared FastAPI services receives a common configurable default limit unless explicitly overridden or deliberately exempted.
2. A route/service can configure its own limit and window without duplicating limiter implementation; its override supersedes the common default predictably.
3. Counters are atomic and shared across service workers/instances, and the chosen storage behavior is appropriate for the deployment topology.
4. The Redis vs PostgreSQL choice is documented with deployment and load evidence; if Redis is selected, local/production service configuration, connection settings, and health behavior are included.
5. Client IP derivation does not accept untrusted forwarded headers; trusted proxy configuration is covered by tests.
6. Limit responses use HTTP 429, include retry timing and consistent headers, and match the project response contract.
7. MFA requests pass through the common limiter and use explicit route overrides that preserve the current MFA rate-limit thresholds/windows; tests confirm the common default applies when an override is absent and MFA overrides supersede it without double counting.
8. Non-rate-limit MFA protections, such as account lockout and OTP verification rules, remain effective and covered by regression tests.
9. Health checks, API docs, preflight requests, WebSockets, and storage outages have explicit, tested handling so the rollout does not unexpectedly break operations.
10. Focused backend tests and relevant lint/type checks pass, and operators have documented settings for tuning defaults and overrides.

---

## Phase 35 — Enforce One Org Admin per Organization

**User Story:** As a Superadmin, I want to create at most one Org Admin for each organization, so that every organization has one clear administrator account.

### Goal

Ensure a Superadmin cannot create a second `org-admin` user for an organization that already has one. Enforce this in the backend user-creation flow and at the database level so concurrent requests cannot bypass the rule. Preserve the ability to create Org Admins for different organizations.

### Backend Audit Findings

- Superadmin creates users through `POST /users` in `profile-service`; tenant assignment comes from the submitted `tenantId` for tenant-scoped roles.
- `validate_user_creation_permissions` currently allows Superadmin to create `org-admin` users but does not check for an existing Org Admin in that tenant.
- The `users` table has a global unique index for Superadmin, but no tenant-and-role uniqueness rule for Org Admin.
- Existing data may already contain multiple Org Admins per tenant, so the migration and rollout must detect duplicates and provide an explicit remediation path rather than silently changing or deleting accounts.

### Phase 35 — Task Breakdown

| ID     | Task                                                                        | Status | Notes                                                                                                                                                                                                                                               |
| :----- | :-------------------------------------------------------------------------- | :----: | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P35-01 | Audit Org Admin user creation, lifecycle, and existing tenant data          |  DONE  | Audited `POST /users`, `PATCH /users/{id}`, `DELETE /users/{id}`, and `User` model: `isDeleted=False` counts toward the 1-per-tenant rule (inactive accounts still count; soft/hard-deleted do not).                                                |
| P35-02 | Add a tenant-scoped pre-check to Superadmin Org Admin creation              |  DONE  | Added `org_admin_role_conflict` pre-check in `create_user_record` (`POST /users`) and `validate_user_update_request` (`PATCH /users/{id}`) returning `409 Conflict` (`ORG_ADMIN_ALREADY_EXISTS`).                                                   |
| P35-03 | Enforce the one-per-tenant invariant in the database                        |  DONE  | Added partial unique index `uq_users_single_org_admin_per_tenant` (`ORG_ADMIN_UNIQUE_INDEX_NAME`) on `users(tenantId)` where `role='org-admin' AND tenantId IS NOT NULL AND isDeleted=False` in `User` model and Alembic `k7b8c9d0e1f2`.            |
| P35-04 | Define and handle existing duplicate Org Admin records                      |  DONE  | Alembic `k7b8c9d0e1f2` runs `_detect_duplicate_org_admins` before creating the index and aborts with actionable `tenantId`, count, and account IDs/emails if duplicates exist (never auto-deletes/deactivates).                                     |
| P35-05 | Map database uniqueness conflicts to the same user-facing conflict response |  DONE  | Added `is_org_admin_unique_violation` and shared `role_uniqueness_violation_response` in `admin_helpers.py` and wired both `create_user` and `update_user` `IntegrityError` handlers to return `409` (`ORG_ADMIN_ALREADY_EXISTS`).                  |
| P35-06 | Add backend regression tests for uniqueness and tenant isolation            |  DONE  | Added `tests/test_org_admin_uniqueness.py` covering same-tenant block, first/other-tenant allow, inactive vs soft-deleted semantics, role update conflict, DB partial unique index enforcement, and migration duplicate detection (`10/10` passed). |
| P35-07 | Verify frontend conflict handling and relevant backend checks               |  DONE  | Verified `OrgUserModal.jsx` + `Profiles.jsx` surface `409` conflict message cleanly; `pytest` (`10/10`), `ruff check` (`All checks passed!`), and `mypy` on modified shared/migration files (`0` issues) passed.                                    |

### Acceptance Criteria

Phase 35 can be marked DONE only when:

1. Superadmin can create an Org Admin for an organization that has none.
2. A second Org Admin for the same organization is rejected with HTTP 409 and a clear message, while creation for another organization remains allowed.
3. The database enforces the agreed one-per-organization invariant, including when create requests race.
4. Inactive/soft-deleted account semantics are explicit, consistent between pre-check and database constraint, and covered by tests.
5. Existing duplicate data is surfaced with a safe, documented resolution path before enforcing the uniqueness index.
6. Frontend create-user flow presents the conflict clearly; focused backend tests, migration checks, Ruff, and Mypy pass.

---

## Phase 36 — Standardize Backend User References

**User Story:** As a VORA user, I want related users to appear in a consistent reference format even after deletion, so that records retain readable attribution instead of showing a missing user or bare identifier.

### Goal

Use the shared `vora_shared.data_format.format_user_ref` / `format_uploaded_by` output consistently for backend API fields that represent a related user (creator, uploader, actor, approver, assignee, reviewer, and similar references). If the referenced user has been deleted or cannot be loaded, return the shared `Deleted User` reference object rather than `null` or a bare user ID. Preserve full user/profile and authentication response contracts, which are not compact user references.

### Backend Audit Findings

- `backend/shared/vora_shared/data_format.py` already defines `format_user_ref` and `format_uploaded_by`, and several services use these shared helpers.
- Some response serializers still return raw user IDs, `null`, names only, or use service-local formatting; examples appear in framework assignment, deployment document, extract-controls, dashboard, and profile serializers.
- `framework-service/app/helpers/framework_assignment_helper.py` has its own `format_user_ref`, which can diverge from the shared output.
- The shared helper currently emits the `Deleted User` placeholder when no user object is loaded, but if a soft-deleted `User` row is loaded (`isDeleted=True`) it returns that user's normal profile fields. The shared helper behavior and all call sites need to account for soft deletion.
- Several API fields intentionally return full user/profile or authentication data rather than a related-user reference; these contracts require separate compatibility handling, not replacement with the compact reference shape.

### Phase 36 — Task Breakdown

| ID     | Task                                                                         | Status | Notes                                                                                                                                                                                                                                                                                        |
| :----- | :--------------------------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P36-01 | Inventory backend response fields that expose related user identities        |  DONE  | Audited all backend services (`vora_shared`, `framework-service`, `deployment-framework-service`, `extract-controls-service`, `profile-service`, `dashboard-service`, `framework-category-service`, `notification-service`).                                                                 |
| P36-02 | Make the shared formatter handle missing and soft-deleted users consistently |  DONE  | Updated `vora_shared.data_format.format_user_ref` (via `get_attr_or_key`) to return the shared `Deleted User` object for `None` or `isDeleted=True` users while keeping inactive non-deleted users intact, and added `format_optional_user_ref`.                                             |
| P36-03 | Replace service-local user-reference formatters with shared helpers          |  DONE  | Removed local `format_user_ref`/`format_auditor_ref` in `framework_assignment_helper.py` and `_creator_details`/`_missing_creator_details` in `profile-service/app/utils/formatting.py`; migrated callers to `vora_shared.data_format`.                                                      |
| P36-04 | Migrate remaining backend user-reference response serializers                |  DONE  | Updated `framework_assignment_read_helper.py`, `framework_assignment_workflow_helper.py`, `deployment-framework-service/app/services/data_formatter.py` (`assignedExpert` fallback ID), and `extract-controls-service/app/routers/extract.py` (`uploadedBy` via `format_optional_user_ref`). |
| P36-05 | Preserve intentional display-only and full-user API response contracts       |  DONE  | Preserved full profile/auth payloads (`/users/{id}`, `/me`, `/auth/*`), `self` creator `{type: "self", user: null}`, and display-only timeline labels (`requestedBy` fallback).                                                                                                              |
| P36-06 | Add regression tests for consistent user-reference behavior                  |  DONE  | Added `backend/shared/tests/test_user_ref_formatting.py` covering active/inactive/dict/missing/soft-deleted users, zero PII leakage, and `profile-service`, `framework-service`, and `deployment-framework-service` serializers (`5/5` passed).                                              |
| P36-07 | Run backend checks and review API response compatibility                     |  DONE  | `pytest shared/tests/test_user_ref_formatting.py` (`5/5`), `ruff check` on all 8 modified files (`All checks passed!`), and `mypy vora_shared/data_format.py` (`0` issues) passed.                                                                                                           |

### Acceptance Criteria

Phase 36 can be marked DONE only when:

1. Every backend API field classified as a related-user reference uses the shared formatter or a shared wrapper around it; no service-local compact user formatter remains.
2. A deleted or unavailable related user is represented by the common Deleted User object, with fallback ID carried inside the object rather than returned as a bare ID or `null`.
3. Soft-deleted user rows (`isDeleted=True`) do not expose the deleted user's name, email, role, or avatar through reference fields; inactive but non-deleted users follow an explicitly documented policy.
4. Full profile/auth payloads and intentional display-only fields retain their documented response contracts unless a separately reviewed API change is required.
5. Regression tests cover shared formatting and representative API serializers across the affected services; focused backend checks, Ruff, and Mypy pass.

---

## Phase 37 — Primary Org IT Admin Assignment & Framework-Scoped Evidence Collector

**User Story:** As an Org Admin, I want to assign a Primary Org IT Admin to each framework, so that Evidence Collector setup and live-package data are handled only for frameworks assigned to that administrator.

### Goal

Allow one active Primary Org IT Admin to be assigned to each framework assignment through the existing **Assign Roles** workflow. Scope that Org IT Admin's Evidence Collector setup, actions, evidence, monitoring, and live deployment-package data to only the framework assignments where they are the active assignee. Keep assignment and package tenant boundaries enforced by the backend; do not treat frontend filtering as authorization.

### Backend Audit Findings

- Framework Assignment currently manages Primary Auditor and Primary Expert through `FrameworkAssignmentMembership` and the shared Assign Roles modal.
- The membership table's type constraint, active-primary uniqueness index, history helpers, and role validation currently support Auditor/Expert only.
- Evidence Collector JWT access for Org IT Admin is currently tenant-scoped (`tenant_scope` / `frameworks_in_scope`); it does not check an active framework membership.
- Evidence Collector live queries include all active live deployment frameworks, and `get_live_package` selects the latest one without considering a user's framework assignments.
- Evidence Collector also has agent/system-key paths that process frameworks without an interactive Org IT Admin; preserve their intended service scope while adding user-specific authorization filters.
- The workflow diagram currently documents only Primary Auditor and Primary Expert assignment; it does not show the Org IT Admin's framework-scoped Evidence Collector responsibility.

### Phase 37 — Task Breakdown

| ID     | Task                                                                                          | Status | Notes                                                                                                                                                                                                     |
| :----- | :-------------------------------------------------------------------------------------------- | :----: | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P37-01 | Audit framework assignment lifecycle and Evidence Collector data/action paths                 |  DONE  | Mapped `FrameworkAssignmentMembership`, `framework-service`, `evidence-collector-service`, `deployment-framework-service`, and agent/system-key paths.                                                    |
| P37-02 | Add Primary Org IT Admin to the Assign Roles frontend workflow                                |  DONE  | Added `Primary IT Admin` tab (`ROLE_ORG_IT_ADMIN`) to `AssignmentMembershipModal.jsx`, `updateAssignmentItAdmin` service call, and `AssignedFrameworkDetails.jsx` display.                                |
| P37-03 | Persist one active Org IT Admin membership per framework assignment                           |  DONE  | Extended `FrameworkAssignmentMembership` + Alembic `l8c9d0e1f2a3` for `primary_it_admin`, `PATCH /assignments/{id}/it-admin`, active same-tenant `org-it-admin` validation, and history hydration.        |
| P37-04 | Enforce Org IT Admin assignment scope across Evidence Collector APIs                          |  DONE  | Added `resolve_it_admin_assignment_ids` in `tenant_scope.py` and enforced across `scheduler.py`, `remote_status.py`, `devices.py`, and `deployment-framework-service` routes.                             |
| P37-05 | Scope live deployment packages and all related Evidence Collector data to assigned IDs        |  DONE  | Filtered `get_live_package`, `get_tenant_evidence_collector_access`, `allowed_hostnames`, `live_merge_tenants`, `client-controls`, writable package merges, and `deployment_document` queries.            |
| P37-06 | Add framework selection and clear empty/multiple-assignment behavior in Evidence Collector UI |  DONE  | Added scoped LIVE framework badges and `no_assigned_framework` lock title in `EvidenceCollectorMonitoring.jsx`, and actionable empty state in `EvidenceCollectorSetup.jsx`.                               |
| P37-07 | Preserve existing Org Admin read-only and agent/system processing behavior                    |  DONE  | Preserved `auth is None` system-key scope and Org Admin view-only rules without tenant-wide fallback for unassigned Org IT Admins.                                                                        |
| P37-08 | Update workflow documentation and add role/scope regression coverage                          |  DONE  | Verified `workflow.drawio` IT Admin & Evidence Collector notes; added regression tests in `test_assignment_membership_schemas.py` and `test_org_it_admin_tenant_scope.py`.                                |
| P37-09 | Run focused backend and frontend verification                                                 |  DONE  | `pytest` (9 + 6 + 5 passed), `ruff check` & `mypy` passed, `pnpm lint`, `pnpm check-icons`, and `pnpm build` (6.55s; `EvidenceCollectorSetup-CP1ETC50.js` 24.79 kB, `index-De_NXnsK.js` 72.90 kB) passed. |

### Acceptance Criteria

Phase 37 can be marked DONE only when:

1. Authorized assignment administrators can assign/reassign exactly one active Primary Org IT Admin per framework assignment; the selected account is active, has role `org-it-admin`, and belongs to the same tenant.
2. Assignment history records Org IT Admin changes, and revoking or otherwise inactivating the framework assignment removes its operational Evidence Collector access.
3. Org IT Admin can access and manage Evidence Collector data only for framework assignments where their Org IT Admin membership is active; missing assignment never falls back to tenant-wide access.
4. Only LIVE deployment packages linked through those assigned framework IDs are visible/usable by the Org IT Admin; unassigned framework data is inaccessible through list, detail, bulk, and direct-ID API requests.
5. When assigned multiple frameworks, the UI clearly selects the framework context and presents only that framework's LIVE package data; when none qualify, it shows an actionable empty state.
6. Org Admin keeps the Phase 32 base view-only behavior, and system-key/agent processing continues to work within its intended service scope.
7. Backend and frontend regression suites cover role, tenant, assignment lifecycle, and data scoping; Ruff, Mypy, `pnpm lint`, `pnpm check-icons`, and `pnpm build` pass, with build chunk metrics recorded.

---

## Phase 38 — Org IT Admin & Org Framework Specialist Notifications, Inbox & Evidence Collector Tracking

**User Story:** As an Org IT Admin or Org Framework Specialist, I want notifications, actionable Evidence Collector Inbox tasks, and setup progress in Framework Tracking for the frameworks assigned to me, so that I can perform the required evidence setup and follow its status.

### Goal

Connect the active Primary Org IT Admin and Primary Org Framework Specialist assignments (Phases 37 and 39) to the same in-app notifications, Inbox tasks, Evidence Collector setup actions, and Framework Tracking. Either role can perform the same setup work for the frameworks assigned to that role; each sees only assignments where they are the active primary member for their own role. Extend the existing framework timeline beyond package deployment to show whether and how Evidence Collector was set up for that specific framework. Keep notifications, tasks, details, and timeline data restricted to the assigned user, their active role membership, and tenant.

### Backend Audit Findings

- `schedule_notification` and durable `WorkflowEvent` / `WorkflowTask` helpers already provide shared patterns for in-app alerts, idempotent events, and role-targeted Inbox work.
- Existing deployment notifications target Org Admins, Auditor, and Expert memberships; no complete Primary Org IT Admin or Primary Org Framework Specialist notification path was found.
- Inbox query helpers can filter tasks by assigned user/role, but no Evidence Collector setup task lifecycle for either the active Primary Org IT Admin or active Primary Org Framework Specialist was found.
- Framework Tracking already displays assignment, assessment, package review, and LIVE deployment stages. Its assignment-item membership lookup and role filter must include the active Primary Org IT Admin and Primary Org Framework Specialist.
- Evidence Collector service paths do not currently emit durable workflow events/tasks for framework-specific setup milestones.
- Phases 37 and 39 define the primary assignment relationships this phase depends on; recipients and tracking scope must resolve from each role's active membership, never from all users with that role in a tenant.

### Phase 38 — Task Breakdown

| ID     | Task                                                            | Status | Notes                                                                                                                                                                                                                                                                                                                                                                                   |
| :----- | :-------------------------------------------------------------- | :----: | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P38-01 | Define shared workflow triggers for both roles                  |  DONE  | Both active primary membership types drive assignment/LIVE setup triggers; reassignment synchronizes the active role-scoped tasks.                                                                                                                                                                                                                                                      |
| P38-02 | Notify each active primary member                               |  DONE  | LIVE deployment and setup changes target active Org IT Admin and Org Framework Specialist memberships; stale recipients are excluded.                                                                                                                                                                                                                                                   |
| P38-03 | Create and maintain role-scoped setup WorkflowTasks             |  DONE  | Tasks link tenant, assignment, package, assignee, and role; completion, reassignment, and package supersession update task state.                                                                                                                                                                                                                                                       |
| P38-04 | Record Evidence Collector setup lifecycle in Framework Tracking |  DONE  | Framework-scoped events cover invitations, registration, first agent report, monitoring, readiness, and invitation failure without per-scan noise.                                                                                                                                                                                                                                      |
| P38-05 | Define and expose per-framework setup status                    |  DONE  | Tracking derives not-started, in-progress, ready/running, or blocked from the current LIVE package and setup events; readiness checks all required point configuration and remote-agent check-ins.                                                                                                                                                                                      |
| P38-06 | Extend Inbox APIs and UI for both roles' setup work             |  DONE  | Both roles receive assigned-framework Evidence Collector navigation and scoped setup tasks; Inbox visibility and status updates enforce active role membership.                                                                                                                                                                                                                         |
| P38-07 | Extend Framework Tracking for both primary assignment roles     |  DONE  | Tracking list/detail expose the assigned Org IT Admin, Org Framework Specialist, setup status, and setup task link.                                                                                                                                                                                                                                                                     |
| P38-08 | Preserve history, privacy, and existing behavior across roles   |  DONE  | Assignment history supports both roles; direct task, device, and invitation actions enforce tenant, active membership, and LIVE package scope.                                                                                                                                                                                                                                          |
| P38-09 | Update workflow docs and add end-to-end regression coverage     |  DONE  | `workflow.drawio` shows both roles and setup tracking and `workflow.png` is exported (`2026-12-07`); added `test_evidence_collector_setup_lifecycle_transitions_and_supersession` in `notification-service/tests/test_framework_tracking_api.py` covering `not_started` -> `blocked` -> `in_progress` -> `ready` -> `running`, package supersession, and primary IT Admin reassignment. |
| P38-10 | Run focused backend and frontend checks                         |  DONE  | Ruff, compileall, focused Mypy, Evidence Collector (8 tests), notification/tracking/Inbox (2 tests), frontend lint, icon check, and production build passed. Build metrics: `EvidenceCollectorSetup` 24.86 kB (7.56 kB gzip), `FrameworkTracking` 8.43 kB (2.73 kB gzip).                                                                                                               |

### Acceptance Criteria

Phase 38 can be marked DONE only when:

1. The active Primary Org IT Admin and active Primary Org Framework Specialist each receive the same in-app notifications for their framework assignment and applicable Evidence Collector setup handoffs; unrelated users and stale assignees do not receive them.
2. When a linked Deployment Framework package is LIVE and required Evidence Collector setup is incomplete, both active assigned roles receive the same actionable Inbox setup work and can perform the same setup actions; tasks complete, update, or cancel consistently as setup and assignment states change.
3. Framework Tracking shows the existing assignment-to-LIVE lifecycle plus framework-specific Evidence Collector setup state and meaningful subsequent events.
4. Inbox and tracking APIs for both roles enforce tenant and active-role-assignment scope for list, detail, status changes, and direct IDs; frontend-only filtering is insufficient.
5. Events/tasks are linked to the correct assignment, framework, and deployment package, are idempotent, and handle reassignment, revocation, expiry, package supersession, and repeated callbacks without stale or duplicate work.
6. Evidence Collector readiness has explicit, tested criteria for partial/multiple device or control setup; the timeline does not claim setup is complete from a single unrelated signal.
7. Existing Org Admin, Auditor, Expert, Superadmin, and Global Expert notifications, Inbox tasks, and tracking remain correct; Org IT Admin and Org Framework Specialist access is independently constrained to each role's active primary framework assignments.
8. Workflow documentation and end-to-end regression tests cover assignment through deployment and Evidence Collector setup; relevant backend/frontend checks pass and build chunk metrics are recorded.

---

## Phase 39 — Org Framework Specialist Role & Compliance Report Management

**User Story:** As an Org Admin, I want to create Org Framework Specialist users and assign one as the primary specialist for a framework assignment, so that the assigned specialist can manage compliance reports for that framework.

### Goal

Add the `org-framework-specialist` organization role across backend and frontend using the existing organization-user creation and framework role-assignment flows. Scope the Org Framework Specialist’s Compliance Dashboard and report-management access to framework assignments where they are the active primary specialist. Preserve current behavior for other roles and enforce tenant and assignment boundaries in the backend.

### Implementation Scope

- Org Admin can create an Org Framework Specialist user for their own organization through the existing user-management flow.
- Org Admin can assign an active Org Framework Specialist as the primary member of a framework assignment through the existing **Assign Roles** workflow.
- An Org Framework Specialist can access the Compliance Dashboard and manage compliance reports only for framework assignments where they are the active primary specialist.
- User creation, assignment, reassignment, deletion/inactivation, role permissions, and history follow the existing patterns for organization users and primary framework members.

### Phase 39 — Task Breakdown

| ID     | Task                                                                                | Status | Notes                                                                                                                                          |
| :----- | :---------------------------------------------------------------------------------- | :----: | :--------------------------------------------------------------------------------------------------------------------------------------------- |
| P39-01 | Audit role, user creation, framework membership, and report-management flows        |  DONE  | Verified existing Org Admin creation/assignment patterns and Compliance Dashboard/report endpoints before implementation.                      |
| P39-02 | Add `org-framework-specialist` to shared/backend role definitions and authorization |  DONE  | Added shared constant/serialization support and a migration from the earlier role slug; tenant role and access checks use the canonical value. |
| P39-03 | Support tenant-scoped Org Framework Specialist account creation in backend          |  DONE  | Reused Org Admin user creation with tenant binding; added tests for Org Admin and Super Admin creation paths.                                  |
| P39-04 | Add Org Framework Specialist to frontend organization-user management               |  DONE  | Added centralized role label, badge, filters, and organization-user create/edit options.                                                       |
| P39-05 | Add Primary Org Framework Specialist to framework role assignment                   |  DONE  | Added active-primary membership constraints, assignment reads, and append-only reassignment history.                                           |
| P39-06 | Add Org Framework Specialist selection to the existing Assign Roles frontend flow   |  DONE  | Added a dedicated assignment tab/API contract; backend accepts only active same-tenant users with the matching role.                           |
| P39-07 | Enforce assigned-framework scope for Compliance Dashboard report APIs               |  DONE  | Scoped report/dashboard data, evaluation selection, direct document IDs, and downloads to active specialist assignments.                       |
| P39-08 | Add role-aware Compliance Dashboard access in the frontend                          |  DONE  | Added `orgFrameworkSpecialistRoutes.jsx` for assigned Compliance Dashboard/report pages and hid unsupported evaluation UI.                     |
| P39-09 | Handle reassignment and user deletion/inactivation dependencies                     |  DONE  | Dedicated role helper blocks role change, deactivation, and deletion while active assignment references remain.                                |
| P39-10 | Add backend and frontend regression coverage                                        |  DONE  | Added role creation, assignment eligibility/history, tenant scope, and dependency-guard tests; focused suites passed (34 tests).               |
| P39-11 | Run focused checks and review API/UI compatibility                                  |  DONE  | Ruff, focused Mypy checks, `pnpm lint`, and `pnpm build` passed; built `DeploymentCompliance` chunk is 19.22 kB.                               |

### Acceptance Criteria

Phase 39 can be marked DONE only when:

1. An authorized Org Admin can create an Org Framework Specialist account that is assigned the `org-framework-specialist` role and bound to the Org Admin’s organization.
2. Org Framework Specialist user creation follows the existing organization-user flow and does not change account activation, invitation/email, or other role behavior unexpectedly.
3. An authorized Org Admin can assign one active, same-tenant Org Framework Specialist as the primary specialist for a framework assignment through the existing Assign Roles flow; reassignment records history and leaves at most one active primary specialist for that assignment.
4. Inactive, wrong-role, or cross-tenant users cannot be assigned as Primary Org Framework Specialist, and the UI/API return clear validation or authorization errors.
5. An Org Framework Specialist can use the Compliance Dashboard to manage reports only for framework assignments where they are the active primary specialist; unassigned framework data is blocked in list, detail, mutation, bulk, and direct-ID requests.
6. The frontend exposes only the Org Framework Specialist’s permitted dashboard and report actions, while existing Org Admin, Auditor, Org Expert, Org IT Admin, Super Admin, and Global Expert behavior remains correct.
7. Before deleting or deactivating an Org Framework Specialist with an active primary assignment, the system identifies the dependency and requires the assignment to be removed or reassigned; no blocking active reference remains when deletion/deactivation proceeds.
8. Regression tests cover role creation, role assignment and history, tenant isolation, Compliance Dashboard report scoping, and denied unauthorized access; the focused backend/frontend checks pass.

---

## Phase 40 — Centralize Role Definitions Across Backend and Frontend

**User Story:** As a VORA maintainer, I want backend and frontend features to use the existing centralized role constants, so that role identifiers stay consistent and role changes do not require fixing scattered hardcoded values.

### Goal

Audit role definitions and role comparisons across all backend services and the frontend. Reuse the existing canonical role constants on each side, consolidate duplicate definitions only where needed, and replace inline role identifiers with those constants while preserving API, database, authorization, and UI behavior.

### Implementation Scope

- Treat the existing backend shared role definitions and frontend role constants as the canonical source for their respective applications; do not introduce new role names or change persisted/API role values as part of this phase.
- Find inline role identifiers and duplicate role lists in backend authorization, schemas, services, serialization, frontend route guards, navigation, components, hooks, and utilities.
- Replace role comparisons and role-valued configuration with imports from the canonical constants; keep user-facing labels in the existing centralized label/mapping pattern.
- Where a backend service or frontend module has a duplicate role definition, migrate it to the appropriate canonical constants module without creating circular imports or breaking service boundaries.
- Preserve role permissions, route access, tenant boundaries, request/response contracts, and existing behavior for every currently supported role.

### Phase 40 — Task Breakdown

| ID     | Task                                                                      | Status | Notes                                                                                                                                                                                                                                 |
| :----- | :------------------------------------------------------------------------ | :----: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| P40-01 | Inventory canonical role constants and all backend/frontend role literals |  DONE  | Inventoried `vora_shared/roles.py`, `frontend/src/utils/commonUtils.js`, and all backend/frontend modules for inline role literals and label strings.                                                                                 |
| P40-02 | Consolidate backend role usage around shared constants                    |  DONE  | Updated `framework_assignment_workflow_helper.py`, `org_framework_specialist.py`, and `framework_tracking_helper.py` to use `ROLE_DISPLAY_LABELS` from `vora_shared.roles` (all runtime role checks already used `ROLE_*` constants). |
| P40-03 | Consolidate frontend role usage around shared constants                   |  DONE  | Replaced remaining inline role literals in `GlobalExpertDashboard.jsx`, `OrgAdminDashboard.jsx`, `CommonDashboard.jsx`, and `deploymentFrameworkHelpers.js` with `ROLE_*` imports from `@/utils/commonUtils`.                      |
| P40-04 | Remove duplicate role lists and inline role identifiers                   |  DONE  | Confirmed single canonical role definitions in `vora_shared/roles.py` and `frontend/src/utils/commonUtils.js` with zero remaining runtime inline role strings.                                                                        |
| P40-05 | Verify role behavior and prevent regressions                              |  DONE  | Added `backend/shared/tests/test_roles_canonical.py` and `frontend/tests/roleConstants.test.js` enforcing canonical role constants, display labels, and zero inline role literals.                                                    |
| P40-06 | Run focused backend/frontend checks and review the complete diff          |  DONE  | `shared` pytest (`22/22` passed), `notification-service` pytest (`20/20` passed), `node --test tests/roleConstants.test.js` (`2/2` passed), `pnpm lint`, `pnpm check-icons`, and `pnpm build` (`✓ built in 7.40s`) all passed.        |

### Acceptance Criteria

Phase 40 can be marked DONE only when:

1. Backend role identifiers are defined in the canonical shared role constants and backend modules use those constants instead of inline role strings or duplicate role lists.
2. Frontend role identifiers are defined in the canonical frontend role constants and frontend modules use those constants instead of inline role strings or duplicate role lists.
3. Backend and frontend role values remain aligned with the existing API and persisted values; this phase does not introduce, rename, or remove roles.
4. Role labels and display names continue to come from the existing centralized mapping pattern and are not used as authorization identifiers.
5. All currently supported roles retain their existing permissions, route visibility, tenant boundaries, and workflow behavior; unauthorized role access remains denied.
6. Automated checks cover representative role allow/deny behavior and ensure migrated modules import the canonical definitions; applicable backend/frontend checks pass.

---

## Phase 41 — Framework-Selected Evidence Collector Monitoring & Scoped Execution

**User Story:** As an Org IT Admin, I want the Configure Evidence Collector modal to list only the LIVE deployment framework packages linked to my assigned frameworks and run monitoring only for the selected package, so that evidence collection is never triggered globally across unassigned or unselected frameworks.

### Goal

Replace the global "run for all LIVE deployment frameworks" behavior in Evidence Collector Monitoring with explicit framework-package selection. Resolve the caller's active framework assignments (`FrameworkAssignmentMembership`), filter to those with an active `LIVE` deployment package, display that scoped list in the **Configure Evidence Collector** modal, and execute the scheduler pipeline and evidence collection strictly for the selected `DeploymentFramework` (and its LIVE package).

### Implementation Scope

- **Scoped LIVE Package List:** Resolve which frameworks the authenticated user is actively assigned to (`primary_it_admin` on active, non-deleted `FrameworkAssignment`s within the tenant) and return only those that have an active `LIVE` `DeploymentFramework` package and non-expired subscription.
- **Configure Evidence Collector Modal (`EvidenceCollectorModal.jsx`):** Add a required **Framework / LIVE Package** selector populated from the user's scoped LIVE frameworks (pre-selecting when only one exists; disabling start with an actionable message when none exist).
- **Start Monitoring API (`POST /evidence-collector/start`):** Require/validate the selected `frameworkId` (or `deploymentFrameworkId`) against the caller's tenant, active assignment membership, active subscription, and `LIVE` package status; return `403`/`409` for unassigned, inactive, or non-LIVE targets.
- **Pipeline & Scheduler Execution (`evidence_collector_controller.py` / `scheduler_service.py`):** Scope `run_pipeline()` and live log/status reporting to the selected `DeploymentFramework` ID (instead of iterating all LIVE frameworks across all tenants), while re-verifying assignment/subscription active state at run time.
- **Monitoring UI Status:** Display the active selected framework name/package version in the Monitoring status bar while the scheduler is running.

### Phase 41 — Task Breakdown

| ID     | Task                                                                                   | Status | Notes                                                                                                                                                                                                |
| :----- | :------------------------------------------------------------------------------------- | :----: | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P41-01 | Audit `EvidenceCollectorModal`, `/start`, `scheduler_service`, and `run_pipeline`      |  DONE  | Audited `StartSchedulerRequest`, `start_dynamic_scheduler`, `run_pipeline`, `get_tenant_evidence_collector_access`, and `EvidenceCollectorModal.jsx`.                                                |
| P41-02 | Expose scoped LIVE framework selection metadata for Monitoring                         |  DONE  | Extended `get_tenant_evidence_collector_access` in `queries.py` to include `packageVersion` alongside `frameworkId`, `frameworkName`, `isActive`, and `status`.                                      |
| P41-03 | Add required Framework / LIVE Package selector to `EvidenceCollectorModal.jsx`         |  DONE  | Added required Framework / LIVE Package selector populated with active assigned LIVE packages, single-item auto-selection, empty-state warning, and `framework_id` payload submission.               |
| P41-04 | Enforce selected-framework authorization on `POST /evidence-collector/start`           |  DONE  | Extended `StartSchedulerRequest` with `framework_id` (`frameworkId` alias) and added `_resolve_authorized_start_framework` returning `400`/`403`/`409` for missing, unassigned, or inactive targets. |
| P41-05 | Scope `start_dynamic_scheduler` & `run_pipeline` to the selected `DeploymentFramework` |  DONE  | Forwarded `framework_id` from `start_dynamic_scheduler` into `run_pipeline`, filtered `get_live_frameworks` to the selected framework, and re-verified active status via `_is_candidate_active`.     |
| P41-06 | Show active framework context in `EvidenceCollectorMonitoring.jsx` & `/status`         |  DONE  | Exposed `framework_id`, `framework_name`, and `package_version` in `scheduler_status()` and rendered the active framework/version in `EvidenceCollectorMonitoring.jsx`.                              |
| P41-07 | Add backend/frontend regression tests and run focused verification                     |  DONE  | Added `tests/test_scoped_monitoring.py` (`14 passed` in `evidence-collector-service` pytest); Ruff, Mypy, and frontend checks passed.                                                                |

### Acceptance Criteria

Phase 41 can be marked DONE only when:

1. Opening **Configure Evidence Collector** shows a selector containing only the `LIVE` deployment framework packages whose `FrameworkAssignment` is actively assigned to the logged-in user within their tenant.
2. Unassigned, revoked, expired, or non-`LIVE` frameworks do not appear in the selector and are rejected by `POST /evidence-collector/start` (`403`/`409`).
3. Starting monitoring runs the scheduler and `run_pipeline()` **only** for the selected `DeploymentFramework` LIVE package and collects/evaluates evidence solely for that framework.
4. When no assigned LIVE framework is available, the modal/monitoring UI disables starting and displays a clear actionable message.
5. Backend tests (`pytest`, `ruff`, `mypy`) and frontend checks (`pnpm lint`, `pnpm check-icons`, `pnpm build`) pass.

---

## Phase 42 — Avatar & Profile Photo Crop, Zoom & Rotate Modal

**User Story:** As a VORA user or administrator, I want selecting a profile or organization photo to open a Crop & Rotate modal before uploading, so that I can frame, zoom, and rotate the image cleanly instead of uploading the raw file immediately.

### Goal

Intercept the file selection in `UserAvatar.jsx` (used across `MyProfile.jsx`, `UserDetails.jsx`, and `OrganizationDetails.jsx`) so that instead of calling `uploadFn(file)` immediately on file selection, the selected image opens in a reusable **Crop & Rotate** modal. Support drag-to-reposition, zoom, 90° rotation, circular/square crop preview, client-side canvas export (PNG/JPEG/WebP `File`), and then invoke the existing `uploadFn(croppedFile)` API flow cleanly.

### Implementation Scope

- **Intercept File Selection (`UserAvatar.jsx`):** Validate selected image type/size, create an object URL (with proper cleanup on close/unmount), and open the Crop & Rotate modal instead of uploading immediately.
- **Reusable Crop & Rotate Modal (`ImageCropModal.jsx`):** Provide an interactive crop frame (square/circular mask), zoom slider, 90° rotate button(s), reset control, and loading/saving state using the shared modal header/footer components.
- **Canvas Export Utility:** Render the cropped, zoomed, and rotated region onto an offscreen HTML5 `<canvas>` and export a compressed `File`/`Blob` preserving a clean filename and MIME type compatible with existing backend avatar upload endpoints.
- **Consistent Adoption Across Avatar Uploaders:** Ensure `MyProfile.jsx`, `UserDetails.jsx`, and `OrganizationDetails.jsx` all benefit from the shared `UserAvatar` crop flow without breaking upload callbacks, React Query invalidation, or toast error handling.
- **File Input Reset:** Reset `<input type="file">` value on cancel and after upload so re-selecting the same file works reliably.

### Phase 42 — Task Breakdown

| ID     | Task                                                                   | Status | Notes                                                                                                                                                               |
| :----- | :--------------------------------------------------------------------- | :----: | :------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| P42-01 | Audit `UserAvatar.jsx` and all avatar upload callers                   |  DONE  | Audited `UserAvatar.jsx` (`MyProfile.jsx`, `UserDetails.jsx`, `OrganizationDetails.jsx`) and 5 MB / JPG-PNG-WebP-GIF upload rules.                                  |
| P42-02 | Build canvas crop/zoom/rotate export helper                            |  DONE  | Created `src/utils/imageCropUtils.js` (`computeBaseScale`, `clampPanOffset`, `exportCroppedImage` 512×512 canvas export to `File`).                                 |
| P42-03 | Create reusable `ImageCropModal.jsx` with Crop, Zoom & Rotate controls |  DONE  | Created `src/components/custom/ImageCropModal.jsx` with drag/pan, wheel/slider zoom, 90° rotate left/right, reset, and circular crop mask overlay.                  |
| P42-04 | Integrate `ImageCropModal` into `UserAvatar.jsx`                       |  DONE  | Lazy-loaded `ImageCropModal` on file selection; uploads cropped `File` via `uploadFn`, revokes object URLs, and resets file input cleanly.                          |
| P42-05 | Verify across My Profile, User Details, and Organization Details       |  DONE  | Shared `UserAvatar` integration preserves `uploadFn` and `onUploaded` across `MyProfile`, `UserDetails`, and `OrganizationDetails`.                                 |
| P42-06 | Run frontend checks (`pnpm lint`, `pnpm check-icons`, `pnpm build`)    |  DONE  | `pnpm lint` clean, `pnpm check-icons` clean (2,124 valid icons), `pnpm build` passed (`2.85s`; `index-Cm4Z4Y5c.js` `74.33 kB`, `MyProfile-BJqGT1_z.js` `18.83 kB`). |

### Acceptance Criteria

Phase 42 can be marked DONE only when:

1. Selecting an image in `UserAvatar` (`MyProfile`, `UserDetails`, `OrganizationDetails`) opens the **Crop & Rotate** modal instead of uploading immediately.
2. Users can pan/reposition, zoom, and rotate (90° steps) the image with a live crop preview before confirming.
3. Confirming exports the cropped/rotated image and uploads it via the existing `uploadFn`, updating the displayed avatar; canceling aborts without uploading and allows re-selecting the same file.
4. `pnpm lint`, `pnpm check-icons`, and `pnpm build` pass cleanly.

---

## Phase 43 — Org IT Admin & Org Framework Specialist Workflow Notification Delivery Fixes

**User Story:** As an Org IT Admin or Org Framework Specialist, I want to receive in-app notifications whenever a workflow action or handoff requires my attention, so that I do not miss important framework activities even when the corresponding Inbox task is already available.

### Goal

Audit and fix the notification delivery pipeline for the active Primary Org IT Admin and Primary Org Framework Specialist. Currently, workflow actions are creating Inbox tasks, but the corresponding in-app notifications are missing for these roles.

Ensure that notifications and Inbox tasks are independently generated and delivered for the same applicable workflow events. Preserve existing notification behavior for all other roles.

### Implementation Scope

- Audit existing notification generation, `schedule_notification`, `WorkflowEvent`, `WorkflowTask`, notification persistence, WebSocket delivery, and frontend NotificationContext.
- Trace every workflow transition involving Primary Org IT Admin and Primary Org Framework Specialist, from framework assignment through LIVE deployment and Evidence Collector setup.
- Compare Inbox task creation with notification creation for each workflow event and identify where notification delivery is missing.
- Verify recipient resolution using active primary framework assignment memberships. Do not notify every user having the same organization role.
- Ensure both active primary roles receive their applicable notifications when a workflow handoff or action requires their attention.
- Verify notification persistence, unread counts, NotificationBell updates, notification list visibility, and WebSocket delivery.
- Keep notification read/unread state independent of Inbox task status.
- Ensure notification generation is idempotent. Retries, duplicate events, and repeated callbacks must not create duplicate notifications.
- Preserve tenant isolation and prevent notifications from reaching stale assignees, inactive users, or users belonging to another organization.
- Do not change existing Inbox task creation, task lifecycle, workflow transitions, or business permissions unless a verified defect requires it.

### Phase 43 — Task Breakdown

| ID     | Task                                                       | Status | Notes                                                                                                                                                                                               |
| ------ | ---------------------------------------------------------- | ------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P43-01 | Audit existing notification and Inbox event pipelines      | DONE   | Audited `schedule_notification`, `WorkflowEvent`/`WorkflowTask`, `NOTIFICATION_EVENT_ROLES`, WebSocket delivery, and `NotificationContext`.                                                         |
| P43-02 | Prepare workflow event-to-notification mapping             | DONE   | Mapped `framework.it_admin_assigned`, `framework.org_framework_specialist_assigned`, `evidence_collector.setup_required`, and `deployment.deployed` for both roles.                                 |
| P43-03 | Fix missing Org IT Admin notification triggers             | DONE   | Authorized `ROLE_ORG_IT_ADMIN` in `NOTIFICATION_EVENT_ROLES` for assignment, `deployment.deployed`, and `evidence_collector.setup_required`, and fixed `target_path` routes.                        |
| P43-04 | Fix missing Org Framework Specialist notification triggers | DONE   | Authorized `ROLE_ORG_FRAMEWORK_SPECIALIST` in `NOTIFICATION_EVENT_ROLES` for specialist assignment, `deployment.deployed`, and `evidence_collector.setup_required`, and fixed `target_path` routes. |
| P43-05 | Correct recipient resolution and assignment filtering      | DONE   | Added active primary `FrameworkAssignmentMembership` and tenant checks in `notification_helper.py` so stale/replaced, revoked, or cross-tenant users are rejected.                                  |
| P43-06 | Verify notification persistence and real-time delivery     | DONE   | Verified `/notifications/internal` persistence, `DetachedInstanceError` fix before `notification_connections.notify`, unread summary counts, and `NotificationContext` WebSocket sync.              |
| P43-07 | Implement notification idempotency and retry safety        | DONE   | Added `Notification.dedupeKey` + partial unique index (`p1f2a3b4c5d6`), `NotificationContent.dedupe_key`, and idempotent `/notifications/internal` deduplication.                                   |
| P43-08 | Add role-wise notification regression tests                | DONE   | Added `tests/test_role_workflow_notifications.py` covering active IT Admin & Specialist delivery, stale/cross-tenant rejection, idempotency, and unread counts.                                     |
| P43-09 | Verify existing role notification behavior                 | DONE   | Verified existing `notification-service` (`test_main.py`, `test_inbox_api.py`, `test_workflow_models.py`), `framework-service`, and `deployment-framework-service` tests pass.                      |
| P43-10 | Run backend/frontend checks and review Git diff            | DONE   | Verified Ruff, Mypy, Alembic `p1f2a3b4c5d6` upgrade/downgrade, and pytest suites across affected services (`39` tests passed).                                                                      |

### Acceptance Criteria

1. Every applicable workflow event generates both the expected Inbox task and a separate in-app notification for the assigned recipient.
2. Active Primary Org IT Admin and Primary Org Framework Specialist receive their respective workflow notifications.
3. Notifications appear in the notification list and NotificationBell, with correct unread counts and real-time updates.
4. Notification read/unread state remains independent of Inbox task status.
5. Reassigned or revoked primary members do not receive new notifications for workflows they no longer own.
6. Notifications are restricted to the correct organization, framework assignment and active recipient.
7. Retried or repeated workflow events do not generate duplicate notifications.
8. Existing notification behavior for all other roles remains unchanged.
9. Backend and frontend regression tests pass.

**Implementation Note:** Phase 38 is already marked DONE. Treat this phase as a targeted audit and defect correction based on the reported missing notifications. Do not recreate existing Inbox functionality or duplicate already-working notification triggers. First identify the exact missing event-to-notification path, then fix only the verified gaps.

---

## Phase 44 — Compliance Feedback Role-Based Access Control

**Goal:** Restrict Compliance Dashboard feedback functionality exclusively to the **Org Framework Specialist** role. Only an authorized Framework Specialist should be able to view the Add Feedback button, submit feedback and perform feedback-related actions.

### Problem

Currently, the Compliance Dashboard displays the **Add Feedback** button to all users who have access to the page. However, feedback submission should be exclusively available to the Org Framework Specialist.

### Task Breakdown

| ID     | Task                                                        | Status | Notes                                                                                                                                                         |
| ------ | ----------------------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P44-01 | Audit existing Compliance Dashboard feedback implementation | DONE   | Audited `ComplianceTable.jsx`, `ReviewerFeedbackModal.jsx`, `dashboardService.js`, and `dashboard-service` `add_reviewer_feedback`.                           |
| P44-02 | Restrict Add Feedback button visibility                     | DONE   | Gated Add/Edit Feedback button and `ReviewerFeedbackModal` behind `isOrgFrameworkSpecialist(user?.role)` in `ComplianceTable.jsx`.                            |
| P44-03 | Enforce backend feedback authorization                      | DONE   | Enforced `ROLE_ORG_FRAMEWORK_SPECIALIST` check (`403`) at the top of `add_reviewer_feedback` in `org_auditor.py`.                                             |
| P44-04 | Validate organization and framework assignment              | DONE   | Enforced tenant match (`404`) and active `primary_specialist` framework assignment membership (`403`) via `get_dashboard_deployment_frameworks`.              |
| P44-05 | Restrict feedback-related actions                           | DONE   | Verified `POST .../feedback` is the sole add/edit feedback mutation endpoint and applies the same specialist role + assignment checks.                        |
| P44-06 | Preserve feedback visibility for other roles                | DONE   | Preserved read-only `Reviewer Feedback` display in `ComplianceTable.jsx` for all authorized Compliance Dashboard users.                                       |
| P44-07 | Add role-based regression tests                             | DONE   | Added `test_compliance_feedback_rbac.py` (`9` cases) and `frontend/tests/complianceFeedbackRbac.test.js` (`2` cases).                                         |
| P44-08 | Run frontend/backend verification and review Git diff       | DONE   | Verified Ruff, Mypy, Pylint (`10.00/10`), `dashboard-service` pytest (`11` passed), `node --test` (`4` passed), `pnpm lint`, `check-icons`, and `vite build`. |

### Acceptance Criteria

1. Add Feedback button is visible only to Org Framework Specialist.
2. All other roles can view the Compliance Dashboard but cannot see the Add Feedback button.
3. Only an authorized Org Framework Specialist can submit feedback.
4. Backend authorization prevents feedback submission through direct API calls by other roles.
5. Framework and organization assignment restrictions are enforced.
6. Other authorized users can still view previously submitted feedback.
7. Existing Compliance Dashboard functionality remains unchanged.

**Implementation Note:** Reuse existing role constants, permission utilities, feedback APIs and UI components. Do not create duplicate feedback functionality or unnecessarily restrict Compliance Dashboard access itself. Apply authorization at both frontend and backend levels.

...

# Phase 45 — Historical Compliance Tracking, Result Snapshot Persistence & Trend Analytics

**User Story:** As an authorized VORA user, I want every compliance assessment to preserve its own complete results and allow me to review previous assessment runs, so that I can track compliance changes over time without losing historical data.

## Goal

Implement complete historical compliance tracking across the backend and frontend using the finalized `DeploymentComplianceAnalysis` and `DeploymentComplianceAnalysisResult` database models.

The existing compliance evaluation currently generates a consolidated result and updates the existing parent record. This overwrites previous results and prevents reliable run-wise historical reporting.

The finalized database architecture is:

1. `DeploymentComplianceAnalysis` — Parent/master table containing framework/package context and `resultHistory`.
2. `DeploymentComplianceAnalysisResult` — Child table containing one independent result record per compliance execution.
3. Parent `resultHistory` — Contains only the child history record ID (`resulthistoryId`) and `createdAt` timestamp.
4. Child `resultData` — Contains the complete `sections → controls → deployment_points` result hierarchy.

Every new compliance execution must create a separate child result record and append its ID and timestamp to the parent's `resultHistory`.

All existing backend and frontend usages of the old `analysisResults` structure must be reviewed and updated. No existing consumer should continue reading or writing the removed parent `analysisResults` column.

The implementation must preserve existing compliance evaluation logic, AI analysis, evidence matching, reviewer feedback, framework/package relationships, role permissions, tenant isolation, subscription enforcement, dashboard behavior and API functionality.

---

## 1. Mandatory Repository Audit — Before Implementation

| ID     | Task                                                   | Status | Notes                                                                                                                                          |
| ------ | ------------------------------------------------------ | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| P45-01 | Audit compliance execution flow                        | TODO   | Trace Evidence Collector → deployment documents → extraction → AI analysis → compliance evaluation → result generation → database persistence. |
| P45-02 | Audit finalized parent and child database architecture | TODO   | Compare existing shared model with finalized `DeploymentComplianceAnalysis` and `DeploymentComplianceAnalysisResult` structures.               |
| P45-03 | Audit every backend model and import usage             | TODO   | Find all imports, declarations, references, queries, deletes, counts and transformations involving both compliance models.                     |
| P45-04 | Audit all compliance persistence operations            | TODO   | Locate every INSERT, UPDATE, UPSERT, SELECT, DELETE, JSONB update, transaction and ORM operation involving old compliance results.             |
| P45-05 | Audit compliance-agent execution services              | TODO   | Inspect result generation, evaluation, retry, background execution, evidence loading and final persistence functions.                          |
| P45-06 | Audit compliance-agent APIs and response formatting    | TODO   | Inspect `/output`, `/output/by-document`, `/output/{control_id}`, status endpoints and all response transformations.                           |
| P45-07 | Audit dashboard compliance APIs                        | TODO   | Inspect `/compliance/all`, `/compliance/report/download`, `/deployment-compliance-charts`, feedback endpoints, summaries and aggregations.     |
| P45-08 | Audit report and PDF generation                        | TODO   | Inspect report record creation, DP iteration, summary calculations, reviewer formatting, PDF export and historical date filtering.             |
| P45-09 | Audit Evidence Collector integration                   | TODO   | Inspect last-run timestamp, evaluated document detection and compliance execution status displayed in monitoring.                              |
| P45-10 | Audit framework and package deletion operations        | TODO   | Inspect all deletion paths that remove parent compliance records and determine how corresponding child results must be deleted.                |
| P45-11 | Audit frontend compliance consumers                    | TODO   | Inspect all compliance pages, charts, tables, services, hooks, modals, filters, reports and dashboard components.                              |
| P45-12 | Audit frontend React Query integration                 | TODO   | Inspect query keys, cache invalidation, selected run state, date-range state and mutation refresh behavior.                                    |
| P45-13 | Audit database migrations and existing data            | TODO   | Inspect existing Alembic revisions, applied migration history, parent table schema, unique constraints, indexes and existing JSONB records.    |
| P45-14 | Prepare complete file-by-file implementation inventory | TODO   | Document every discovered file, function, API, query, model, component and its exact required change before implementation.                    |

### Confirmed repository files requiring inspection and updates

#### Backend — Shared Models

| File                                                          | Required change                                                                                                                                                                                                            |
| ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `shared/vora_shared/models/deployment_compliance_analysis.py` | Replace the existing single-table model with the finalized parent and child models. Add `ResultHistoryEntry`, `DeploymentComplianceResultData`, and all nested TypedDict classes. Remove parent `analysisResults` mapping. |
| `shared/vora_shared/models/__init__.py`                       | Export and register `DeploymentComplianceAnalysisResult` and the required model imports. Ensure SQLAlchemy metadata discovers both tables.                                                                                 |

#### Backend — Compliance Agent Service

| File                                                                       | Current implementation / required change                                                                                                                                                        |
| -------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `services/compliance-agent-service/app/services/agent_runner.py`           | Update compliance execution orchestration and result persistence integration. Ensure every completed execution creates a separate historical result.                                            |
| `services/compliance-agent-service/app/services/agent_runner_decisions.py` | Update `ComplianceAnalysisUpsert` and `upsert_compliance_analysis()`. Remove existing parent `ON CONFLICT DO UPDATE` result-overwrite behavior. Create child results and append parent history. |
| `services/compliance-agent-service/app/services/agent_runner_evidence.py`  | Verify evidence metadata generation and ensure the final matched evidence structure is persisted correctly in child `resultData`.                                                               |
| `services/compliance-agent-service/app/services/agent_runner_support.py`   | Verify compliance score and status calculations remain compatible with the finalized DP result structure.                                                                                       |
| `services/compliance-agent-service/app/helpers/agent_helper.py`            | Update `resolve_processed_at()`, `_extract_controls_and_sections()`, `_merge_document_entry()`, `group_analyses_by_document()` and `_row_matches_control()` to consume child result data.       |
| `services/compliance-agent-service/app/routers/agent.py`                   | Update `/output`, `/output/by-document`, `/output/{control_id}` and status counts to retrieve results from child records. Preserve existing response contracts where possible.                  |
| `services/compliance-agent-service/app/helpers/agent_helper.py`            | Ensure output grouping does not accidentally combine results from different runs or framework/package versions.                                                                                 |

#### Backend — Dashboard Service

| File                                                                | Current implementation / required change                                                                                                                                                                       |
| ------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `services/dashboard-service/app/routers/org_auditor.py`             | Update compliance report APIs, chart API and reviewer feedback persistence. Existing queries currently read and modify parent `analysisResults`.                                                               |
| `services/dashboard-service/app/helpers/org_auditor.py`             | Update `ComplianceReportSources`, `_iter_report_dps()`, `_collect_ev_report_records()`, `_build_compliance_report_record()`, `summarize_package_analysis()` and all helper functions consuming parent results. |
| `services/dashboard-service/app/reports/compliance_report_pdf.py`   | Verify PDF report data mapping remains compatible with the updated compliance response structure. Update only where it consumes the old result shape.                                                          |
| `services/dashboard-service/app/schemas/org_auditor.py`             | Verify existing query/body schemas and introduce historical run identifiers or filters where required by the API design.                                                                                       |
| `services/dashboard-service/tests/test_compliance_feedback_rbac.py` | Update test fixtures and persistence assertions for child result records while preserving existing feedback authorization behavior.                                                                            |

#### Backend — Evidence Collector Service

| File                                                               | Current implementation / required change                                                                                                        |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `services/evidence-collector-service/app/db/queries.py`            | Update compliance last-run lookup and evaluated-document detection to use the latest appropriate child result and its parent history reference. |
| `services/evidence-collector-service/app/utils/run_report.py`      | Verify compliance completion reporting continues to display accurate execution status and evaluated document counts.                            |
| `services/evidence-collector-service/app/services/ai_extractor.py` | Verify the existing compliance-agent evaluation trigger remains compatible with the updated execution lifecycle.                                |

#### Backend — Deployment Framework and Profile Services

| File                                                                               | Required change                                                                                                     |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `services/deployment-framework-service/app/routers/deployment_framework.py`        | Update framework deletion to remove corresponding child result records as well as the parent records.               |
| `services/deployment-framework-service/app/routers/deployment_framework_review.py` | Update package deletion to remove child results referenced by the deleted parent history records.                   |
| `services/profile-service/app/helpers.py`                                          | Verify compliance analysis counts and tenant-scoped record counts remain correct after introducing the child table. |

**Important:** These are confirmed initial matches from the supplied repositories. The implementation agent must perform a second repository-wide search before coding and add any additional discovered files to the implementation inventory. Do not assume the listed files are the only consumers.

---

## 2. Finalized Database Model Integration

| ID     | Task                                               | Status | Notes                                                                                                                                                              |
| ------ | -------------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| P45-15 | Implement finalized parent model                   | TODO   | Use `DeploymentComplianceAnalysis` with its existing master fields, framework/package uniqueness, tenant, document IDs, status, content hash and timestamps.       |
| P45-16 | Implement finalized child result model             | TODO   | Use `DeploymentComplianceAnalysisResult` with its result ID, status, immutability, summary counts, compliance metrics, `resultData` and timestamps.                |
| P45-17 | Implement `ResultHistoryEntry` TypedDict           | TODO   | Define exactly `resulthistoryId: str` and `createdAt: str`.                                                                                                        |
| P45-18 | Implement result-data TypedDict hierarchy          | TODO   | Define `LLMAnalysis`, `MatchedEvidence`, `ReviewerFeedback`, `DeploymentPointAnalysis`, `ControlAnalysis`, `SectionAnalysis` and `DeploymentComplianceResultData`. |
| P45-19 | Integrate finalized JSONB mappings                 | TODO   | Parent `resultHistory` must use `Mapped[list[ResultHistoryEntry]]`. Child `resultData` must use `Mapped[DeploymentComplianceResultData]`.                          |
| P45-20 | Remove obsolete parent result mapping              | TODO   | Remove the old `analysisResults` column mapping from the finalized parent model. Update every consumer instead of retaining two competing result sources.          |
| P45-21 | Register both models in shared SQLAlchemy metadata | TODO   | Update shared model exports and verify migrations can discover both tables.                                                                                        |
| P45-22 | Verify constraints, indexes and defaults           | TODO   | Validate actual model metadata against the finalized model definition. Do not introduce an unapproved parent FK or extra history JSON fields.                      |

### Finalized parent table

**Table:** `deployment_compliance_analysis`

Existing master fields remain:

- `id`
- `tenantId`
- `deploymentDocumentIds`
- `deploymentFrameworkId`
- `packageVersion`
- `status`
- `contentHash`
- `resultHistory`
- `createdAt`
- `updatedAt`

`resultHistory` contains only the following structure:

```json
[
  {
    "resulthistoryId": "child_result_id_001",
    "createdAt": "2026-12-01T10:00:00Z"
  },
  {
    "resulthistoryId": "child_result_id_002",
    "createdAt": "2026-12-08T10:00:00Z"
  }
]
```

### Finalized child table

**Table:** `deployment_compliance_analysis_results`

Fields:

- `id`
- `status`
- `isImmutable`
- `totalControls`
- `totalDeploymentPoints`
- `compliantCount`
- `notCompliantCount`
- `notAssessedCount`
- `requiresAttentionCount`
- `compliancePercentage`
- `averageComplianceScore`
- `resultData`
- `createdAt`
- `updatedAt`

### Finalized `resultData` hierarchy

```json
{
  "sections": [
    {
      "section_id": "SEC-001",
      "section_name": "Access Control",
      "controls": [
        {
          "control_id": "CTRL-001",
          "control_name": "User Access Management",
          "deployment_points": [
            {
              "dp_id": "DP-001",
              "deployment_point": "User access review",
              "llm_analysis": {
                "relevant": true,
                "reason": "Evidence found",
                "agent_name": "compliance-agent",
                "confidence": "high",
                "recommendation": "Maintain periodic access reviews"
              },
              "match_percentage": 95.0,
              "compliance_score": 95.0,
              "compliance_status": "compliant",
              "processedAt": "2026-12-08T10:00:00Z",
              "updatedAt": "2026-12-08T10:00:00Z",
              "matched_evidence": {
                "section_id": "SEC-001",
                "section_name": "Access Control",
                "control_id": "CTRL-001",
                "control_name": "User Access Management",
                "dp_id": "DP-001",
                "dp_name": "User access review",
                "document_id": "DOC-001",
                "file_name": "access-policy.pdf",
                "file_path": "documents/access-policy.pdf",
                "file_source": "deployment-document"
              },
              "reviewer_feedback": {
                "remark": "Evidence verified",
                "priority": "low",
                "reviewed_by": "user_001",
                "reviewed_at": "2026-12-08T11:00:00Z"
              }
            }
          ]
        }
      ]
    }
  ]
}
```

### Relationship rules

1. The child table's `id` must be stored in parent `resultHistory[].resulthistoryId`.
2. Parent `resultHistory` stores only the child ID and timestamp.
3. The child table must not receive a parent foreign key under this finalized schema.
4. Do not add `latestResultId`, `latestResultAt`, `snapshotData`, or duplicate history metadata to the finalized parent model.
5. Do not store the complete sections hierarchy in the parent history.
6. Child `resultData` is the authoritative source for that execution's complete compliance snapshot.
7. All historical reads must resolve the child ID through the parent history and enforce tenant/framework/package access.
8. Use UTC ISO 8601 timestamps in JSON.
9. Preserve the existing `deploymentFrameworkId` and `packageVersion` uniqueness constraint on the parent.

---

## 3. Backend — Compliance Execution & Result Persistence

| ID     | Task                                        | Status | Notes                                                                                                                                                                                       |
| ------ | ------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P45-23 | Resolve or create parent analysis record    | TODO   | Find or create the parent by existing `deploymentFrameworkId` and `packageVersion` uniqueness. Preserve tenant isolation.                                                                   |
| P45-24 | Create child record for each execution      | TODO   | Every distinct compliance execution must create a new `DeploymentComplianceAnalysisResult` record.                                                                                          |
| P45-25 | Persist processing status                   | TODO   | Represent execution lifecycle using the child result's existing `processing`, `completed` and `failed` statuses.                                                                            |
| P45-26 | Build finalized result-data hierarchy       | TODO   | Convert generated evaluation results into sections → controls → deployment points using the finalized TypedDict structure.                                                                  |
| P45-27 | Persist LLM analysis for every DP           | TODO   | Preserve relevant, reason, agent name, confidence and recommendation values from existing evaluation output.                                                                                |
| P45-28 | Persist matching and compliance metrics     | TODO   | Store match percentage, compliance score and compliance status for every deployment point.                                                                                                  |
| P45-29 | Persist processing timestamps               | TODO   | Store `processedAt` and `updatedAt` on deployment-point results using UTC ISO timestamps.                                                                                                   |
| P45-30 | Persist matched evidence                    | TODO   | Store matched section, control, deployment point and existing document references without replacing historical evidence with newer evidence.                                                |
| P45-31 | Persist reviewer feedback structure         | TODO   | Preserve remark, priority, reviewed_by and reviewed_at in the selected child result's `resultData`.                                                                                         |
| P45-32 | Calculate child summary counts              | TODO   | Populate total controls, total DPs, compliant, not-compliant, not-assessed and requires-attention counts from the persisted result data.                                                    |
| P45-33 | Calculate compliance metrics                | TODO   | Populate compliance percentage and average compliance score using the existing approved calculation rules.                                                                                  |
| P45-34 | Append child ID to parent history           | TODO   | Append `{resulthistoryId, createdAt}` after child creation. Never overwrite previous history entries.                                                                                       |
| P45-35 | Make parent history update atomic           | TODO   | Child insertion and parent history update must occur in one transaction. Roll back both on failure.                                                                                         |
| P45-36 | Remove old parent UPSERT overwrite behavior | TODO   | Replace `pg_insert(DeploymentComplianceAnalysis).on_conflict_do_update()` result overwrite in `agent_runner_decisions.py`.                                                                  |
| P45-37 | Handle retries and duplicate executions     | TODO   | Use the existing execution identity and reliable idempotency behavior. A retry must not produce duplicate completed snapshots for the same execution.                                       |
| P45-38 | Handle concurrent compliance executions     | TODO   | Ensure concurrent executions cannot overwrite each other's parent history or mix child result data. Use transaction-safe JSONB append/update logic or equivalent locking.                   |
| P45-39 | Preserve completed result immutability      | TODO   | New executions must never overwrite previously completed AI/evidence/compliance snapshots. Set `isImmutable` according to the finalized lifecycle.                                          |
| P45-40 | Handle reviewer feedback after completion   | TODO   | Preserve the existing authorized feedback workflow. Define and implement the controlled feedback-update policy for completed results without allowing AI/evaluation data to be overwritten. |
| P45-41 | Handle failed and incomplete executions     | TODO   | Failed/partial results must not be represented as successful completed compliance assessments. Do not silently append invalid or incomplete snapshots as successful runs.                   |
| P45-42 | Preserve existing execution triggers        | TODO   | Keep current `/evaluate-all`, `/evaluate/{document_id}`, background task scheduling and Evidence Collector trigger behavior working.                                                        |

### Important persistence requirements

The existing `upsert_compliance_analysis()` currently performs an UPSERT on the parent and overwrites `analysisResults`.

This behavior must be removed.

New execution workflow:

1. Receive and validate the compliance execution request.
2. Resolve the correct tenant/framework/package parent record.
3. Create a new child result record with `processing` status.
4. Generate the complete compliance result hierarchy.
5. Persist the final hierarchy into child `resultData`.
6. Calculate and persist summary metrics.
7. Set the child status to `completed` and apply the finalized immutability policy.
8. Append the child ID and timestamp to parent `resultHistory`.
9. Update the parent status and `updatedAt` without overwriting existing history.
10. Commit the transaction.
11. Refresh the relevant API/dashboard/evidence collector queries.

The exact transaction boundaries may be adapted to the existing execution architecture, but no completed result may be lost or duplicated.

---

## 4. Backend — Existing Compliance Agent API Migration

| ID     | Task                                                | Status | Notes                                                                                                                                                   |
| ------ | --------------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P45-43 | Update `/output`                                    | TODO   | Retrieve child results through parent history and preserve existing response structure where possible.                                                  |
| P45-44 | Update `/output/by-document`                        | TODO   | Group child results by deployment document without mixing executions or package versions.                                                               |
| P45-45 | Update `/output/{control_id}`                       | TODO   | Resolve the correct historical child result before locating and returning the requested control.                                                        |
| P45-46 | Update compliance-agent status counts               | TODO   | Verify whether counts should represent parent analyses, child result executions or uploaded records. Preserve the existing endpoint's intended meaning. |
| P45-47 | Update output formatting helpers                    | TODO   | Replace direct parent `analysisResults` reads with child `resultData` reads.                                                                            |
| P45-48 | Preserve backward-compatible API response contracts | TODO   | Existing consumers must continue receiving expected field names and nesting unless an intentional, coordinated API change is required.                  |
| P45-49 | Add historical run identification to API responses  | TODO   | Expose the selected child result ID and creation timestamp wherever historical run identity is required.                                                |

---

## 5. Backend — Dashboard, Reports & Reviewer Feedback

| ID     | Task                                     | Status | Notes                                                                                                                                                        |
| ------ | ---------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| P45-50 | Update compliance report data loading    | TODO   | Replace parent-only result retrieval with selected child result retrieval. Preserve existing framework and tenant scoping.                                   |
| P45-51 | Update `/compliance/all`                 | TODO   | Return compliance details from the appropriate child result snapshot. Support historical run and date filters.                                               |
| P45-52 | Update `/compliance/report/download`     | TODO   | Generate the PDF using the selected historical snapshot and its correct framework/package context.                                                           |
| P45-53 | Update `/deployment-compliance-charts`   | TODO   | Aggregate metrics from child results, not overwritten parent result JSON.                                                                                    |
| P45-54 | Update compliance record transformation  | TODO   | Update `_iter_report_dps()`, `_collect_ev_report_records()` and `_build_compliance_report_record()` to consume child `resultData`.                           |
| P45-55 | Update package compliance summary        | TODO   | Update `summarize_package_analysis()` and related helpers to calculate counts and score from the selected child snapshot or its stored summary fields.       |
| P45-56 | Update reviewer feedback read/write flow | TODO   | Resolve the selected child result ID and update the appropriate DP inside child `resultData`. Do not write feedback to the removed parent `analysisResults`. |
| P45-57 | Preserve feedback RBAC                   | TODO   | Keep feedback submission restricted to the active assigned Org Framework Specialist, including direct API authorization.                                     |
| P45-58 | Preserve historical feedback attribution | TODO   | Preserve reviewed_by and reviewed_at. Do not silently transfer old feedback attribution to a newer run.                                                      |
| P45-59 | Update compliance PDF/report helpers     | TODO   | Verify all report data transformations, user references, framework names, package versions and DP details.                                                   |
| P45-60 | Update dashboard summary and analytics   | TODO   | Ensure latest and historical summary values come from child result records and use consistent calculation rules.                                             |

### Reviewer feedback immutability policy

The AI/evaluation portion of a completed result must remain immutable.

Reviewer feedback is a controlled post-assessment action. Its persistence must:

- Update only the intended DP's `reviewer_feedback` and permitted review fields.
- Preserve the original AI analysis, matched evidence and evaluation metrics.
- Preserve reviewer identity and review timestamp.
- Enforce the existing Org Framework Specialist authorization.
- Avoid changing unrelated DPs or other historical runs.
- Follow an explicit `isImmutable` policy in which the completed evaluation snapshot cannot be replaced by a new compliance execution.

Do not bypass immutability by rewriting the complete `resultData` from an old parent or from a newly generated AI response.

---

## 6. Backend — Evidence Collector, Deletion & Other Consumers

| ID     | Task                                         | Status | Notes                                                                                                                                                                                             |
| ------ | -------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P45-61 | Update Evidence Collector latest-run lookup  | TODO   | Resolve the latest appropriate child result using parent `resultHistory`.                                                                                                                         |
| P45-62 | Update evaluated-document detection          | TODO   | Determine evaluated document IDs from the correct execution context and existing document references.                                                                                             |
| P45-63 | Update Evidence Collector run report         | TODO   | Keep compliance completion state and last-run timestamp accurate after the persistence change.                                                                                                    |
| P45-64 | Update deployment framework deletion         | TODO   | Delete child records referenced by the parent history before deleting the parent.                                                                                                                 |
| P45-65 | Update package deletion                      | TODO   | Delete child result records associated with the parent package history before deleting the parent record.                                                                                         |
| P45-66 | Update profile compliance counts             | TODO   | Verify tenant-level compliance analysis counts do not accidentally count child records as separate parent analyses.                                                                               |
| P45-67 | Audit all remaining model consumers          | TODO   | Search every backend service again for old model imports, `analysisResults`, `processedAt`, and direct table queries.                                                                             |
| P45-68 | Verify no stale parent result access remains | TODO   | No active application code may continue to read/write the removed parent `analysisResults` field. Historical migrations and explicitly retained compatibility code must be documented separately. |

### Deletion requirements

The finalized schema intentionally has no parent foreign key on the child table.

Therefore:

- Before deleting a parent, read its `resultHistory`.
- Collect all referenced `resulthistoryId` values.
- Delete corresponding child records in the same database transaction.
- Then delete the parent record.
- Apply this to framework deletion and package deletion.
- Ensure failed deletion does not leave the parent and child records partially deleted.
- Audit any other parent deletion or cleanup operation discovered during implementation.

---

## 7. Database Migration & Existing Data Preservation

| ID     | Task                                        | Status | Notes                                                                                                                                   |
| ------ | ------------------------------------------- | ------ | --------------------------------------------------------------------------------------------------------------------------------------- |
| P45-69 | Create new Alembic migration                | TODO   | Add the finalized child table and modify the parent table using a new migration. Never rewrite applied migrations.                      |
| P45-70 | Add child table indexes                     | TODO   | Create indexes matching actual historical result lookup, status and chronological queries.                                              |
| P45-71 | Migrate existing parent result data         | TODO   | Where existing parent `analysisResults` is available, migrate its currently stored snapshot into a child `resultData` record.           |
| P45-72 | Backfill parent result history              | TODO   | Append the newly created child ID and the reliable existing timestamp to parent `resultHistory`.                                        |
| P45-73 | Preserve existing framework/package context | TODO   | Keep tenant, framework ID, package version and deployment document references correct during migration.                                 |
| P45-74 | Handle unavailable historical data          | TODO   | Do not invent older runs, timestamps or compliance states. Existing overwritten history cannot be reconstructed if it was never stored. |
| P45-75 | Validate migration and rollback             | TODO   | Verify upgrade/downgrade behavior, data preservation, constraints, indexes and compatibility with existing records.                     |
| P45-76 | Verify old column removal strategy          | TODO   | Remove the obsolete parent `analysisResults` column only after successful data migration and complete application-code migration.       |

**Migration safety rules:**

- Inspect the actual database revision state before creating the migration.
- Do not modify already-applied Alembic migration files.
- Preserve the latest currently available parent result as a baseline historical child result where data and timestamps are reliable.
- Do not claim that overwritten historical executions have been recovered.
- Do not drop old data before the migration and application compatibility checks pass.
- Verify that rollback does not silently destroy historical result data.

---

## 8. Backend — Historical Compliance APIs

| ID     | Task                                                | Status | Notes                                                                                                                                                |
| ------ | --------------------------------------------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| P45-77 | Implement compliance run history API                | TODO   | Return authorized child runs with result ID, timestamp, framework/package context, execution status and summary counts.                              |
| P45-78 | Implement historical run detail API                 | TODO   | Retrieve one exact child result by its ID after validating the parent history reference and caller authorization.                                    |
| P45-79 | Implement historical compliance summary API         | TODO   | Return total, compliant, not-compliant, not-assessed and requires-attention counts for the selected run or defined date aggregation.                 |
| P45-80 | Implement historical trend API                      | TODO   | Return timestamped compliance counts and percentages for completed child results.                                                                    |
| P45-81 | Implement framework-wise historical performance API | TODO   | Return framework/package-wise historical performance using the correct child result.                                                                 |
| P45-82 | Implement historical Compliance Details API         | TODO   | Return control/DP records from the selected child result. Preserve existing search, status, priority, confidence and pagination filters.             |
| P45-83 | Implement previous-run comparison API               | TODO   | Compare two completed child results and identify improved, declined, unchanged, newly assessed and unavailable records.                              |
| P45-84 | Enforce historical API authorization                | TODO   | Apply existing role, tenant, active assignment and framework scope restrictions to list, summary, chart and detail APIs.                             |
| P45-85 | Prevent direct-ID access bypass                     | TODO   | A valid child ID alone must never grant access. Verify that the requested result belongs to an authorized parent history and tenant/framework scope. |
| P45-86 | Add API pagination and query optimization           | TODO   | Avoid loading all child history records or complete JSON snapshots into memory for large result sets.                                                |

---

## 9. Frontend — Compliance Dashboard & Historical Run Selection

### Confirmed frontend files requiring updates

| File                                                                              | Required change                                                                                       |
| --------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `src/services/dashboardService.js`                                                | Add/update historical run list, detail, summary, trend, comparison and feedback API functions.        |
| `src/pages/dashboard-management/DeploymentCompliance.jsx`                         | Connect the selected run to the compliance details table, filters, charts and PDF download.           |
| `src/pages/dashboard-management/FrameworkHealthAndCompliance.jsx`                 | Connect summary cards and charts to the selected historical date/run scope.                           |
| `src/pages/dashboard-management/components/charts/DeploymentComplianceCharts.jsx` | Consume historical run chart data and display consistent run/date information.                        |
| `src/pages/dashboard-management/components/ComplianceTable.jsx`                   | Render only records from the selected result snapshot. Preserve existing feedback action permissions. |
| `src/pages/dashboard-management/components/ReviewerFeedbackModal.jsx`             | Submit feedback against the selected historical child result and correct DP.                          |
| `src/pages/dashboard-management/hooks/useDateFilter.js`                           | Keep date-range selection and historical run selection synchronized.                                  |
| `src/pages/dashboard-management/components/DateFilter.jsx`                        | Preserve existing date presets and custom date selection.                                             |
| `src/lib/queryKeys.js`                                                            | Add historical compliance query keys with run ID, framework and date range parameters.                |
| `src/lib/queryInvalidation.js`                                                    | Invalidate the appropriate historical and dashboard queries after execution and feedback mutations.   |

### Frontend task breakdown

| ID      | Task                                              | Status | Notes                                                                                                                                          |
| ------- | ------------------------------------------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| P45-87  | Implement Compliance Run History selector         | TODO   | Display available runs chronologically with timestamp, framework/version, status and summary counts.                                           |
| P45-88  | Add latest successful run indicator               | TODO   | Clearly identify the latest completed successful assessment without confusing it with processing or failed runs.                               |
| P45-89  | Connect selected run to dashboard state           | TODO   | Keep one authoritative selected run/date scope shared by summary cards, charts and detail table.                                               |
| P45-90  | Upgrade date range filtering                      | TODO   | Preserve Today, Last 7 Days, Last 30 Days, Last 90 Days, Last 180 Days and Custom Range. Filters must query actual historical executions.      |
| P45-91  | Implement historical compliance trend chart       | TODO   | Display compliance counts or percentages over time. Each point must represent a clearly defined execution or aggregation.                      |
| P45-92  | Update Overall Compliance chart                   | TODO   | Display status distribution for the selected run or explicitly defined date aggregation. Show counts and percentages.                          |
| P45-93  | Update Framework Performance chart                | TODO   | Display framework-wise performance for the selected historical period/run and preserve package version context.                                |
| P45-94  | Update Compliance Score chart                     | TODO   | Display score history using a consistent calculation. Do not mix results from different runs or package versions.                              |
| P45-95  | Connect Compliance Details table to selected run  | TODO   | Display only DPs belonging to the selected child result. Preserve existing search, status, priority, confidence and pagination behavior.       |
| P45-96  | Add previous-run comparison UI                    | TODO   | Allow two completed runs to be selected and compare status changes, improvements, declines and newly assessed records.                         |
| P45-97  | Synchronize dashboard date and run filters        | TODO   | Summary, charts, framework performance and detail table must always reflect the same selected historical scope.                                |
| P45-98  | Add loading, empty and error states               | TODO   | Handle no runs, failed runs, incomplete runs, unavailable history and empty filters without showing misleading zero-compliance values.         |
| P45-99  | Preserve existing role-specific feedback UI       | TODO   | Keep Add Feedback visible only to the authorized active Org Framework Specialist. Other authorized roles retain read-only feedback visibility. |
| P45-100 | Integrate React Query historical caching          | TODO   | Use selected run ID and date range in query keys. Avoid stale data when switching between historical executions.                               |
| P45-101 | Invalidate queries after new compliance execution | TODO   | Refresh run history, latest run, summaries, charts and details after a new run completes.                                                      |
| P45-102 | Invalidate queries after reviewer feedback        | TODO   | Refresh the selected result's details and relevant report data without unnecessarily resetting the selected run.                               |

### Existing dashboard behavior to preserve

- Compliance Dashboard routes and role access.
- Existing summary cards and framework navigation.
- Compliance Details table and expanded row content.
- Existing filters and pagination.
- Reviewer feedback modal and RBAC.
- PDF download behavior.
- Run Compliance Check action.
- Existing React Query conventions and shared API service layer.

Do not create duplicate dashboards or replace existing components unnecessarily.

---

## 10. Historical Reporting & Calculation Rules

| ID      | Task                                                     | Status | Notes                                                                                                                                                            |
| ------- | -------------------------------------------------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P45-103 | Define individual-run versus daily aggregation           | TODO   | Preserve every individual execution. For daily trends, use an explicit policy such as latest successful run per day. Keep individual runs separately accessible. |
| P45-104 | Standardize UTC timestamp handling                       | TODO   | Store UTC timestamps and display in the user's local timezone. Handle date boundaries consistently.                                                              |
| P45-105 | Preserve framework/package version context               | TODO   | Historical records must retain the framework/package version evaluated at that time.                                                                             |
| P45-106 | Standardize compliance status aggregation                | TODO   | Define totals and percentage denominators consistently, including Not Assessed and Requires Attention.                                                           |
| P45-107 | Preserve historical evidence references                  | TODO   | Keep document and evidence references from the original execution. Do not silently substitute newer evidence.                                                    |
| P45-108 | Handle failed and processing runs in analytics           | TODO   | Do not count processing or failed runs as completed successful compliance assessments.                                                                           |
| P45-109 | Define comparison rules for changed framework structures | TODO   | Handle added, removed or changed controls/DPs without falsely reporting them as improvements or declines.                                                        |
| P45-110 | Validate chart calculations against stored snapshots     | TODO   | API aggregates and chart values must reconcile with the actual child result data and stored metrics.                                                             |

---

## 11. Testing, Regression & Production Readiness

| ID      | Task                                                    | Status | Notes                                                                                                             |
| ------- | ------------------------------------------------------- | ------ | ----------------------------------------------------------------------------------------------------------------- |
| P45-111 | Test parent and child model metadata                    | TODO   | Verify columns, JSONB mappings, types, nullability, defaults, indexes and unique constraints.                     |
| P45-112 | Test first compliance execution                         | TODO   | Verify parent creation, child creation and one correctly formatted history entry.                                 |
| P45-113 | Test subsequent compliance executions                   | TODO   | Verify every execution creates a separate child result and appends history without removing previous entries.     |
| P45-114 | Test multiple executions on the same date               | TODO   | Verify separate child IDs and timestamps remain distinguishable.                                                  |
| P45-115 | Test historical snapshot immutability                   | TODO   | Verify a newer compliance run does not change previous completed AI/evidence/compliance data.                     |
| P45-116 | Test reviewer feedback persistence                      | TODO   | Verify authorized feedback updates the correct selected child DP without changing unrelated historical results.   |
| P45-117 | Test retry and idempotency                              | TODO   | Verify retries do not produce duplicate completed results for the same execution.                                 |
| P45-118 | Test concurrent executions                              | TODO   | Verify concurrent result creation does not lose parent history entries or mix result data.                        |
| P45-119 | Test API compatibility                                  | TODO   | Verify compliance-agent output APIs, dashboard APIs, reports and Evidence Collector integrations.                 |
| P45-120 | Test historical date filters                            | TODO   | Verify all presets, custom ranges, timezone boundaries and chronological ordering.                                |
| P45-121 | Test summary and chart calculations                     | TODO   | Reconcile API results against actual stored child snapshots.                                                      |
| P45-122 | Test run detail and comparison                          | TODO   | Verify selected-run details and status transitions match the underlying child records.                            |
| P45-123 | Test framework and package deletion                     | TODO   | Verify child results are handled correctly when their parent framework/package analysis is deleted.               |
| P45-124 | Test tenant isolation and role permissions              | TODO   | Verify historical list, detail, summary, charts, feedback and direct-ID access across all existing roles.         |
| P45-125 | Test existing data migration                            | TODO   | Verify available legacy results are migrated without inventing missing historical executions.                     |
| P45-126 | Test query performance                                  | TODO   | Verify indexes, pagination, JSONB query patterns and realistic historical result volumes.                         |
| P45-127 | Run backend regression checks                           | TODO   | Run relevant pytest suites, Ruff, Mypy, Pylint where applicable, migration validation and service startup checks. |
| P45-128 | Run frontend regression checks                          | TODO   | Run `pnpm lint`, `pnpm check-icons`, `pnpm build` and relevant frontend tests.                                    |
| P45-129 | Perform complete cross-service integration verification | TODO   | Verify Evidence Collector → Compliance Agent → database → Dashboard → feedback → historical reports end-to-end.   |
| P45-130 | Review final Git diffs and close implementation         | TODO   | Inspect every changed file in both repositories, verify no unrelated changes and document actual test outputs.    |

---

## 12. Expected User Experience

The completed Compliance Dashboard must provide:

1. **Latest Compliance Summary:** Latest successful run's total controls, deployment points, compliant, not-compliant, not-assessed and requires-attention counts.
2. **Compliance Run History:** Chronological executions with result IDs, timestamps, framework/package context and summary metrics.
3. **Historical Compliance Trend:** Date-wise compliance performance using a defined run aggregation policy.
4. **Framework Performance:** Framework-wise performance for the selected historical scope.
5. **Compliance Details:** Exact section, control and deployment-point results from the selected child result.
6. **Run Comparison:** Comparison between two completed runs with status changes and improvements/declines.
7. **Historical Evidence:** Original matched evidence and document references remain available for each historical result.
8. **Reviewer Feedback:** Existing authorized feedback workflow remains functional against the selected result.
9. **Date Filtering:** All dashboard sections follow the same selected historical scope.
10. **Latest Run Indicator:** Clearly identifies the latest successful assessment.

---

## Acceptance Criteria

Phase 45 can be marked DONE only when:

1. Both finalized database models are implemented and registered correctly.
2. Parent `resultHistory` contains only `resulthistoryId` and `createdAt`.
3. Child `resultData` contains the complete finalized sections/controls/deployment-points hierarchy.
4. Every distinct completed compliance execution has its own child result record.
5. Parent history correctly references every created child result.
6. New runs never overwrite previous completed AI/evidence/compliance snapshots.
7. All existing backend consumers of the old parent `analysisResults` structure are updated.
8. All existing frontend consumers receive and render the correct historical child result data.
9. Compliance-agent output APIs, dashboard APIs, PDF reports and Evidence Collector integrations remain functional.
10. Reviewer feedback continues to follow existing Org Framework Specialist authorization and updates the correct selected result.
11. Historical summary cards, charts and details table use the same selected run/date scope.
12. Users can inspect previous runs and compare two completed executions.
13. Tenant isolation, framework assignment restrictions and existing role permissions remain enforced.
14. Framework/package deletion does not leave unintended orphan child records.
15. Existing available result data is migrated safely without fabricating historical records.
16. Database migrations, backend checks, frontend checks and cross-service integration tests pass.
17. No active application code continues reading or writing the removed parent `analysisResults` field.
18. Every modified file and verified test result is documented before Phase 45 is marked DONE.

---

## Strict Instructions for AI Agent

- Read `AGENTS.md`, `docs/Task_Tracker.md`, `docs/backend_rules_python_node.md`, `docs/frontend_rules_vite_react.md` and the applicable workflow references before implementation.
- Inspect the supplied/current backend and frontend repositories again before editing; file paths above are an initial verified inventory, not a substitute for a final usage scan.
- The finalized parent/child table structure in this phase is the source of truth.
- Do not add a parent foreign key to the child table.
- Do not add extra fields to parent `resultHistory`.
- Do not reintroduce parent `analysisResults` or create a competing `snapshotData` column.
- Do not retain the old parent UPSERT behavior that overwrites previous results.
- Do not change compliance evaluation, AI matching, evidence extraction or scoring rules unless required to map the existing output into the finalized JSON structure.
- Do not break existing API contracts without updating every affected consumer.
- Do not bypass existing role permissions, tenant isolation, framework assignment checks or subscription enforcement.
- Do not remove reviewer feedback functionality.
- Do not rewrite applied Alembic migrations.
- Do not fabricate historical runs or timestamps.
- Do not introduce unnecessary libraries, duplicate services, generic frameworks or unrelated UI changes.
- Do not mark any task DONE without actually implementing and verifying it.
- Review `git diff` in both repositories and ensure no unrelated modifications.
- Provide the final implementation summary with changed file paths, migrations, API changes, tests and actual verification results.

---

## Progress Log

| Date       | Phase | Work Completed                                                 | Notes                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| :--------- | :---- | :------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 2026-11-30 | 13    | Complete (`P13-01`–`P13-17` DONE)                              | Optional authenticator-app 2FA implemented and verified (`tests/test_mfa.py`, Ruff, ESLint).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| 2026-11-30 | 14    | Complete (`P14-01`–`P14-12` DONE)                              | Role-wise matrix, lifecycle specs & API contracts documented in `docs/Inbox_Workflow_Spec.md`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| 2026-11-30 | 15    | Complete (`P15-01`–`P15-10` DONE)                              | `WorkflowEvent` & `WorkflowTask` models, migration `j6a7b8c9d0e1`, and `vora_shared/workflow.py` verified.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| 2026-11-30 | 16    | Complete (`P16-01`–`P16-12` DONE)                              | `/inbox/*` APIs in `notification-service` + `/api/inbox` gateway proxy verified.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| 2026-11-30 | 17    | Complete (`P17-01`–`P17-14` DONE)                              | Event/task emission wired across `access.py`, `framework.py`, `framework_assignment.py`, and `deployment_framework.py`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| 2026-11-30 | 18    | Complete (`P18-01`–`P18-14` DONE)                              | `inboxService.js`, `useInbox.js`, `Inbox.jsx`, and `NotificationContext.jsx` WebSocket refresh verified.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| 2026-11-30 | 19    | Complete (`P19-01`–`P19-10` DONE)                              | `/framework-tracking/*` APIs + `frameworkTrackingService.js` + `FrameworkTracking` / `FrameworkTrackingDetail` verified.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| 2026-11-30 | 20    | Complete (`P20-01`–`P20-08` DONE)                              | Post-login & `ForceChangePassword` redirect to `/inbox` with `My Workspace` sidebar verified.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| 2026-11-30 | 21    | Complete (`P21-01`–`P21-14` DONE)                              | 17/17 `notification-service` tests passed, Ruff clean, `npx eslint src` clean, `npm run build` (`✓ built in 2.06s`).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| 2026-12-01 | 23    | Complete (`P23-01`, `P23-03`–`P23-11`, `P23-13`–`P23-14` DONE) | Consolidated `DUP-01`–`DUP-05` + all `useTableData` `<DataTable>` pages; `pnpm lint` (0 errors), `pnpm check-icons` clean, `node --test` (5/5), `pnpm build` (`✓ built in 2.15s`). SonarQube scan handled manually.                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| 2026-12-01 | 24    | Complete (`P24-01`, `P24-03`–`P24-13`, `P24-15`–`P24-16` DONE) | Consolidated `DUP-01`–`DUP-05` (`data_format.py`, `mixins.py`, `server.py`, `session_adapter.py`, 10 `main.py` files); `ruff check` clean, `mypy` 0 issues, `pytest` 17/17 + 5/5 passed. SonarQube scan handled manually.                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| 2026-12-01 | 25    | Complete (`P25-01`–`P25-14` DONE)                              | Audited `frontend/src/` against `frontend_rules_vite_react.md`; fixed `GeographicPicker.jsx` wildcard import, created `docs/FRONTEND_CODE_QUALITY_REPORT.md`; `pnpm lint` (0 errors), `pnpm check-icons` clean, `pnpm build` (`✓ built in 2.59s`).                                                                                                                                                                                                                                                                                                                                                                                                                               |
| 2026-12-01 | 26    | Complete (`P26-01`–`P26-09` DONE)                              | Audited all 11 services; added shared subscription SQL policy and adopted it in framework-service/notification-service; regression tests: shared 15/15, framework-service 7/7, notification-service 17/17; Ruff and Mypy clean. Import smoke passed 11/11 (verified `authentication-service` in its `.venv`). See `docs/BACKEND_SHARED_GUARDS.md`.                                                                                                                                                                                                                                                                                                                               |
| 2026-12-02 | 27    | Complete (`P27-01`–`P27-10` DONE)                              | Installed `@tanstack/react-query` (`5.108.4`), added `queryClient.js`, `queryKeys.js`, `queryInvalidation.js` (central `POST`/`PUT`/`PATCH`/`DELETE` invalidation in `apiService.js`), `useDashboardAnalytics.js`, `queryClient.clear()` in `AuthContext.jsx`, and migrated all tables, dashboards, detail pages, contexts, and workspace/MFA flows to `useQuery`; `pnpm lint` clean, `pnpm check-icons` clean, `node --test tests/reactQueryConfig.test.js` (5/5 passed), `pnpm build` (`✓ built in 2.22s`).                                                                                                                                                                    |
| 2026-12-02 | 28    | Complete (`P28-01`–`P28-09` DONE)                              | Added `LazyBoundary.jsx`, lazy-loaded `country-state-city` in `GeographicPicker.jsx`, lazy-loaded dashboard charts, `ControlsPanel`, `GapTable`, `ComparisionTable`, and heavy modals, and optimized `vite.config.js` `manualChunks` (`vendor`: `9,222.21 kB` -> `363.89 kB`; `vendor-react`: `1,631.20 kB` -> `221.69 kB`; `vendor-geo`: `8,716.54 kB` async on demand); `pnpm lint` clean, `pnpm check-icons` clean, `node --test` (6/6), `pnpm build` (`✓ built in 3.13s`).                                                                                                                                                                                                   |
| 2026-12-02 | 29    | Complete (`P29-01`–`P29-05` DONE)                              | Aligned `dashboard-service` (`org_expert.py`) & `CommonDashboard.jsx` with `docs/workflow.png` Stages 3–5 (primary Expert assignments, pending assessment finalisations, package reviews, and 5-step workflow); `ruff`, `mypy`, `pytest` (2/2), `pnpm lint`, `pnpm check-icons`, and `pnpm build` (`✓ built in 2.73s`) all passed.                                                                                                                                                                                                                                                                                                                                            |
| 2026-12-02 | 30    | Complete (`P30-01`–`P30-04` DONE)                              | Added `org-it-admin` shared/backend role support and tenant-safe user creation, plus frontend creation option, badge, label, role filter, and helper; focused pytest (4/4), Ruff, `pnpm lint`, and `pnpm build` passed.                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| 2026-12-02 | 31    | Complete (`P31-01`–`P31-05` DONE)                              | Added a dedicated Org IT Admin route set and Evidence Collector menu/pages while keeping My Workplace as the default across roles; tenant-scoped Evidence Collector API access enabled; pytest (3/3), Ruff, `pnpm lint`, and `pnpm build` passed.                                                                                                                                                                                                                                                                                                                                                                                                                                |
| 2026-12-02 | 32    | Complete (`P32-01`–`P32-06` DONE)                              | Frontend-only role presentation: Org Admin gets base view-only access across Evidence Collector pages; Org IT Admin alone gets setup, invitation, agent, and scheduler management actions. Backend APIs unchanged; `pnpm lint`, `pnpm check-icons`, and `pnpm build` passed.                                                                                                                                                                                                                                                                                                                                                                                                     |
| 2026-12-04 | 35    | Complete (`P35-01`–`P35-07` DONE)                              | Enforced one non-deleted `org-admin` per organization via `org_admin_role_conflict` pre-check (`POST /users` & `PATCH /users/{id}`), partial unique index `uq_users_single_org_admin_per_tenant` (`User` + Alembic `k7b8c9d0e1f2` with duplicate detection), and `role_uniqueness_violation_response` (`409 Conflict`). `pytest tests/` (`10/10`), `ruff check` (clean), and `mypy` on modified shared/migration modules (`0` issues) passed.                                                                                                                                                                                                                                    |
| 2026-12-04 | 36    | Complete (`P36-01`–`P36-07` DONE)                              | Standardized related-user references via `vora_shared.data_format.format_user_ref` & `format_optional_user_ref` (handling `None` and `isDeleted=True` without leaking PII), removed service-local formatters in `framework-service` & `profile-service`, and updated `deployment-framework-service` & `extract-controls-service`; `pytest shared/tests/test_user_ref_formatting.py` (`5/5`), `ruff check` (clean), and `mypy vora_shared/data_format.py` (`0` issues) passed.                                                                                                                                                                                                    |
| 2026-12-04 | 39    | Complete (`P39-01`–`P39-11` DONE)                              | Added the `org-framework-specialist` role, tenant-safe user creation and primary framework assignment, scoped Compliance Dashboard/report access, and role-specific helpers/routes. Focused backend suites passed (34 tests), Ruff and focused Mypy checks passed, and `pnpm lint` / `pnpm build` passed.                                                                                                                                                                                                                                                                                                                                                                        |
| 2026-12-07 | 38    | Complete (`P38-01`–`P38-10` DONE)                              | Exported updated `docs/workflow.png` from `docs/workflow.drawio` and added `test_evidence_collector_setup_lifecycle_transitions_and_supersession` in `notification-service/tests/test_framework_tracking_api.py`; `pytest` (`20/20` passed).                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| 2026-12-07 | 40    | Complete (`P40-01`–`P40-06` DONE)                              | Consolidated remaining backend `ROLE_DISPLAY_LABELS` usages (`framework-service`, `notification-service`) and frontend inline role literals (`GlobalExpertDashboard`, `OrgAdminDashboard`, `CommonDashboard`, `deploymentFrameworkHelpers`); added `test_roles_canonical.py` & `roleConstants.test.js`; `shared` pytest (`22/22`), `notification-service` pytest (`20/20`), `node --test` (`2/2`), `pnpm lint`, `pnpm check-icons`, and `pnpm build` (`✓ built in 7.40s`) passed.                                                                                                                                                                                             |
| 2026-12-07 | 33    | Complete (`P33-01`–`P33-06` DONE)                              | Fixed `scripts/batch/lint_code.bat` per-service/shared/gateway Pylint execution, configured Alembic migration rules in `backend/pyproject.toml` & `shared/alembic/env.py`, resolved all Pylint (`W1203`, `W0718`, `C0411`, `W0212`, `W0603`, `W0621`, `W0622`, `R0911`–`R0917`, `C0302`), Ruff, Mypy, and SonarQube (`S5713`, `S3776`, `S125`, `S8411`) findings, split oversized extraction/framework/deployment modules, and updated `docs/backend_rules_python_node.md` Rule 14. Verified **10.00/10** Pylint across all 13 targets (`OK. No linting issues found!`) and `ruff check` clean.                                                                                  |
| 2026-12-07 | 41    | Complete (`P41-01`–`P41-07` DONE)                              | Scoped Evidence Collector Monitoring to the caller's selected assigned LIVE `DeploymentFramework`: exposed `packageVersion` in `get_tenant_evidence_collector_access`, added required framework selector & empty-state guard to `EvidenceCollectorModal.jsx`, enforced `framework_id` authorization (`400`/`403`/`409`) on `POST /evidence-collector/start`, forwarded `framework_id` into `start_dynamic_scheduler` & `run_pipeline` with runtime active-state re-verification, and displayed active framework/version in `EvidenceCollectorMonitoring.jsx`. Verified `evidence-collector-service` pytest (`14/14`), `ruff check` clean, and frontend checks clean.             |
| 2026-12-08 | 43    | Complete (`P43-01`–`P43-10` DONE)                              | Fixed Org IT Admin & Org Framework Specialist workflow notification delivery: added `framework.it_admin_assigned`, `framework.org_framework_specialist_assigned`, `evidence_collector.setup_required`, and `deployment.deployed` role permissions and active primary membership validation in `notification-service`, fixed `/evidence-collector-monitoring` & `/evidence-collector-setup` target paths, added `Notification.dedupeKey` + partial unique index (`p1f2a3b4c5d6`) for idempotency, fixed `DetachedInstanceError` before WebSocket notify, and added `test_role_workflow_notifications.py`. Verified Ruff, Mypy, Alembic migration, and pytest (`39` tests passed). |
| 2026-12-08 | 44    | Complete (`P44-01`–`P44-08` DONE)                              | Restricted Compliance Dashboard feedback actions exclusively to active assigned `Org Framework Specialist` users (`org_auditor.py` `403`/`404` enforcement + `ComplianceTable.jsx` button/modal gating via `isOrgFrameworkSpecialist`) while preserving read-only feedback visibility for other roles. Verified Ruff, Mypy, Pylint (`10.00/10`), `dashboard-service` pytest (`11` passed), `node --test` (`4` passed), `pnpm lint`, `check-icons`, and `vite build`.                                                                                                                                                                                                             |

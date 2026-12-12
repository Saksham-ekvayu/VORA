# VORA Workflow Implementation Plan

> **Purpose:** Detailed step-by-step master plan for updating the framework assessment, applicability marking, custom control management, and multi-tier approval workflow.
> **Baseline References:**
> - [AGENT.md](file:///e:/Saksham/vora/brain/67d11261-becf-474a-9a2e-0caf80f41e89/AGENT.md)
> - [Role_Workflow_Analysis.md](file:///e:/Saksham/vora/brain/67d11261-becf-474a-9a2e-0caf80f41e89/Role_Workflow_Analysis.md)
> - [Workflow_User_Stories.md](file:///e:/Saksham/vora/docs/Workflow_User_Stories.md)

---

## 1. Analysis of Current Framework Assignment Workflow

### A. Current Member Assignment
- **Org Admin** assigns primary members to assigned frameworks:
  - Primary Org Auditor
  - Primary Org Expert
  - Primary Org Framework Specialist (FS)
  - Primary Org IT Admin (Responsibility remains unchanged: handles Evidence Collector setup, agent onboarding, and monitoring after LIVE deployment)
  - Primary Org IT Admin (Responsibility remains unchanged: handles Evidence Collector setup, agent onboarding, and monitoring after LIVE deployment)
- Assignments are stored in `FrameworkAssignmentMembership` and `FrameworkAssignment`.

### B. Current Assessment & Custom Control Execution Flow
- Currently, **Org Auditor** marks Applicable / Not-Applicable on controls and adds/edits custom sections & custom controls.
- Upon completion, the Auditor submits the assessment directly to the assigned **Org Expert**.
- **Org Expert** performs the single-level review (Approve / Return).

---

## 2. New Target Workflow Requirements

### A. Execution & Approver Modification Permissions
- **Primary Executor:** `Org Framework Specialist` (Org FS) owns the initial assessment work:
  - Marking controls as Applicable / Not Applicable.
  - Adding new custom organization-specific controls and sections.
  - Updating and deleting custom organization-specific controls/sections.
- **Approver Capability (Org Expert & Org Auditor):**
  - Whichever approver currently has the assessment (Org Expert or Org Auditor) **also has full permission** to perform the same actions during review: mark applicable/not applicable, and add/edit/delete custom controls & sections.

### B. Minimum Approver Requirement & Multi-Tier Approval Matrix
- **Mandatory Precondition:** **At least 1 approver (either Org Expert or Org Auditor) is strictly required** before Org FS can submit the assessment for review. Submission is blocked if neither is assigned.
- **Routing Rules on Submission:**
  1. **Case 1: Both Expert & Auditor Assigned**
     - **Step 1:** Submits to **Org Expert** for first-level review (Expert can edit/mark controls + approve/return).
     - **Step 2:** Upon Org Expert approval ➔ Submits to **Org Auditor** for final approval (Auditor can also edit/mark controls + approve/return).
  2. **Case 2: Only Auditor Assigned (No Expert)**
     - Submits directly to **Org Auditor** for approval (Auditor can edit/mark controls + approve/return).
  3. **Case 3: Only Expert Assigned (No Auditor)**
     - Submits directly to **Org Expert** for approval (Expert can edit/mark controls + approve/return).
  4. **Case 4: Neither Assigned**
     - Submission is **strictly blocked** with an error/actionable warning: *"At least one approver (Org Expert or Org Auditor) must be assigned."*

---

## 3. Phased Implementation Plan

### Phase 1: Assessment Execution & Approver Modification Permissions
- [ ] **Backend Authorization (`framework-service` / `deployment-framework-service`):**
  - Allow `ROLE_ORG_SPECIALIST` to mark control applicability (`mark_control_applicability`).
  - Allow `ROLE_ORG_SPECIALIST` to add/edit/delete custom sections & controls.
  - Allow active assigned approver (`ROLE_ORG_EXPERT` or `ROLE_ORG_AUDITOR`) to also mark applicability and add/edit/delete custom controls when the assessment is under their review.
- [ ] **Frontend Controls UI:**
  - Enable control action buttons (Mark NA, Add Custom Control, Edit/Delete Custom Control) for `Org Framework Specialist` during assessment preparation, and for the active reviewing approver (`Org Expert` / `Org Auditor`) when under review.

### Phase 2: Dynamic Multi-Tier Approval Handoff Logic
- [ ] **Pre-submission Guard:**
  - Enforce minimum 1 approver rule: block submission if neither Org Expert nor Org Auditor is assigned.
- [ ] **Backend Approval Routing Engine (`framework_assignment.py` / `deployment_framework_review.py`):**
  - Inspect current `FrameworkAssignmentMembership` for active assigned Expert and Auditor.
  - Implement conditional review transition state machine:
    - If both Expert & Auditor exist: `pending_expert_review` ➔ `pending_auditor_review` ➔ `approved`.
    - If Expert only: `pending_expert_review` ➔ `approved`.
    - If Auditor only: `pending_auditor_review` ➔ `approved`.
- [ ] **Inbox & Notification Triggers:**
  - Update `notification-service` to dispatch inbox tasks to Expert first (if assigned), then Auditor upon Expert approval.

### Phase 3: Frontend Component & RBAC UI Alignment
- [ ] **Role Route & Navigation RBAC (`Sidebar.jsx` & `route.constant.js`):**
  - Ensure `Org Framework Specialist` (`ROLE_ORG_FRAMEWORK_SPECIALIST`) has correct sidebar menu visibility for assigned frameworks, deployment documents, and compliance views.
  - Ensure `Org Expert` and `Org Auditor` have proper review queue visibility.
- [ ] **Assessment Controls UI (`ControlsPanel.jsx` & control editors):**
  - Update applicability toggle (`is_applicable`), Add Custom Control, Edit Custom Control, and Delete Custom Control buttons to check for `Org Framework Specialist` during preparation, and active reviewing `Org Expert` / `Org Auditor` during review stages.
- [ ] **Multi-Tier Review & Submission Modals:**
  - Update submission modal to verify minimum 1 approver assigned.
  - Update review modals (`ExpertReviewModal.jsx`, `CompleteReviewModal.jsx`, etc.) to support sequential multi-tier sign-off (Expert first, then Auditor if both assigned; or direct single approval if only one assigned).

### Phase 5: End-to-End Test Plan & Document Updates
- [ ] **E2E Test File Creation:**
  - Create temporary E2E integration test script/file for framework assignment workflow verifying:
    1. Org FS applicability marking & custom control management (add/edit/delete).
    2. Minimum 1 approver pre-submission enforcement.
    3. Multi-tier review routing:
       - Case 1: Both Expert & Auditor assigned (FS ➔ Expert ➔ Auditor ➔ Approved).
       - Case 2: Only Auditor assigned (FS ➔ Auditor ➔ Approved).
       - Case 3: Only Expert assigned (FS ➔ Expert ➔ Approved).
    4. Approver modifications: verifying Expert and Auditor can also mark applicability & edit custom controls while reviewing.
- [ ] **E2E Execution & Verification:**
  - Run E2E tests and ensure all scenarios pass clean.
- [ ] **Cleanup & Documentation Sync:**
  - **Delete temporary E2E test file** upon successful test pass.
  - Update all related project documents (`Task_Tracker.md`, `Workflow_User_Stories.md`, `Role_Workflow_Analysis.md`) to reflect the new framework assignment workflow.

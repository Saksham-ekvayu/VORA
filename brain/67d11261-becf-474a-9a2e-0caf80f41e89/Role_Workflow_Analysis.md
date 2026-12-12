# VORA Role-Based Workflow Analysis

> **Ordered Hierarchy:**
> `1. Super Admin` ➔ `2. Global Expert` ➔ `3. Org Admin` ➔ `4. Org IT Admin` ➔ `5. Org Framework Specialist` ➔ `6. Org Expert` ➔ `7. Org Auditor`

---

## 1. Super Admin (`ROLE_SUPER_ADMIN`)

- **Primary Scope:** Platform Owner & Global Administration
- **Capabilities & Responsibilities in Code:**
  - Registers, verifies, and secures platform bootstrap account.
  - Manages platform-level users, organizations, framework categories, and category access grants.
  - Allocates Official Frameworks to organizations with start/end subscription dates (UTC bounds).
  - Renews framework subscriptions and manages subscription history logs.
  - Controls platform system settings and user role permissions.
- **Service Endpoints / Code Scope:** `authentication-service`, `profile-service`, `framework-category-service`, `framework-service` (assignment router).

---

## 2. Global Expert (`ROLE_GLOBAL_EXPERT`)

- **Primary Scope:** Official Framework Governance & Platform Templates
- **Capabilities & Responsibilities in Code:**
  - Creates, edits, and manages platform-wide Official Frameworks (e.g., ISO 27001, SOC 2 standard baseline templates).
  - Reviews draft Official Frameworks created by Super Admin and approves them to make them eligible for organization assignment.
  - Adds, updates, or deletes standard framework sections, controls, deployment points, and numeric weightages (1–10).
- **Service Endpoints / Code Scope:** `framework-service`, `framework-category-service`.

---

## 3. Org Admin (`ROLE_ORG_ADMIN`)

- **Primary Scope:** Tenant Management & Deployment Go-Live Authority
- **Capabilities & Responsibilities in Code:**
  - Manages users within their own organization (`X-TENANT-ID`).
  - Assigns Primary Org Auditor, Primary Org Expert, Primary Org IT Admin, and Primary Org Framework Specialist per assigned framework.
  - **Exclusive Deployment Authority:** Only role permitted to deploy an approved deployment package to **LIVE** status.
  - Manages subscription status visibility, evidence monitoring overview, and organization profiles.
- **Service Endpoints / Code Scope:** `profile-service`, `deployment-framework-service` (`deployment_framework.py`), `framework-service`.

---

## 4. Org IT Admin (`ROLE_ORG_IT_ADMIN`)

- **Primary Scope:** Technical Infrastructure & Evidence Collector Setup
- **Capabilities & Responsibilities in Code:**
  - Receives Evidence Collector setup tasks upon framework LIVE activation.
  - Configures automated evidence collector schedules (start/end date-times, interval minutes, daily hours).
  - Registers, authorizes, and monitors collector devices and agent connectivity.
  - Invites agents or uploads agent email sheets for automated evidence gathering.
- **Service Endpoints / Code Scope:** `evidence-collector-service`.

---

## 5. Org Framework Specialist (`ROLE_ORG_SPECIALIST`)

- **Primary Scope:** Framework Compliance Execution & Bulk Agent Onboarding
- **Capabilities & Responsibilities in Code:**
  - Sends bulk agent email invitation sheets (`.csv`, `.xlsx`) for assigned LIVE frameworks.
  - Inspects framework compliance metrics, critical gaps, and deployment documents (`DeploymentDocument`).
  - Receives compliance workflow tasks and notifications when evidence collector data becomes available.
  - Evaluates control-level evidence compliance and fills assessment details.
- **Service Endpoints / Code Scope:** `evidence-collector-service`, `deployment-framework-service`, `compliance-agent-service`.

---

## 6. Org Expert (`ROLE_ORG_EXPERT`)

- **Primary Scope:** Tenant Package Review & Verification
- **Capabilities & Responsibilities in Code:**
  - Acts as the designated reviewer for submitted deployment packages.
  - Accesses review queue containing packages explicitly submitted by the assigned Org Auditor.
  - Reviews package documents, merged controls, gap analysis, and weightages.
  - **Review Decisions:**
    - **Approve:** Advances package status to `approved` (enabling Org Admin to deploy live).
    - **Return / Reject:** Returns package to Org Auditor with mandatory written comments (<500 chars), triggering a new version patch lineage.
- **Service Endpoints / Code Scope:** `deployment-framework-service` (`deployment_framework_review.py`).

---

## 7. Org Auditor (`ROLE_ORG_AUDITOR`)

- **Primary Scope:** Framework Assessment & Package Preparation
- **Capabilities & Responsibilities in Code:**
  - Manages organization deployment packages for assigned frameworks.
  - Uploads evidence/framework files (`.pdf`, `.docx`, `.xlsx`, `.csv`), triggers AI extraction, and verifies control parsing.
  - Merges extracted controls, edits custom controls, and sets control weightages (1–10).
  - Executes gap analysis (`implemented`, `partially-implemented`, `not-implemented`, `not-assessed`).
  - Creates Minor Patches and Major Version Patches.
  - **Explicit Submission:** Explicitly submits completed deployment packages to the assigned Org Expert for review.
- **Service Endpoints / Code Scope:** `deployment-framework-service` (`deployment_framework.py`), `extract-controls-service`, `ai-analysis-service`.

---

## 8. Role Interaction & Workflow Handoff Diagram

```mermaid
flowchart TD
    SA["1. Super Admin\n(Creates Org, Allocates Framework)"] --> GE["2. Global Expert\n(Approves Official Framework Baseline)"]
    GE --> OA["3. Org Admin\n(Assigns Roles: Auditor, Expert, IT Admin, Specialist)"]
    
    subgraph Tenant Workflow Lifecycle
        AUD["7. Org Auditor\n(Uploads Docs, Runs AI, Prepares Package)"] -->|Explicit Submit| EXP["6. Org Expert\n(Reviews & Approves/Returns Package)"]
        EXP -->|Returned| AUD
        EXP -->|Approved| OA_LIVE["3. Org Admin\n(Deploys Package to LIVE)"]
        OA_LIVE --> IT["4. Org IT Admin\n(Sets Up Evidence Collectors & Agents)"]
        IT --> FS["5. Org Framework Specialist\n(Executes Compliance & Sends Bulk Invites)"]
    end
```

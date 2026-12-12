# AGENT Guidelines & Execution Rules

> **File Purpose:** This document serves as the mandatory rulebook and execution guidelines for any AI assistant or developer modifying code in the VORA repository.

---

## 1. Rule References & Compliance Guidelines

Every code modification, fix, or new feature in the VORA project **must strictly adhere** to the guidelines specified in the following documentation:

- **Frontend Rules (Vite + React):** [frontend_rules_vite_react.md](file:///e:/Saksham/vora/docs/frontend_rules_vite_react.md)
- **Backend Rules (Python FastAPI):** [backend_rules_python_node.md](file:///e:/Saksham/vora/docs/backend_rules_python_node.md)
- **Workflow Diagram References:**
  - Standard Workflow Diagram (PNG): [workflow.png](file:///e:/Saksham/vora/docs/workflow.png)
  - Editable Diagram (Draw.io): [workflow.drawio](file:///e:/Saksham/vora/docs/workflow.drawio)
- **Role Breakdown & Hierarchy Analysis:** [Role_Workflow_Analysis.md](file:///e:/Saksham/vora/brain/67d11261-becf-474a-9a2e-0caf80f41e89/Role_Workflow_Analysis.md)
- **Workflow User Stories:** [Workflow_User_Stories.md](file:///e:/Saksham/vora/docs/Workflow_User_Stories.md)

---

## 2. Mandatory Workflow Checklist (Think ➔ Analyze ➔ Reuse ➔ Implement)

Before writing or editing any code, always follow this workflow:

1. **Understand Current Workflow & Inspect First:**
   - Always understand the existing workflow thoroughly before making any changes.
   - Inspect existing codebase documents, user stories, task trackers, and architecture notes.
   - **No Extra Documents:** Update or modify existing project documentation when needed; never generate unnecessary or redundant extra markdown files/documents.
   - Search existing components, hooks, services, models, routers, utilities, and constants.
   - Never assume something does not exist—verify before writing new code.
2. **Reuse Existing Code:**
   - **Frontend:** Reuse hooks (`src/hooks`), shared components (`src/components`), route constants (`src/routes/route.constant.js`), and centralized API services (`src/services`).
   - **Backend:** Reuse `vora_shared` models, database utilities, query paginators, validation helpers, and existing service routers/helpers.
3. **No Hardcoded Strings / Messages:**
   - All user-facing messages must come from centralized constants (`vora_shared.messages` for backend; `constants/messages.js` for frontend).
   - All API routes and navigation paths must use centralized route constants.
4. **Function Complexity Bounds:**
   - Functions must stay under **30–40 lines** with Cognitive Complexity **≤ 15**.
   - Use early returns over nested conditionals.
5. **Linting & Verification Restriction:**
   - **Important:** The AI assistant must **NEVER** automatically run linting, formatting, or code verification commands (`ruff`, `eslint`, `black`, `mypy`, etc.). 
   - All code quality checks and formatting are managed and run exclusively by the user.

---

## 3. Core Architecture Rules Summary

### Backend Standards (FastAPI Microservices)
- **Response Format:** Standard envelope `{success: bool, status: int, message: str, data: dict|list, pagination?: dict}` using `vora_shared.responses`.
- **Tenant Scope:** Authoritative `X-TENANT-ID` header validation via `vora_shared.security`.
- **Logging:** Lazy formatting `%s` in logger calls (`logger.info("Msg %s", val)`), never f-strings.
- **Exceptions:** Catch specific exception types, chain exceptions (`raise ... from exc`), and never silently swallow errors.

### Frontend Standards (Vite + React)
- **Structure:** `src/{components, pages, routes, services, hooks, context, layout}`.
- **State & Logic:** Page components render UI only; move stateful logic to hooks and API logic to services.
- **Imports:** Group imports logically (`React` → `Third-party` → `Project imports`). No wildcard imports (`*`).

---

## 4. Operational Role Hierarchy Reference

When implementing workflow logic, respect the established hierarchy and refer to [Role_Workflow_Analysis.md](file:///e:/Saksham/vora/brain/67d11261-becf-474a-9a2e-0caf80f41e89/Role_Workflow_Analysis.md) as the baseline reference so that role scopes and responsibilities are clear without needing redundant flow checks:

```
1. Super Admin (ROLE_SUPER_ADMIN)
   └── 2. Global Expert (ROLE_GLOBAL_EXPERT)
       └── 3. Org Admin (ROLE_ORG_ADMIN)
           └── 4. Org IT Admin (ROLE_ORG_IT_ADMIN)
               └── 5. Org Framework Specialist (ROLE_ORG_SPECIALIST)
                   └── 6. Org Expert (ROLE_ORG_EXPERT)
                       └── 7. Org Auditor (ROLE_ORG_AUDITOR)
```

Refer to [Role_Workflow_Analysis.md](file:///e:/Saksham/vora/brain/67d11261-becf-474a-9a2e-0caf80f41e89/Role_Workflow_Analysis.md) for role-specific capability matrices.

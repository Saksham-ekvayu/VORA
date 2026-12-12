# AI Development Rules — Frontend (Vite + React)

These rules are instructions for the AI assistant. They apply to **every Vite + React project** (JavaScript or TypeScript). Whenever the AI receives a command to implement, fix or modify anything, it must follow these rules first, before writing any code.

---

# How the AI Must Apply These Rules

- **Project-independent:** these rules do not depend on any single project. Detect the project's setup (JS or TS, router, state management, styling approach, API client, folder structure) before writing code.
- **Project conventions win:** if the project already has an established convention (folder structure, naming, API client, constants location, error handling), follow it. The defaults here apply only when the project has none.
- **Discover, then build:** never assume which libraries or helper names exist. Inspect the project first.
- **No unnecessary additions:** do not introduce a new library, pattern or folder when the project already solves the problem.

---

# Section 1: Workflow

## 1. Analyze and Verify Before Implementing

Before writing any code, always follow this checklist:

- Understand the existing project structure.
- Search the project for similar/existing components, hooks, services, utilities, types and constants.
- Follow the existing architecture and coding style.
- Reuse existing components, hooks, services, and utilities whenever possible.
- Follow naming conventions.
- Keep implementation modular.
- Do not introduce a new pattern if an existing one already solves the problem.
- Never assume something doesn't already exist — only after verifying, write new code.

## 2. Follow Existing Style and Do Not Break Existing Functionality

When modifying existing code:

- Understand the current implementation first.
- Follow existing formatting, naming and architecture.
- Preserve backward compatibility (do not change the props or behavior of shared components in a breaking way).
- Modify only the required files and minimize unnecessary changes.

---

# Section 2: Reuse and Code Organization

## 3. Never Duplicate Code — Reuse Components, Hooks and Utilities

Before writing new logic or UI, search whether similar logic already exists. Reuse existing components, custom hooks and utilities instead of copy-pasting or recreating them in every page. If logic or UI can be reused later, make it generic instead of page-specific.

### ✅ Good

```jsx
<Button />

<DataTable columns={columns} data={users} />

useDebounce()

formatDate()   // one shared util, used everywhere
```

### ❌ Bad

```jsx
<UserTable />
<OrderTable />
<ProductTable />   // same table copied three times
```

Copying `formatDate` into multiple components, or re-implementing the same fetch/debounce logic in every page.

## 4. Logic Must Reside in Hooks, Services and Helper Files

Components and pages should only render UI and orchestrate high-level calls. Place logic in dedicated files:

- Stateful or reusable logic → custom hooks (`hooks/`).
- Pure helper/transform functions → helper/utility files (`utils/`).
- API calls → service files (`services/`).

### ✅ Good

A page component that calls `useUsers()` and renders the result, with the data logic living in the hook and service.

### ❌ Bad

Defining multiple helper functions, data transformers, or API calls directly inside a component or page file.

---

# Section 3: Messages and Constants

## 5. No Hardcoded Messages, Magic Numbers or Strings

Never write user-facing text directly in components or logic (toast messages, validation messages, error messages, labels); all messages must come from shared constants (or the project's i18n files if it uses them). Never hardcode values that may change (routes, query keys, storage keys, page sizes, timeouts); define them as named constants in a centralized location.

---

# Section 4: Component and Function Design

## 6. Keep Components and Functions Small, Flat and Simple

- One component or function should have one responsibility. Functions should generally stay under **30-40 lines**; split a component into smaller components or hooks when it grows large.
- Functions should have a cognitive complexity of **15 or less**.
- Avoid deep nesting; prefer early returns. Avoid nested ternaries in JSX.
- If a function or component has nested loops, complex branching or heavy conditional rendering, extract it into smaller, focused helpers, hooks or subcomponents.

### ✅ Good

```jsx
if (isLoading) return <Loader />;
if (!user) return <NotFound />;

return <UserProfile user={user} />;
```

### ❌ Bad

One 300-line component doing data fetching, validation, formatting and rendering, or JSX with several nested ternaries.

---

# Section 5: Naming and Imports

## 7. Follow Naming Conventions

Use the convention already followed by the project, and stay consistent. If the project has none, use:

- Components and component files: `PascalCase` (`UserCard.jsx`)
- Custom hooks: `camelCase` starting with `use` (`useUsers`)
- Functions and variables: `camelCase`
- Constants: `UPPER_CASE`
- Types/interfaces (TypeScript): `PascalCase`
- Non-component files: follow the project's existing style (`camelCase` or `kebab-case`)

## 8. Keep Imports Clean, Organized and at the Top of the File

- All import statements must be placed at the beginning of the file, ordered as: React, Third-party Packages, Project Imports (use the project's path alias, such as `@/`, if configured).
- Never import inside functions, loops, or conditional blocks. Lazy loading with `React.lazy` / dynamic `import()` for code splitting is the documented exception.
- Never use wildcard imports.
- Only import what is actually used; remove unused imports.

### ✅ Good

```jsx
// React
import { useState } from "react";

// Third-party Packages
import { useQuery } from "@tanstack/react-query";

// Project Imports
import { MESSAGES } from "@/constants/messages";
import { UserCard } from "@/components/UserCard";
```

### ❌ Bad

```jsx
import * as Utils from "@/utils";                 // wildcard
import { useState, useEffect, useMemo } from "react";   // only useState is used
```

---

# Section 6: API and Routing Standards

## 9. Use a Central API Layer and Common Response Model

- All API calls must go through one configured client (axios instance or fetch wrapper) and service files. Components must never call `fetch`/`axios` directly.
- Handle every API response through the same shape. If the project already defines one, follow it; otherwise assume this default (matches the backend rules).

### Detail Response

```json
{
  "success": true,
  "status": 200,
  "message": "User fetched successfully",
  "data": {}
}
```

### List Response

```json
{
  "success": true,
  "status": 200,
  "message": "Users fetched successfully",
  "data": [],
  "pagination": {
    "currentPage": 1,
    "totalPages": 10,
    "totalItems": 120,
    "itemsPerPage": 10,
    "hasNextPage": true,
    "hasPrevPage": false
  }
}
```

### ❌ Bad

Different request/response handling in different components, or each page creating its own axios instance.

## 10. Follow Consistent Endpoint and Route Naming

- API endpoints must be defined once, in constants, and use nouns (matching the backend REST naming), not verbs.
- Application route paths should also use nouns.

### ✅ Good

```js
API_ENDPOINTS.USERS = "/users";
API_ENDPOINTS.USER_BY_ID = (id) => `/users/${id}`;

ROUTES.USERS = "/users";
```

### ❌ Bad

```js
axios.post("/create-user");     // verb in endpoint, hardcoded in a component
axios.get("/getUsers");
```

---

# Section 7: Error Handling

## 11. Catch Specific Errors and Always Log Unexpected Errors

Catch only specific errors whenever possible. Unexpected errors must be logged before a user-friendly message (from constants) is shown, and must never be silently swallowed. Use error boundaries for rendering errors.

### ✅ Good

```jsx
try {
  await createUser(payload);
} catch (error) {
  logger.error(error);
  toast.error(MESSAGES.SOMETHING_WENT_WRONG);
}
```

### ❌ Bad

```jsx
try {
  await createUser(payload);
} catch (e) {}
```

---

# Section 8: Code Quality and Cleanliness

## 12. Production-Ready, Self-Explanatory Code Only

Every implementation should be:

- Clean
- Readable
- Reusable
- Typed (TypeScript types, or PropTypes if the project uses plain JavaScript)
- Well documented
- Scalable
- Maintainable

Code should explain itself. Avoid unnecessary comments for obvious code. Avoid temporary fixes or hacky implementations.

### ✅ Good

```jsx
const isEmailVerified = true;
```

### ❌ Bad

```jsx
const x = true;
```

## 13. Never Leave Dead Code or TODOs

Remove:

- commented code (including commented JSX)
- unused components, functions, state and variables
- leftover `console.log` / debugging code
- old implementations
- TODOs (resolve them before merging)

### ❌ Bad

```jsx
// <OldUserCard />
//
// console.log("here", data);

// TODO: implement later
```

---

# Final Rule

**Think → Analyze → Reuse → Implement**

Never start coding immediately.

Always analyze the existing project first, then implement the most maintainable and reusable solution.

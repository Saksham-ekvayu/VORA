# AI Development Rules — Backend (Python / Node)

These rules are instructions for the AI assistant. They apply to **every backend project**, whether it is built with Python (FastAPI, Django, Flask, etc.) or Node.js (Express, NestJS, etc.). Whenever the AI receives a command to implement, fix or modify anything, it must follow these rules first, before writing any code.

---

# How the AI Must Apply These Rules

- **Project-independent:** these rules do not depend on any single project. Detect the project's language and framework (Python or Node, JS or TS) before writing code, and translate the pseudo-code examples into that language.
- **Project conventions win:** if the project already has an established convention (naming, folder structure, response format, constants location, error handling), follow it. The defaults here apply only when the project has none.
- **Discover, then build:** never assume which helpers, base classes or folders exist. Inspect the project first.
- **No unnecessary additions:** do not introduce a new pattern, library or folder when the project already solves the problem.

---

# Section 1: Workflow

## 1. Analyze and Verify Before Implementing

Before writing any code, always follow this checklist:

- Understand the existing project structure.
- Search the project for similar/existing models, schemas, services, repositories and utilities.
- Follow the existing architecture and coding style.
- Reuse existing models, services, and utilities whenever possible.
- Follow naming conventions.
- Keep implementation modular.
- Do not introduce a new pattern if an existing one already solves the problem.
- Never assume something doesn't already exist — only after verifying, write new code.

## 2. Follow Existing Style and Do Not Break Existing Functionality

When modifying existing code:

- Understand the current implementation first.
- Follow existing formatting, naming and architecture.
- Preserve backward compatibility (do not change existing API contracts, response shapes or database fields in a breaking way).
- Modify only the required files and minimize unnecessary changes.

---

# Section 2: Reuse and Code Organization

## 3. Never Duplicate Code — Reuse Existing Utilities and Write Reusable Code

Before writing new logic, search whether similar logic already exists. Reuse existing functions/utilities instead of copy-pasting or recreating them in every module. If logic can be reused later, make it generic instead of module-specific.

### ✅ Good

```
PasswordHasher.hash()      // one shared utility, used everywhere

Pagination                 // one generic class
BaseResponse
FileUploader
```

Shared logic (dates, hashing, formatting) lives in one shared utilities location and is imported wherever needed.

### ❌ Bad

```
ProductPagination
OrderPagination
UserPagination
```

Copying the same hashing logic into multiple services, or creating a separate date-utility file inside every module.

## 4. Helper Functions Must Reside in Helper Files

Routers/controllers should only be responsible for endpoint routing and orchestrating high-level calls. Keep each layer in its own place:

- Business logic → services.
- Data access and queries → repositories/models.
- Utility and helper logic → a dedicated helper/utility file.

### ✅ Good

Helper logic extracted to `helpers.py` / `helpers.js` and imported into the router/controller.

### ❌ Bad

Defining multiple helper functions, data transformers, or database queries directly inside a router/controller file.

---

# Section 3: Messages and Constants

## 5. No Hardcoded Messages, Magic Numbers or Strings

Never write user-facing messages directly; all messages must come from shared constants. Never hardcode values that may change; define them as named constants in a centralized location.

---

# Section 4: Function Design

## 6. Keep Functions Small, Flat and Simple

- One function should have one responsibility and should generally stay under **30-40 lines**.
- Functions should have a cognitive complexity of **15 or less**.
- Avoid deep nesting; prefer early returns.
- If a function grows too large, has nested loops, or has complex branching, split it into smaller, focused helper functions.

### ✅ Good

```
validate_password()
create_user()
send_email()
```

```
if not user:
    return

process_user()
```

### ❌ Bad

One 300-line function doing validation, database operations, email sending and logging.

```
if ...:
    if ...:
        if ...:
            if ...:
```

---

# Section 5: Naming and Imports

## 7. Follow Naming Conventions

Use the convention already followed by the project, and stay consistent. If the project has none, use:

| Item                  | Python          | Node.js                                                  |
| --------------------- | --------------- | -------------------------------------------------------- |
| Classes / types       | `PascalCase`    | `PascalCase`                                             |
| Functions / variables | `snake_case`    | `camelCase`                                              |
| Constants             | `UPPER_CASE`    | `UPPER_CASE`                                             |
| Files                 | `snake_case.py` | follow the project's style (`kebab-case` or `camelCase`) |

## 8. Keep Imports Clean, Organized and at the Top of the File

- All import statements must be placed at the beginning of the file, ordered as: Standard Library / Node built-ins, Third-party Packages, Project Imports.
- Never import modules inside functions, loops, or conditional blocks (including `require()` in Node) unless there is a very specific and documented reason (such as avoiding circular imports or optional dependencies).
- Never use wildcard imports.
- Only import what is actually used; remove unused imports.

### ✅ Good

```python
# Standard Library
import uuid

# Third-party Packages
from fastapi import APIRouter

# Project Imports
from app.shared.messages import Messages
```

```js
// Node built-ins
import crypto from "node:crypto";

// Third-party Packages
import { Router } from "express";

// Project Imports
import { MESSAGES } from "../shared/messages.js";
```

### ❌ Bad

```python
from app.shared.messages import *
from fastapi import APIRouter, Depends, Request   # only APIRouter is used

def create_user():
    from app.modules.users.service import UserService
```

```js
import * as Utils from "../shared/utils.js"; // wildcard

function createUser() {
  const { UserService } = require("../users/service"); // import inside a function
}
```

---

# Section 6: API Standards

## 9. Use Common API Response Models

All APIs must follow the same response structure. If the project already defines one, follow it; otherwise use this default.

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

Different response formats for different APIs.

## 10. Follow Consistent API Naming

REST endpoints should use nouns, not verbs.

### ✅ Good

```
GET /users

POST /users

GET /users/{id}
```

### ❌ Bad

```
POST /create-user

GET /getUsers

POST /deleteUser
```

---

# Section 7: Error Handling

## 11. Catch Specific Exceptions and Always Log Unexpected Errors

Catch only specific exceptions/error types whenever possible. Unexpected errors must be logged before being returned, and must never be silently swallowed.

### ✅ Good

```python
except ValueError:
    ...

logger.exception(error)
raise InternalServerException()
```

```js
if (error instanceof ValidationError) {
  ...
}

logger.error(error);
throw new InternalServerException();
```

### ❌ Bad

```python
except Exception:
    pass
```

```js
catch (error) {}
```

---

# Section 8: Code Quality and Cleanliness

## 12. Production-Ready, Self-Explanatory Code Only

Every implementation should be:

- Clean
- Readable
- Reusable
- Typed (type hints in Python, TypeScript types if the Node project uses TypeScript)
- Well documented
- Scalable
- Maintainable

Code should explain itself. Avoid unnecessary comments for obvious code. Avoid temporary fixes or hacky implementations.

### ✅ Good

```
is_email_verified = true
```

### ❌ Bad

```
x = true
```

## 13. Never Leave Dead Code or TODOs

Remove:

- commented code
- unused functions
- unused variables
- old implementations
- leftover debugging code (`print`, `console.log`)
- TODOs (resolve them before merging)

### ❌ Bad

```
# old_create_user()
#
# def test():
#     ...

# TODO:
# implement later
```

---

## 14. Python Static Analysis, Pylint & Type-Safety Compliance

To prevent recurring Pylint, Ruff, Mypy, and SonarQube findings in Python backend services:

- **Never Suppress Rules (`# pylint: disable=...`):** Fix the underlying code rather than disabling Pylint, Ruff, or Mypy rules (except pre-approved Alembic migration / `env.py` edge cases).
- **Import Ordering & Top-Level Imports (`C0411`, `C0415`):** Group imports strictly as `stdlib → third-party (including vora_shared inside services) → first-party (app.*, tests.*)`. Keep imports at module top-level (avoid inline imports inside functions unless breaking a circular dependency). In `shared/alembic/env.py`, keep third-party `alembic`/`sqlalchemy` imports before `vora_shared` inside `# isort: off` / `# isort: on`.
- **Lazy Logging (`W1203`):** Always use `%s` placeholders in logger calls (`logger.info("User %s updated", user_id)`), never f-strings (`logger.info(f"...")`).
- **Specific Exceptions, No Redundant Subclasses & Chaining (`W0718`, `W0707`, `S5713`):** Catch specific exception tuples (`SQLAlchemyError`, `OSError`, `ValueError`, `HTTPException`) instead of bare `Exception`, chain re-raised exceptions (`raise ... from exc`), and never include both a subclass and its base class in the same `except (...)` tuple (e.g., omit `KeyError` when `LookupError` is caught; omit `json.JSONDecodeError`/`UnicodeDecodeError` when `ValueError` is caught; omit `TimeoutError`/`smtplib.SMTPException` when `OSError` is caught).
- **Function & Module Complexity (`R0913`, `R0914`, `R0915`, `R0911`, `R0917`, `C0302`, `S3776`):** Keep functions to ≤ 5 positional/total arguments (group extra parameters into a `dataclass`, `TypedDict`, or Pydantic model), ≤ 15 local variables, ≤ 50 statements, ≤ 6 return statements, Cognitive Complexity ≤ 15, and split modules before they exceed 1,000 lines.
- **No Built-in Shadowing, Outer-Scope Shadowing, or Cross-Module Private Access (`W0622`, `W0621`, `W0212`):** Do not name variables or parameters `id` or `type` (use `item_id` or FastAPI `Path(alias="id")`), avoid shadowing module-level names in inner scopes, and never import `_private` helpers across modules (make shared helpers public).
- **No `global` State & Naming Conventions (`W0603`, `C0103`):** Use `@functools.lru_cache(maxsize=1)` or a module-level container instead of `global`; use `snake_case` for local variables and attributes (`UPPER_CASE` only for module constants).
- **Clean Control Flow & File Hygiene (`R1705`, `R1714`, `C0121`, `C0305`, `W0105`, `S125`):** Omit `else:` after `return`/`raise`, use `in (...)` instead of chained `==` comparisons, use `.is_(True)`/`.is_(False)` in SQLAlchemy filters, avoid bare unused strings or decorative comment banners (`# ───`), and end files with a single newline.
- **Explicit Encoding & Network Timeouts (`W1514`, `W3101`):** Always pass `encoding="utf-8"` to `open()`, `read_text()`, and `write_text()`, and pass an explicit `timeout=` to `requests` / `httpx` calls.
- **FastAPI Decorators & Mypy Hygiene (`S8411`):** Keep `@router.*` decorators directly on the route handler function (never above extracted helpers), annotate empty/heterogeneous dicts and lists (`dict[str, Any]`, `list[Any]`), ensure `Unpack[TypedDict]` keys do not overlap explicit parameters, and return explicit values (e.g., `return None`) on typed functions.
- **Mandatory Linter & Type Gate:** Run Ruff, Mypy, and per-service Pylint (`scripts/batch/lint_code.bat` & `mypy_check.bat`) before completing backend changes.

---

## 14. Python Static Analysis, Pylint & Type-Safety Compliance

To prevent recurring Pylint, Ruff, Mypy, and SonarQube findings in Python backend services:

- **Never Suppress Rules (`# pylint: disable=...`):** Fix the underlying code rather than disabling Pylint, Ruff, or Mypy rules (except pre-approved Alembic migration / `env.py` edge cases).
- **Import Ordering & Top-Level Imports (`C0411`, `C0415`):** Group imports strictly as `stdlib → third-party (including vora_shared inside services) → first-party (app.*, tests.*)`. Keep imports at module top-level (avoid inline imports inside functions unless breaking a circular dependency). In `shared/alembic/env.py`, keep third-party `alembic`/`sqlalchemy` imports before `vora_shared` inside `# isort: off` / `# isort: on`.
- **Lazy Logging (`W1203`):** Always use `%s` placeholders in logger calls (`logger.info("User %s updated", user_id)`), never f-strings (`logger.info(f"...")`).
- **Specific Exceptions, No Redundant Subclasses & Chaining (`W0718`, `W0707`, `S5713`):** Catch specific exception tuples (`SQLAlchemyError`, `OSError`, `ValueError`, `HTTPException`) instead of bare `Exception`, chain re-raised exceptions (`raise ... from exc`), and never include both a subclass and its base class in the same `except (...)` tuple (e.g., omit `KeyError` when `LookupError` is caught; omit `json.JSONDecodeError`/`UnicodeDecodeError` when `ValueError` is caught; omit `TimeoutError`/`smtplib.SMTPException` when `OSError` is caught).
- **Function & Module Complexity (`R0913`, `R0914`, `R0915`, `R0911`, `R0917`, `C0302`, `S3776`):** Keep functions to ≤ 5 positional/total arguments (group extra parameters into a `dataclass`, `TypedDict`, or Pydantic model), ≤ 15 local variables, ≤ 50 statements, ≤ 6 return statements, Cognitive Complexity ≤ 15, and split modules before they exceed 1,000 lines.
- **No Built-in Shadowing, Outer-Scope Shadowing, or Cross-Module Private Access (`W0622`, `W0621`, `W0212`):** Do not name variables or parameters `id` or `type` (use `item_id` or FastAPI `Path(alias="id")`), avoid shadowing module-level names in inner scopes, and never import `_private` helpers across modules (make shared helpers public).
- **No `global` State & Naming Conventions (`W0603`, `C0103`):** Use `@functools.lru_cache(maxsize=1)` or a module-level container instead of `global`; use `snake_case` for local variables and attributes (`UPPER_CASE` only for module constants).
- **Clean Control Flow & File Hygiene (`R1705`, `R1714`, `C0121`, `C0305`, `W0105`, `S125`):** Omit `else:` after `return`/`raise`, use `in (...)` instead of chained `==` comparisons, use `.is_(True)`/`.is_(False)` in SQLAlchemy filters, avoid bare unused strings or decorative comment banners (`# ───`), and end files with a single newline.
- **Explicit Encoding & Network Timeouts (`W1514`, `W3101`):** Always pass `encoding="utf-8"` to `open()`, `read_text()`, and `write_text()`, and pass an explicit `timeout=` to `requests` / `httpx` calls.
- **FastAPI Decorators & Mypy Hygiene (`S8411`):** Keep `@router.*` decorators directly on the route handler function (never above extracted helpers), annotate empty/heterogeneous dicts and lists (`dict[str, Any]`, `list[Any]`), ensure `Unpack[TypedDict]` keys do not overlap explicit parameters, and return explicit values (e.g., `return None`) on typed functions.
- **Mandatory Linter & Type Gate:** Run Ruff, Mypy, and per-service Pylint (`scripts/batch/lint_code.bat` & `mypy_check.bat`) before completing backend changes.

---

# Final Rule

**Think → Analyze → Reuse → Implement**

Never start coding immediately.

Always analyze the existing project first, then implement the most maintainable and reusable solution.

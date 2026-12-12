# VORA Workflow User Stories

## Common Reusable User Stories (`R1` -- `R13`)

### STORY R1 --- Validate All Form Fields, Formats, Duplicates, Dates & Passwords

#### User Story

As a VORA user, I want every input field checked with clear rules, so
that wrong, blank, or duplicate values are stopped before anything is
saved.

#### Description

```gherkin
Feature: Common form field and format validation
  As a VORA user
  I want clear validation on text, names, emails, phones, addresses, codes, dates, comments, and passwords
  So that only clean, valid data enters the system

  Scenario: Accept valid fields
    Given a user enters valid names, contacts, dates, comments, and passwords matching every rule
    When they submit the form
    Then both the screen and server accept the input and save cleanly

  Scenario: Reject invalid, blank, or duplicate fields
    Given a user enters spaces only, 3 identical letters in a row, wrong length, invalid format, matching phone numbers, invalid dates, or an already-used email or phone
    When they submit the form
    Then the screen and server block saving and show an exact error message beside the problem field
```

**Exact Field Rules Checked by R1:**

1.  **No Repeated Letters:** Text fields (Name, Organization Name,
    Designation, Category Name, Description, Locality, Section Name,
    Control Name/Description, Deployment Point Name, Review Remarks,
    Rejection Reason, Evidence Path, Notification Title/Message) cannot
    contain the same letter more than twice in a row (for example,
    `aaa`).
2.  **Person Name:** Required, 3 to 30 non-space characters. Letters,
    spaces, hyphens (`-`), and apostrophes (`'`) only; trimmed and
    capitalized on save.
3.  **Organization Name:** Required, 3 to 30 non-space characters on the
    UI (server rules align cleanly). Letters, spaces, periods (`.`),
    hyphens (`-`), and apostrophes (`'`) only.
4.  **Designation:** Optional, max 15 non-space characters. Letters,
    numbers, spaces, hyphens (`-`), underscores (`_`), and parentheses
    `()` only.
5.  **Email:** Required, trimmed and lowercased, valid `name@domain.tld`
    format (domain max 253 characters, TLD at least 2 characters), and
    unique across both Users and Organizations.
6.  **Primary & Secondary Phone:** Primary phone is required on user and
    organization creation (blank empty values never erase saved
    numbers). Must follow valid country format (10--15 digits for users,
    7--15 digits for organizations) with no all-repeated digits. Primary
    and Secondary phone numbers must be different. Neither number can
    already belong to another User or Organization (checked across both
    local and international formats).
7.  **Addresses:** Permanent Address requires Country, State, City, and
    Locality. Temporary Address requires all 4 fields unless "Same as
    Permanent Address" is checked.
8.  **Framework Category Fields:** Code is required, 2 to 100
    characters, lowercase letters, numbers, and underscores (`_`) only,
    cannot start or end with `_`, and must be unique. Category Name is
    required (2 to 200 characters, never spaces only). Description max
    1000 characters.
9.  **Framework Version:** Required. Must start with the category code
    prefix (for example, `ISO27001:`) followed by a valid 4-digit year
    (`19xx`, `20xx`, or `21xx`).
10. **Passwords, OTP & Roles:** Password must be at least 8 characters
    with uppercase, lowercase, number, and special character
    (`@$!%*#?&`). New password must differ from current password, and
    Confirm Password must match on both screen and server. Verification
    codes (OTP) must be exactly 6 digits. User roles must match valid
    platform roles.
11. **Dates & Scheduler Windows:** Filter dates cannot be in the future,
    must reject bad date formats, keep sibling search filters intact,
    and keep End Date on or after Start Date. Subscription/Renewal dates
    require Start and End dates with End Date strictly after Start Date
    and strictly after current time. Evidence Collector schedules
    require both Start and End date-times with End Time strictly after
    Start Time, valid interval minutes (at least 1), and valid daily
    hours (0--23) and minutes (0--59).
12. **Comments, Reasons & Weightages:** Comments are optional on
    approval, but mandatory on rejections, package returns, specialist
    overrides, and category access rejections. Reasons and remarks allow
    max 500 characters and block `aaa`. Control weightages must be
    numeric between 1 and 10 (rejecting booleans or text).
13. **Notifications, Links & Record IDs:** Notification title (1--200
    characters) and message (1--2000 characters) cannot be blank or
    spaces only. Target redirect paths (max 500 characters) must stay
    inside the app (never external URLs). Record IDs must be valid
    24-character hex IDs and return a clean validation error if
    malformed.

#### Acceptance Criteria

AC-01: Blank or spaces-only required fields, 3 identical letters in a
row (`aaa`), invalid characters, and strings outside min/max limits are
rejected clearly on both UI and server.

AC-02: Both primary and secondary phone numbers are checked for valid
format, must differ from each other, cannot reuse an email or phone
already belonging to another User or Organization, and cannot be cleared
to blank text accidentally.

AC-03: All 4 Permanent Address fields (and Temporary Address fields
unless copied) are validated cleanly before saving an organization.

AC-04: Category codes with uppercase letters, spaces, leading/trailing
underscores, or duplicates are blocked; framework versions missing the
category code prefix or a 4-digit year are blocked.

AC-05: Passwords failing strength checks, matching the current password,
or failing Confirm Password match are blocked on both screen and server;
non-6-digit OTPs and invalid role names are rejected.

AC-06: Future filter dates, malformed dates, equal or reversed scheduler
start/end times, past subscription end dates, blank rejection/return
comments, comments over 500 characters, over-length notifications,
unsafe redirect links, and invalid 24-character record IDs are blocked
clearly before saving.

---

### STORY R2 --- Verify User Role, Organization Scope, Unique Admin Rules & Active License

#### User Story

As a platform owner, I want every page and server request checked for
active user status, role permission, organization scope, unique admin
rules, and active license dates, so that no unauthorized or expired
action can ever happen.

#### Description

```gherkin
Feature: Common access, organization scope, and active license guard
  As a platform owner
  I want screen and server checks on every role, organization, assignment, and subscription term
  So that out-of-scope, inactive, revoked, or expired requests are always blocked

  Scenario: Allow an authorized action under an active license
    Given an active, email-verified user inside an active organization holds the needed role and primary ownership for an active framework
    When they open a page or perform an action
    Then the system allows it and shows only data for their organization and assigned frameworks

  Scenario: Block unauthorized, cross-organization, duplicate-admin, or expired requests
    Given a user lacks the required role, has a temporary password, points to another organization, tries to add a second Super Admin or Org Admin, or acts on a revoked or expired license
    When they open the screen or call the server directly
    Then the server denies the request cleanly (403 or 409), changes nothing, and explains why
```

#### Acceptance Criteria

AC-01: Only active, email-verified users belonging to active,
non-deleted organizations can use the platform; users with a temporary
password stay blocked from protected screens and server APIs until they
set a new password.

AC-02: Every endpoint, file preview, file download, report export,
analytics view, live log stream, and background setup checks caller role
and permissions directly on the server --- hiding sidebar buttons alone
is never enough.

AC-03: Every user sees and manages only records belonging to their own
organization and active assigned frameworks; cross-organization or
unassigned requests are denied cleanly without exposing any data.

AC-04: At most 1 Super Admin can exist on the platform and at most 1 Org
Admin per organization (second admin creation or promotion returns
`409 Conflict`).

AC-05: Users cannot edit their own role, deactivate or delete their own
account, or change another admin's role; Org Admins can manage only
permitted roles inside their own organization.

AC-06: Any non-active license state (`Scheduled` before start date,
`Expired` at or after end date, `Incomplete` missing dates, `Revoked`,
or `Deactivated`) locks all edits, AI jobs, package changes, and
collector runs across both UI buttons and server APIs while keeping past
reports and logs readable.

---

### STORY R3 --- Check and Store Uploaded Documents

#### User Story

As a VORA user, I want every uploaded document checked for format, size,
real content, and duplicates before saving, so that empty, corrupt, or
invalid files never break processing.

#### Description

```gherkin
Feature: Check and store uploaded documents
  As a VORA user
  I want every uploaded file checked on both the screen and server before it is stored
  So that only valid, readable, non-duplicate files move forward

  Scenario: Store a valid document
    Given the user is authorized to upload to the selected framework or package
    When they upload supported files within the size limit
    Then files save with their name, size, SHA-256 hash, uploader, time, and status inside a neat scrollable list

  Scenario: Reject an invalid document without leaving leftovers
    Given a file is empty, corrupt, spoofed, too large, unsupported, or a duplicate hash
    When the user submits the upload
    Then the system rejects the invalid file and deletes any partial saved files automatically
```

#### Acceptance Criteria

AC-01: Supported formats (`.pdf`, `.docx`, UTF-8 `.txt`, `.xlsx`,
`.csv`, plus `.doc`/`.json` where enabled) and the aligned max file size
limit match consistently across UI, server, and AI extraction parser.

AC-02: Files right at (and 1 byte below) the max size pass, while files
1 byte over the limit fail cleanly; zero-byte empty files (`0` bytes)
and missing filenames are always rejected.

AC-03: Both filename extensions and actual file content/MIME types are
verified on initial upload and updates so spoofed files (for example, an
executable renamed to `.pdf`) or corrupt files are rejected.

AC-04: Uploading multiple files shows a fixed-height scrollable file
list on the screen, blocks duplicate SHA-256 hashes or duplicate batch
filenames, and cleans up every partial disk file if any file in the
upload fails or conflicts.

---

### STORY R4 --- Track AI Document Extraction, Retry Failures & Enforce Merge Gate

#### User Story

As a framework owner, I want clear status tracking for every file's AI
extraction and strict blocks before merging or finalizing, so that
failed or incomplete documents never produce empty or broken controls.

#### Description

```gherkin
Feature: Common AI extraction, safe retry, and merge gate
  As a framework owner
  I want every active document extracted cleanly before merge, comparison, gap analysis, or finalization
  So that missing or zero-control outputs never slip into approved baselines

  Scenario: Extract readable documents and move to merge
    Given valid documents are uploaded
    When AI extraction runs
    Then each file moves from Pending to Processing to Completed cleanly with structured sections, controls, and points

  Scenario: Handle scanned PDFs, zero-control failures, safe retries, and stale invalidation
    Given a document is scanned, fails OCR, produces zero controls, or fails mid-extraction
    When extraction finishes or the user retries
    Then zero-control or unreadable files save as Failed (never Completed), failed files can retry safely, and changing files clears old stale merges and analyses
```

#### Acceptance Criteria

AC-01: Every active file displays its status (`Pending`, `Processing`,
`Completed`, or `Failed`), history timestamps, and failure reason;
unchanged valid files matching an earlier completed SHA-256 hash reuse
that verified result automatically, while failed runs are never reused.

AC-02: Scanned PDFs automatically switch to 300-DPI OCR whenever fewer
than 20 readable lines are found (not only at 0 lines); Word tables
merge cleanly without repeated cells, and large spreadsheets split
smoothly across 4,000-character chunks (15 chunks per batch, 2-chunk
overlap, 16,000-token output).

AC-03: Official Frameworks skip Table-of-Contents noise, recover missed
clauses, keep nested sub-controls, and ensure non-empty Deployment
Points; Client Deployment and Evidence files keep explicit Deployment
Point tables/lists word-for-word without cutting or padding them.

AC-04: Empty text, unreadable files, OCR errors, missing AI keys,
timeouts, broken AI output, or `0` extracted controls always save as
`Failed` (never `Completed` or stuck in `Processing`).

AC-05: Clicking Retry checks caller permission, resets only that failed
file to `Pending`, and immediately re-queues extraction without hurting
sibling files or creating duplicates.

AC-06: Changing draft files or editing controls automatically clears
outdated merge, comparison, and gap results; Merge Controls, Request
Review, and Finalize Framework remain blocked until every active
document finishes cleanly.

---

### STORY R5 --- Protect Parent Records on Delete or Deactivate (Dependency Guard & Confirm Modal)

#### User Story

As an administrator, I want linked child records checked before any
parent record is deleted or deactivated, so that deleting or disabling a
user, category, organization, or framework never leaves broken links.

#### Description

```gherkin
Feature: Common safe delete and deactivate check
  As an authorized administrator
  I want linked child records checked before deleting or deactivating a parent record
  So that broken links never happen and historical records stay intact

  Scenario: Block delete or deactivate when linked records exist
    Given a user, category, access grant, organization, framework, assignment, or sole package has active child links
    When an administrator tries to delete or deactivate it
    Then the server blocks the action (409 Conflict) and lists the exact linked items that must be removed or reassigned first

  Scenario: Re-check links and confirm deletion
    Given all blocking child records are removed, revoked, or reassigned
    When the administrator clicks Delete again
    Then checks run before opening Confirm Delete Modal, confirmation deletes safely, and audit logs remain intact
```

**Protected Parent Rules Checked by R5:**

- **User:** Cannot delete or deactivate if owning active framework
  uploads, category access grants, active primary assignments
  (Auditor, Expert, IT Admin, or Specialist), or open package reviews.
- **Framework Category:** Cannot delete or deactivate while linked
  Official Frameworks, Deployment Frameworks, Assignments, or Access
  Grants exist.
- **Category Access Grant:** Cannot delete while active/approved (must
  revoke first) or while linked frameworks/reviews exist.
- **Organization:** Cannot delete or deactivate while linked Org
  Users, Framework Assignments, Deployment Frameworks, or Evidences
  exist.
- **Official Framework:** Cannot delete once Approved or while linked
  Assignments/Deployment Frameworks exist.
- **Framework Assignment:** Cannot delete while Active (must revoke
  first) or while Deployment Frameworks exist.
- **Deployment Package:** Cannot delete while locked for review or if
  it is the only remaining package.

#### Acceptance Criteria

AC-01: Attempting to delete a protected parent (or deactivate a linked
User, Category, or Organization) while child links exist across any role
or assignment returns `409 Conflict` with the exact blocking items
listed clearly.

AC-02: Clicking Delete checks dependencies first before opening the
Confirm Delete Modal; if `409 Conflict` returns, the dialog reports the
error clearly instead of silently closing.

AC-03: Canceling Confirm Delete leaves data unchanged; confirming
removes the record cleanly so deleted rows no longer appear in lists or
sign-in while audit history stays readable.

AC-04: Active assignments and active category grants cannot be deleted
directly (must be Revoked first); Approved Official Frameworks, locked
packages, and sole packages cannot be deleted.

AC-05: Unauthorized users or users from other organizations calling
delete or dependency checks directly are blocked (`403`).

---

### STORY R6 --- Crop, Rotate and Upload a Profile Photo

#### User Story

As a signed-in user or administrator, I want to crop, zoom, and rotate
my profile photo or organization logo before saving, so that avatars fit
cleanly without distortion.

#### Description

```gherkin
Feature: Crop, rotate, and upload profile or organization avatar
  As a signed-in user or administrator
  I want to crop, zoom, and rotate supported images within 5 MB before upload
  So that profile pictures and organization logos look clean and stay valid

  Scenario: Save a cropped photo
    Given I selected a non-empty JPEG, PNG, GIF, or WebP image up to 5 MB
    When I adjust zoom (1x–3x), pan, or 90-degree rotation and click Confirm
    Then the cropped image uploads safely and updates my displayed photo

  Scenario: Cancel or reject an invalid image
    Given the image is 0 bytes, over 5 MB, wrong format, or I click Cancel
    When validation runs or I cancel
    Then invalid files are blocked before saving and the previous image stays unchanged
```

#### Acceptance Criteria

AC-01: Only non-empty (`> 0` bytes) real image files (`JPEG`, `PNG`,
`GIF`, `WebP` verified by file content as well as file type) up to 5 MB
are accepted; oversized, empty, or spoofed images are rejected without
saving orphan disk files.

AC-02: The Crop & Rotate window supports pan, zoom (`1.0x` to `3.0x`),
and `90°` rotation; confirming uploads the exact cropped result.

AC-03: Clicking Cancel or hitting an upload failure leaves the existing
profile photo or organization logo completely unchanged and reports any
error clearly.

---

### STORY R7 --- Validate Minor and Major Package Patches

#### User Story

As an Org Auditor, I want Minor and Major package updates checked
carefully before saving, so that versions roll forward cleanly without
empty patches or lost history.

#### Description

```gherkin
Feature: Validate Minor and Major deployment package patches
  As an Org Auditor
  I want Minor and Major package patches checked before creating a new package version
  So that only complete, valid package updates move to analysis and review

  Scenario: Save a valid patch
    Given I own an editable package draft (not locked or approved)
    When I submit a Minor patch (keeping/updating docs) or a Major patch (new replacement doc set)
    Then the new version is created cleanly while older versions remain in history

  Scenario: Reject empty, locked, or invalid patches
    Given the current package is locked or approved, no files remain, no actual changes were made, or an unknown file was targeted
    When I submit the patch
    Then saving fails clearly without changing the prior package
```

#### Acceptance Criteria

AC-01: A Minor Patch keeps at least 1 document, requires at least 1 real
add, replace, or remove change (no-op updates fail), and increments
patch versions --- rolling over cleanly at `9` (for example,
`1.0.9 -> 1.1.0`) while guarding invalid version strings.

AC-02: A Major Patch requires at least 1 new replacement document
(0-document Major patches are blocked), starts the next major version
(`X.0.0`), and uses only the new replacement document set without
duplicate filenames.

AC-03: Creating a patch while the current package is locked for review
or already approved, passing invalid patch types, missing uploaded file
bytes, or targeting unknown existing document IDs is rejected cleanly
without altering prior packages.

AC-04: Closing or finishing the Major Patch window clears temporary
selections cleanly, displays accurate current version text, and
preserves all earlier package versions and documents in history.

---

### STORY R8 --- Validate Bulk Agent Email Sheets

#### User Story

As an Org IT Admin or Org Framework Specialist, I want uploaded
invitation spreadsheets checked row by row before sending emails, so
that bad rows are spotted early and good recipients receive setup links
reliably.

#### Description

```gherkin
Feature: Validate bulk agent email sheets
  As an assigned administrator
  I want CSV and Excel recipient sheets checked before queuing agent invitations
  So that invalid spreadsheets fail early and per-recipient send results stay transparent

  Scenario: Send a valid sheet
    Given I selected an assigned LIVE framework under an active license and uploaded a valid CSV or Excel sheet
    When every row passes email and name checks
    Then emails queue cleanly and the screen shows exact Sent or Failed status per recipient

  Scenario: Reject an invalid sheet
    Given the file is empty, exceeds size limit, has no worksheets, misses email headers, or has bad recipient rows
    When I upload the sheet
    Then clear file or row-number errors appear before any email is sent
```

#### Acceptance Criteria

AC-01: Accept only `.csv`, `.xlsx`, and `.xls` files up to the
configured size limit; reject 0-byte files, corrupt files, Excel
workbooks with 0 worksheets (`400`), missing headers, missing email
columns, or sheets with 0 data rows.

AC-02: Accept supported email column names (`reciever_email`,
`receiver_email`, `email`, `to`), validate every email and recipient
name against R1 rules, and report exact row numbers for every invalid
row before sending starts.

AC-03: Duplicate email rows follow the duplicate rule without
invalidating active invitations silently; if sending fails for one row
later, remaining rows still send and every recipient shows exact `Sent`
or `Failed` status on screen and in database history.

AC-04: Only an authorized Org IT Admin or Org Framework Specialist who
has selected an active assigned LIVE framework can send bulk invites;
the server repeats all file, framework, license, and role checks.

---

### STORY R9 --- Add, Edit and Protect Sections, Controls and Weightages (Shared Pattern)

#### User Story

As an authorized framework editor, I want clear rules whenever adding,
editing, or deleting sections, controls, deployment points, or
weightages, so that standard controls stay protected and invalid entries
never save.

#### Description

```gherkin
Feature: Common section, control, and weightage editing checks
  As a Global Expert, Primary Org Auditor, or Primary Org Expert
  I want consistent rules for section names, controls, weightages, and locked states
  So that standard controls cannot be altered and locked baselines stay safe

  Scenario: Add or update an allowed custom control or weightage
    Given the framework, assignment, or package draft is still editable
    When an authorized user adds a control under an existing or unique new section, updates a custom control, or sets weightages from 1 to 10 on applicable controls
    Then all text, uniqueness, and range checks pass cleanly

  Scenario: Block Standard control edits, NA weightages, and locked versions
    Given a user tries to edit or delete a Standard control, update weightage on a Not Applicable control, or edit an approved, finalized, or locked version
    When they submit the edit
    Then the server denies the request cleanly without changing saved controls
```

#### Acceptance Criteria

AC-01: Adding OR editing a control requires non-empty Control Name and
Description (enforced on BOTH Add and Edit), valid existing Section ID
or unique new section name, unique Control ID, and R1 checks (no `aaa`);
invalid section IDs or spaces-only section names return clear errors
rather than falling back silently.

AC-02: Standard framework controls cannot be edited or deleted during
organization assessment; only organization-created Custom Controls can
be added, edited, and deleted while the assignment is editable.

AC-03: Weightages require numeric values (`1–10` required before
Official approval or Assignment finalization, rejecting text or
booleans) and cannot be changed on a Not Applicable control.

AC-04: Editing sections or controls inside a deployment package is
allowed only while the package draft is unlocked (neither approved nor
LIVE) and has documents; deleting the last control in a section
automatically removes the empty section in both UI and database, while
blocking official merged frameworks from dropping to `0` controls.

AC-05: Once an Official Framework is Approved, an Assignment is
Finalized, or a Deployment Package is Locked/Approved/LIVE, all section,
control, and weightage edits are rejected on both UI and server.

---

### STORY R10 --- Submit for Review, Lock, Approve, Reject or Return With Comments (Shared Pattern)

#### User Story

As an uploader or reviewer, I want review submissions to lock active
edits, verify the assigned reviewer, require written comments when
returning or rejecting, and block duplicate reviews, so that approvals
stay clear and traceable.

#### Description

```gherkin
Feature: Common submit-for-review, lock, approve, and return/reject workflow
  As a VORA uploader or reviewer
  I want review locking, eligible reviewer verification, and mandatory comments on return or rejection
  So that reviewed items cannot change mid-review and feedback is always recorded

  Scenario: Lock on submission and approve or return with comments
    Given an Official Framework, Applicability Assessment, or Deployment Package is ready for review
    When submitted to an eligible active reviewer -> editing locks immediately; when reviewed -> Approve advances the stage, while Return or Reject saves mandatory comments and returns it for fixes

  Scenario: Block wrong reviewer, double review, or blank comments
    Given comments are blank on Return or Reject, the caller is not the active assigned reviewer, or the review is already completed
    When the review action is submitted
    Then the system rejects it without altering framework or package status
```

#### Acceptance Criteria

AC-01: Submitting for review verifies the target reviewer is active,
holds the right role (`Global Expert` or `Org Expert`) inside the right
scope, and blocks duplicate submissions while a review is already
requested.

AC-02: Submitting locks further edits and patches on that submitted
version; an already decided review cannot be submitted or decided a
second time.

AC-03: Approving allows optional comments; Returning or Rejecting
strictly requires non-empty R1-valid comments (under 500 characters, no
`aaa`) across both UI modals and server APIs, then updates status and
notifies recipients cleanly.

---

#### STORY R11 --- Enforce Assignment, Primary Membership, Package and Subscription Preconditions

```gherkin
Feature: Shared workflow precondition and assignment-scope enforcement
  As a VORA workflow owner
  I want every assignment-dependent action to validate the current organization, assignment, primary role owner, package state and subscription
  So that users cannot continue a workflow with revoked, expired, scheduled, incomplete or out-of-scope access

  Scenario: Allow an action for the current primary assignee under an active assignment
    Given the organization and user are active, the framework assignment is valid, the subscription is active, and the user is the current primary owner for the required role
    When the user performs an action permitted at the current workflow stage
    Then the server allows the action only for that organization, assignment and package

  Scenario: Block stale, revoked, expired, scheduled, incomplete or reassigned access
    Given the assignment is missing, revoked, scheduled, expired or incomplete, the organization/user is inactive, or the caller is no longer the primary assignee
    When the caller attempts a protected write, setup, collection, review, deployment or compliance action
    Then the server rejects the request without changing data and returns a clear domain error

  Scenario: Preserve authorized historical read access
    Given the subscription has expired or been revoked after historical records were created
    When an authorized user opens retained history
    Then the system applies the configured read-only retention policy without allowing new operational writes
```

#### STORY R12 --- Deliver Role-Scoped Inbox Tasks, Notifications and Framework Handoffs

```gherkin
Feature: Assignment-driven inbox, notification and workflow handoff
  As an active primary workflow assignee
  I want to receive an inbox task and notification when my workflow stage becomes actionable
  So that I can continue the framework lifecycle without missing a handoff

  Scenario: Notify active primary owners when assignment roles are assigned or changed
    Given an organization framework assignment has primary roles assigned or reassigned
    When the assignment change is committed
    Then only the current active assignees receive the appropriate role-scoped task/notification and the framework timeline records the handoff

  Scenario: Create the IT Admin setup handoff after package LIVE
    Given an approved deployment package is deployed LIVE and an active Primary Org IT Admin exists
    When the LIVE transition completes
    Then the assigned IT Admin receives the Evidence Collector setup task and notification linked to that framework assignment

  Scenario: Create the Specialist compliance handoff after evidence setup is ready
    Given the assigned IT Admin completes the required collector setup and evidence becomes available for processing
    When the configured workflow readiness condition is met
    Then the active Primary Org Framework Specialist receives the compliance workflow task and notification

  Scenario: Prevent duplicate, stale and cross-tenant delivery
    Given an event is retried, an assignee has been replaced, or the event belongs to another organization
    When notification delivery is processed
    Then idempotency prevents duplicate actionable tasks and no inactive, replaced or cross-tenant user receives the event
```

#### STORY R13 --- Reuse AI Extraction Safely and Invalidate Dependent Artifacts

```gherkin
Feature: Content-addressed AI extraction reuse and dependency invalidation
  As a framework owner
  I want unchanged documents to reuse compatible successful extraction while framework-specific analysis remains isolated
  So that AI processing is efficient without mixing results between frameworks or stale document versions

  Scenario: Reuse successful extraction for unchanged compatible file content
    Given the same file content hash and compatible extractor/schema version already have a successful extraction
    When the document is uploaded or processed again
    Then the existing extraction is reused and no duplicate extraction job is created

  Scenario: Keep framework-specific merge and analysis isolated
    Given one extracted document is used by different framework assignments or package versions
    When merge, comparison, gap analysis or compliance evaluation runs
    Then each result is generated and stored in its own framework/assignment/package context

  Scenario: Re-extract changed or incompatible content and invalidate stale results
    Given the file content changes or the extractor/schema version is incompatible
    When processing starts
    Then a new extraction is performed and dependent stale merges, comparisons, gap analyses and compliance artifacts are invalidated

  Scenario: Fail zero-control, unreadable and partial extraction safely
    Given OCR cannot read the document, extraction fails, or no valid controls/sections are produced
    When extraction finishes or a retry is requested
    Then the file is Failed rather than Completed, a reason is stored, and retry safely re-queues the work
```

---

## End-to-End Workflow User Stories

---

## 0. Super Admin Bootstrap

### STORY 0.1 --- Register, Verify and Secure the Initial Super Admin Account

**Common Checks Required First:** Pass **R1** (Name, Email, Designation,
Phone, Password, 6-digit OTP) and **R2** (Only 1 Super Admin allowed).

#### User Story

As a platform owner, I want to create and verify the single Super Admin
account with strict validation, strong password lifecycle rules, safe
lost-access recovery, and security protection, so that platform setup
starts securely without weak credentials or duplicate admins.

#### Description

```gherkin
Feature: Initial Super Admin bootstrap, security hardening, and recovery
  As a platform owner
  I want only one verified Super Admin account with strong password rules, active-session protection, and safe recovery
  So that no unauthorized user can hijack platform administration

  Scenario: Register and verify the first Super Admin
    Given zero Super Admin accounts exist
    When the first user signs up with valid details and verifies their 6-digit email OTP within 5 minutes
    Then one Super Admin account activates while any second attempt to register or gain Super Admin role is blocked (409) and logged

  Scenario: Enforce password updates, session clearing, and MFA security
    Given the Super Admin sets or updates their password
    When the password breaks strength or reuse rules, or when a valid update succeeds
    Then weak or reused passwords are rejected, and a valid update immediately signs out all existing sessions and tokens

  Scenario: Recover lost Super Admin access safely
    Given the Super Admin forgets their password or loses both primary access and MFA
    When self-service Forgot Password runs -> rate limits and non-disclosing messages apply; when total lockout occurs -> authorized host-level recovery issues one temporary login that forces password change and MFA re-enrollment
```

#### Acceptance Criteria

AC-01: When zero Super Admins exist, initial setup creates exactly 1
Super Admin account; any second registration or role escalation toward
Super Admin fails (`409 Conflict`) and logs the attempt.

AC-02: Super Admin signup and profile updates enforce all **R1** field
rules (`Name` 3--30 non-space characters, valid lowercase `Email`,
optional `Designation` up to 15 characters, valid `Phone`).

AC-03: Initial signup sends a **6-digit verification OTP** valid for **5
minutes** with a 60-second resend timer; OTPs bind strictly to their
purpose (signup vs password reset), and **Resend OTP** issues a
10-minute code only if email delivery succeeds.

AC-04: An unverified Super Admin cannot open admin screens or APIs until
email verification succeeds; only the verified Super Admin manages
platform users, categories, category grants, and organizations.

AC-05: Changing or resetting the Super Admin password invalidates all
existing active sessions, tokens, and WebSockets immediately so old
sessions stop working right away.

AC-06: Forgot Password responses never reveal whether an email exists on
the system, enforce rate limits and attempt caps, and issue single-use
time-limited verification codes.

AC-07: Repeated failed password, OTP, or MFA attempts trigger automatic
throttling and temporary lockout; passwords, OTPs, production JWT keys,
and secrets are never placeholder defaults or written cleanly into logs.

AC-08: On total lockout (loss of both password and MFA device), an
authorized operator follows a documented host CLI break-glass procedure
(never exposed on a public web endpoint) issuing a single-use temporary
login that forces password reset, MFA re-enrollment, and high-severity
audit logging.

AC-09: Target Super Admin security policy enforces mandatory MFA,
`12–128` character password bounds, personal-info exclusion (blocking
name/email substrings inside passwords), and recent password-history
checks _(current code baseline vs this target policy is tracked in
Section 9)_.

---

## 0A. Authentication, MFA Verification, Profile & Settings (All Roles)

### STORY 0A.1 --- Sign In, Change Temporary Password, Verify MFA & Reset Forgotten Password

**Common Checks Required First:** Pass **R1** (Email, Password, 6-digit
OTP) and **R2** (Active Verified User, Active Non-Deleted Organization,
Role Landing Routing).

#### User Story

As any VORA user, I want a secure sign-in flow with forced
temporary-password change on first login, MFA verification, and OTP
password reset, so that only authorized active users can access their
workspace.

#### Description

```gherkin
Feature: Login, forced password change, MFA challenge, and password recovery
  As a VORA user
  I want strict login, first-login password change, 2FA verification, and OTP reset checks
  So that weak, inactive, or compromised credentials cannot enter the platform

  Scenario: Standard login and forced temporary-password change
    Given an active, verified user in an active organization signs in with valid credentials
    When the account uses a temporary password
    Then the user must set a new strong password before any sidebar screen or server API works, and signing out early clears server tokens cleanly

  Scenario: MFA verification challenge on sign-in
    Given MFA is enabled on the account
    When password verification passes
    Then sign-in pauses at the MFA screen (valid for 5 minutes) until a valid 6-digit authenticator code or single-use recovery code is verified

  Scenario: Recover forgotten password with email OTP
    Given a user forgets their password
    When they request a reset OTP, verify the 6-digit code within 5 minutes, and enter matching strong passwords
    Then their password updates cleanly and they can sign in with the new password
```

#### Acceptance Criteria

AC-01: Sign-in rejects wrong credentials, unverified accounts,
deactivated users, deleted users, or suspended/deleted organizations
with clear status messages.

AC-02: Users with a temporary password are forced onto Change Password
first; jumping directly by URL, page refresh, or direct API calls stays
blocked until a new password is saved (and signing out during this step
revokes server session cleanly).

AC-03: When MFA is enabled, sign-in pauses at the MFA prompt (5-minute
challenge timer visible on screen, Verify button disabled until 6
authenticator digits or a recovery code are entered, 30-second code step
with standard clock tolerance); each new login invalidates older
sessions (`single active session`).

AC-04: MFA issues `8` recovery codes (`XXXX-XXXX` format), each valid
once only. Across login verification, setup verification, and MFA
disable, **5 failed attempts** lock verification for **5 minutes**, and
excessive requests from one IP (`20` attempts per 60 seconds) trigger
rate limiting (`429`) with retry countdown.

AC-05: Forgot Password sends a 6-digit reset OTP valid for 5 minutes (10
minutes on resend, 60-second resend cooldown); Reset Password shows live
password strength rules, verifies Confirm Password match, and updates
the password cleanly.

AC-06: Successful sign-in routes every recognized role (`Super Admin`,
`Global Expert`, `Org Admin`, `Org Auditor`, `Org Expert`,
`Org IT Admin`, `Org Framework Specialist`) to `/my-workspace/inbox`
with strict server and route-level role checks (unknown roles never fall
back to Org Admin screens).

---

### STORY 0A.2 --- Manage My Profile, Crop & Rotate Avatar Photo, Security Settings & Confirm Logout

**Common Checks Required First:** Pass **R1** (Name, Phone, Secondary
Phone distinctness, Password rules), **R2** (Cannot edit Email/Role
directly), and **R6** (5 MB Avatar/Logo + Crop/Rotate).

#### User Story

As a signed-in VORA user, I want to update my profile details, crop and
rotate my profile photo, manage my password and MFA, and confirm before
logging out, so that my account stays up to date and protected.

#### Description

```gherkin
Feature: Profile editing, avatar cropping, MFA settings, and logout confirmation
  As a signed-in VORA user
  I want to manage my profile, photo, password, MFA, and sign-out safely
  So that profile changes stay valid and accidental logouts or unauthorized edits are prevented

  Scenario: Update profile details and detect no-op edits
    Given a user opens Edit Profile from My Profile
    When they change Name, Primary Phone, or Secondary Phone (different from Primary Phone) and save
    Then the profile saves, updates the active session name and phone, and blocks no-change saves or read-only field tampering

  Scenario: Crop, zoom, rotate, and upload profile picture
    Given a user selects a valid JPEG, PNG, GIF, or WebP image (up to 5 MB)
    When the Crop & Rotate modal opens
    Then they can pan, zoom (1.0x–3.0x), and rotate 90 degrees before uploading on Confirm (or keeping the old photo on Cancel)

  Scenario: Manage Password, MFA, Recovery Codes, and Logout
    Given a user opens Settings
    When they change password, enable MFA via QR + 6-digit code, regenerate recovery codes, disable MFA with current password, or click Logout
    Then every security step verifies its rules and Logout opens a confirmation dialog before ending the session
```

#### Acceptance Criteria

AC-01: In My Profile, users can edit only Name (3--30 characters, no
`aaa`), Primary Phone, and optional Secondary Phone (must differ from
Primary Phone on both UI and server; clearing a phone with empty text
never erases saved numbers); Email and Role stay read-only and tampering
fails cleanly on the server.

AC-02: Saving Edit Profile without modifying any field stops cleanly
with a "No changes detected" message; valid saves trim and sync Name and
Secondary Phone in the current session.

AC-03: Choosing a profile photo or organization logo validates non-empty
real images (`<= 5 MB`, `JPEG/PNG/GIF/WebP`) before opening the Crop &
Rotate window (**R6**), never saving orphan files if saving fails.

AC-04: In Change Password, the Save button stays disabled until Current
Password, valid New Password (different from Current), and matching
Confirm Password all pass; saving invalidates prior active tokens.

AC-05: Enabling MFA generates a QR secret expiring in **10 minutes** if
abandoned, counts failed setup-verification attempts cleanly, activates
on a valid 6-digit code, and generates **8 recovery codes**.
Regenerating codes voids all previous codes; disabling MFA checks
lockout first, then requires current password + valid code while
disabling modal actions during save.

AC-06: Clicking Logout opens a **Logout Confirmation Modal**; confirming
ends the server session, clears stored tokens, and redirects to Sign In
so browser Back cannot reopen protected screens.

---

## 0B. My Workspace --- Inbox, Notifications & Framework Activity

### STORY 0B.1 --- View Role-Scoped Inbox Tasks, Real-Time Notifications & Framework Activity Timeline

**Common Checks Required First:** Pass **R1** (Safe Notification fields,
URL paths, Date formatting) and **R2** (Role, Organization, and Primary
Assignment Ownership checks).

#### User Story

As any VORA user, I want My Workspace to show only my organization's
relevant Inbox tasks, real-time notifications, and Framework Activity
timeline, so that I immediately know what tasks belong to me and who
owns each stage.

#### Description

```gherkin
Feature: My Workspace Inbox, Notifications, and Framework Tracking
  As a VORA user
  I want a shared workspace landing page with scoped tasks, live notifications, and accurate framework progress
  So that handoffs between teams stay visible without leaking data across roles or organizations

  Scenario: Receive and work on actionable Inbox tasks
    Given a primary role assignment or LIVE deployment creates a task (such as Assign Roles or Set Up Evidence Collector)
    When the assigned user opens My Workspace -> Inbox
    Then they see only their active tasks with accurate totals, can start pending work or dismiss informational notices, and cannot dismiss mandatory action tasks

  Scenario: Receive notifications and view Framework Activity progress
    Given user changes, approvals, LIVE deployments, or license expiry warnings happen
    When a user opens Notifications or Framework Tracking
    Then live alerts navigate safely inside the app and Framework Tracking shows every milestone, active owner, and license status without deleted or duplicate records
```

#### Acceptance Criteria

AC-01: After sign-in, all roles land on `/my-workspace/inbox` and see
only tasks, notifications, and tracking timelines matching their role,
organization, and active assignments.

AC-02: Inbox Tasks support `Pending`, `In Progress`, `Completed`, and
`Dismissed` (cancelled informational) states with debounced search and
accurate "All" tab totals; only the assigned recipient under an active
unrevoked/unexpired assignment can start or dismiss informational tasks
(such as expiry notices or delegated notices), while mandatory tasks
block dismissal.

AC-03: When a deployment package goes LIVE and Evidence Collector setup
is incomplete, active **Primary Org IT Admin** and **Primary Org
Framework Specialist** assignees receive one clear Inbox task and alert
linking directly to Evidence Collector Setup.

AC-04: Reassigning a primary owner or revoking a framework assignment
stops the old owner from getting new tasks and cancels or updates stale
tasks for the previous owner.

AC-05: Notifications allow marking one or all items read and deleting
individual notifications, validate safe internal links across both row
clicks and the View Details menu, deliver Super Admin -\> Org Admin
user-change notifications properly, and close WebSockets when sessions
revoke.

AC-06: Framework Tracking excludes deleted frameworks/assignments,
preserves historical read events clearly across roles (including Super
Admin owner history), rejects invalid filter values (`active`,
`scheduled`, `expired`, `revoked`, `incomplete`), checks active-license
lock flags cleanly, and formats dates without crashing.

---

## 1. Super Admin Platform Setup

### STORY 1.1 --- Create, Update, Activate/Deactivate and Safely Delete Platform Users (Global Experts)

**Common Checks Required First:** Pass **R1** (Name, Email, Phone,
Secondary Phone, Role), **R2** (Super Admin only + Single Super Admin
rule), and **R5** (Safe Delete & Deactivate Guard).

#### User Story

As a Super Admin, I want to create, update, activate, deactivate, and
safely delete platform users such as Global Experts, so that authorized
experts can manage official frameworks without risking duplicate admins
or broken links.

#### Description

```gherkin
Feature: Platform user management (Global Experts)
  As a Super Admin
  I want to manage platform user accounts cleanly with strict validation and safe delete checks
  So that only valid Global Experts access official framework work

  Scenario: Create a Global Expert with temporary password email
    Given a Super Admin enters valid unique contact details and chooses the Global Expert role
    When they submit the form
    Then the account saves with temporary password status and emails login details clearly (reporting email failure cleanly if SMTP fails)

  Scenario: Block unsafe updates or deletions
    Given another role tries to manage users, someone tries to add a second Super Admin, or a Global Expert owns frameworks or category grants
    When update, deactivate, or delete is requested
    Then the server denies unauthorized or duplicate actions and blocks deletion/deactivation (`409`) until linked items are cleared
```

#### Acceptance Criteria

AC-01: Only **Super Admin** can open Platform User management screens or
call its server APIs; any other role receives Access Denied (`403`).

AC-02: Creating or editing a platform user enforces all **R1** rules
(Name 3--30 characters without `aaa`, valid unique Email across
users/orgs, distinct Primary/Secondary phones, valid Role) and blocks
creating a second Super Admin (`409 Conflict`).

AC-03: If the temporary-password email fails to send during creation,
the screen clearly tells the Super Admin that the user was created
without sending email so they can trigger Forgot Password without
creating duplicates.

AC-04: Super Admin cannot deactivate or delete their own account and
cannot change another admin's role.

AC-05: Deleting or deactivating a Global Expert runs **R5** dependency
checks across uploaded frameworks, category access grants, and active
assignments (`409 Conflict` until removed or reassigned), then opens
Confirm Delete Modal.

---

### STORY 1.2 --- Create, Update, Activate/Inactivate and Safely Delete Framework Categories

**Common Checks Required First:** Pass **R1** (Category Code, Name,
Description), **R2** (Super Admin only), and **R5** (Dependency checks
before Delete or Inactivate).

#### User Story

As a Super Admin, I want to create, edit, activate, inactivate, and
safely delete framework categories, so that frameworks stay cleanly
grouped without leaving orphaned frameworks or broken expert grants.

#### Description

```gherkin
Feature: Framework category management and deletion protection
  As a Super Admin
  I want to create, update, activate, inactivate, and safely delete framework categories
  So that active categories remain clean and linked frameworks or organizations never break

  Scenario: Create and update a framework category
    Given a Super Admin enters a unique lowercase code (such as `iso_27001`), valid name, and optional description
    When they save the category
    Then validation checks pass cleanly and Active status controls whether it can be used for new frameworks or grants

  Scenario: Block delete or inactivate while linked records exist
    Given a category still has linked Official Frameworks, Deployment Frameworks, Organization Assignments, or Global Expert Access records
    When the Super Admin tries to delete or inactivate it
    Then the server blocks both actions (`409 Conflict`) and lists the exact linked child records
```

#### Acceptance Criteria

AC-01: Category code checks **R1** rules (`2–100` lowercase letters,
numbers, `_`, no leading/trailing `_`, unique with `409 Conflict`), and
blocks code edits when linked records exist.

AC-02: Category name (`2–200` chars, never spaces only on Create or
Update) and description (max `1000` chars) enforce character limits on
both UI and server without `aaa`.

AC-03: Inactive categories cannot be chosen for new Official Framework
uploads or new Global Expert category access grants; boolean active
filters reject invalid non-boolean text cleanly.

AC-04: Both **Delete** and **Inactivate** run **R5** dependency checks
across non-deleted Official Frameworks, Deployment Frameworks,
Organization Assignments, and Category Access Grants --- returning
`409 Conflict` with exact linked items until unlinked.

AC-05: Permanent Category deletion is hidden from normal organization
and expert screens; only authorized Super Admin delete paths check
dependencies before opening Confirm Delete Modal (without swallowing
`409` errors).

AC-06: Non-Super Admin users calling category create, update, status
toggle, or delete endpoints directly are denied (`403`).

---

### STORY 1.3 --- Request, Grant, Approve, Reject, Revoke and Safely Delete Global Expert Category Access

**Common Checks Required First:** Pass **R1** (IDs and rejection
comments), **R2** (Super Admin grant/approve/revoke/delete; Active
Global Expert request; Active Category), and **R5** (Must revoke active
access before delete).

#### User Story

As a Global Expert and Super Admin, I want Global Experts to request
access to active categories and Super Admin to approve, assign, reject,
revoke, and safely clean up those grants, so that experts only work
inside approved categories.

#### Description

```gherkin
Feature: Global Expert category access request and approval rules
  As a Global Expert or Super Admin
  I want experts to request category access and Super Admin to approve, grant, reject, revoke, or remove access safely
  So that official framework uploads stay limited to approved experts

  Scenario: Global Expert requests category access and Super Admin approves
    Given an active Global Expert needs access to an active Framework Category they do not hold
    When the Global Expert submits an access request and Super Admin approves it (or assigns directly)
    Then the access grant moves to Approved and allows framework work inside that category

  Scenario: Revoke and guard deletion of category access
    Given an expert holds approved access or uploaded frameworks under that category
    When the Super Admin revokes access or tries to delete the grant
    Then active access must be revoked before deletion, linked frameworks block deletion (409), and old framework history remains readable
```

#### Acceptance Criteria

AC-01: Only active Global Experts can request access to active
categories they do not already hold; duplicate pending/approved requests
or requests for inactive categories are rejected.

AC-02: Only **Super Admin** can directly assign, approve, reject,
revoke, or delete category access grants (`403` for non-Super Admin
callers).

AC-03: Granting access checks **R1** and **R2** cleanly: rejects
inactive users, non-Global-Expert users, inactive/missing categories,
already-approved grants, and duplicate category IDs in the same batch
(reporting exact per-category results when assigning multiple
categories).

AC-04: State transitions enforce valid sequence: an already decided
request cannot be approved or rejected again, rejecting a request
requires a written **R1** reason on both UI and server, and **only
`approved` access can be revoked**.

AC-05: Deleting a category access record follows **R5**: active/approved
access cannot be deleted directly (must revoke first), and deletion
blocks (`409 Conflict`) if the expert has uploaded frameworks or
assigned reviews under that category.

AC-06: Once access is revoked, existing framework drafts and versions
remain visible in history, while the expert is blocked immediately from
new uploads, edits, extractions, or finalizations in that category.

---

### STORY 1.4 --- Create & Manage Organizations and Their Single Org Admin

**Common Checks Required First:** Pass **R1** (Org Name, Email,
Primary/Secondary Phone, Permanent/Temporary Addresses), **R2** (Super
Admin only + **Single Org Admin per Organization**), **R5**
(Organization Safe Delete & Deactivate Guard), and **R6** (5 MB
Organization Logo upload).

#### User Story

As a Super Admin, I want to create and manage customer organizations
along with each organization's single dedicated Org Admin, so that every
customer gets an isolated workspace with one accountable admin.

#### Description

```gherkin
Feature: Organization management and single Org Admin enforcement
  As a Super Admin
  I want to create, update, deactivate, upload logos for, and safely delete organizations with 1 Org Admin
  So that every customer organization is isolated and clearly administered

  Scenario: Create an organization and its single Org Admin
    Given a Super Admin enters valid organization details, address fields, and optional first Org Admin info
    When they submit the form
    Then the organization saves, enforces single Org Admin uniqueness, and sets up the Org Admin clearly (allowing retry if user setup/email fails without creating duplicate orgs)

  Scenario: Block duplicate Org Admin or unsafe organization deletion
    Given an organization already has an Org Admin, or still owns users, assignments, packages, or evidences
    When someone tries to add a second Org Admin or delete/deactivate the organization
    Then adding another Org Admin fails (409 Conflict) and deletion/deactivation blocks with exact linked child counts until cleared
```

#### Acceptance Criteria

AC-01: Organization Name (3--30 non-space characters), valid unique
Email, Primary Phone (required on creation), and distinct Secondary
Phone are checked on both UI and server.

AC-02: All 4 Permanent Address fields are required, and Temporary
Address requires all 4 fields unless "Same as Permanent" is checked.

AC-03: Only **Super Admin** can create, list, edit, activate/deactivate,
update logos (`/admin` path), or delete organizations (`403` for
non-Super Admin). Each organization can have **at most 1 Org Admin**
(`409 Conflict` if another is created or promoted).

AC-04: Super Admin (on org management) and Org Admin (for their own
organization) can upload and crop an organization logo under **R6**
rules (`<= 5 MB`, real image check).

AC-05: If organization creation succeeds but initial Org Admin user
creation or email sending fails, the UI clearly reports both outcomes so
the Super Admin can complete user setup without duplicating the
organization.

AC-06: Deactivating an organization stops its users from signing in
while keeping historical read data intact; deleting (or deactivating)
runs **R5** dependency checks across Org Users, Framework Assignments,
Deployment Frameworks, and Collected Evidences (`409 Conflict`) before
Confirm Delete Modal.

---

## 2. Official Framework Setup & Approval (Global Expert)

### STORY 2.1 --- Prepare & Upload New Official Framework (Metadata & Source Documents)

**Common Checks Required First:** Pass **R1** (Version `CODE:YEAR` rule,
Framework Name), **R2** (Global Expert with approved active Category
Access), and **R3** (File checks, 0-byte & MIME checks, SHA-256
duplicate block).

#### User Story

As a Global Expert, I want to upload official framework source documents
with valid version metadata under my approved categories, so that AI
extraction runs only on clean, authorized frameworks.

#### Description

```gherkin
Feature: Upload a new official framework
  As a Global Expert
  I want to enter valid framework metadata and upload supported source documents into an approved active category
  So that the framework enters draft review safely without duplicate versions or invalid files

  Scenario: Upload a valid official framework
    Given a Global Expert holds approved access to an active Framework Category
    When they enter framework name, description, type (industry or custom), version matching `<CODE>:<YEAR>`, and valid files
    Then the framework saves in draft status with SHA-256 file hashes and starts AI extraction
```

#### Acceptance Criteria

AC-01: Category selection lists only **active categories** where the
Global Expert holds **approved access**; uploading to an unapproved or
inactive category is denied on the server.

AC-02: Version validation (**R1**) enforces the selected category code
prefix (`<CODE>:`) plus a valid 4-digit year (`19xx`/`20xx`/`21xx`),
requires a valid non-blank Framework Name (`R1`), and rejects duplicate
framework versions (`409 Conflict`) on both UI and server.

AC-03: At least 1 valid file is required; all uploaded files pass **R3**
(allowed format, aligned size limit, non-empty `> 0` bytes, valid
content/MIME, scrollable upload list, and SHA-256 duplicate check). Any
file or version failure cleans up partial disk files immediately.

AC-04: Only authorized **Global Experts** can upload frameworks via UI
or server APIs (`403` for other roles); Edit Framework locks the
Category field once created while keeping Type, Year, and Name editable
only while in Draft.

---

### STORY 2.2 --- Update Source Documents in an Unapproved Framework Draft

**Common Checks Required First:** Pass **R2** (Authorized Global
Expert + Framework still Draft/Unapproved), **R3** (File checks +
Duplicate SHA-256 block), and **R4** (Reset outdated merge when files
change).

#### User Story

As a Global Expert, I want to add or remove documents inside an
unapproved framework draft while keeping merges accurate, so that
updated documents trigger fresh extraction and re-merging.

#### Description

```gherkin
Feature: Update draft framework source documents
  As a Global Expert
  I want to add or remove source documents only while a framework is unapproved
  So that draft corrections update cleanly without breaking already-approved frameworks

  Scenario: Add or remove documents in an unapproved draft
    Given a framework is still in draft or returned status (not approved)
    When the authorized Global Expert uploads new unique documents or deletes an old document while keeping at least 1 active file
    Then new files run extraction, old merge results are cleared if active file hashes change, and approved frameworks remain locked
```

#### Acceptance Criteria

AC-01: Once a framework is **Approved**, adding, updating, or deleting
documents, editing metadata, or rejecting that version is blocked
permanently; a framework cannot be rejected twice.

AC-02: Uploading a file whose SHA-256 hash already exists in that
framework or version is rejected, and an inactive category blocks draft
updates or extractions.

AC-03: Updating or deleting files in a draft rejects malformed update
payloads, unknown document IDs, or removing all existing files without
uploading at least 1 replacement file (partial uploaded files clean up
on DB error).

AC-04: Updating a returned or rejected draft resets its review state
cleanly back to draft, and any file addition or removal marks outdated
merged controls for re-extraction and re-merge (**R4**) before
finalization.

---

### STORY 2.3 --- Extract Documents, Merge Extracted Controls & Review / Correct Merged Content

**Common Checks Required First:** Pass **R1**, **R2**, **R4** (All
active documents extracted cleanly before Merge), **R9**
(Section/Control/Weightage edit rules), and **R10** (Peer review lock,
approve & mandatory return/reject comments).

#### User Story

As a Global Expert, I want extracted framework controls merged safely
from all completed source documents and editable before approval, so
that every control, deployment point, and weightage is accurate.

#### Description

```gherkin
Feature: Extract, merge, edit, and peer-review official framework controls
  As a Global Expert
  I want all active documents extracted and merged cleanly with full edit and peer-review support
  So that the official framework has accurate sections, controls, deployment points, and weightages before finalization

  Scenario: Extract complete controls, sub-controls, and merge active files safely
    Given every active document in the framework has readable content (including scanned PDFs using 300-DPI OCR below 20 lines)
    When AI extraction and Merge Controls run
    Then long files extract without dropping middle sections or pulling in Table-of-Contents text, preserving nested sub-controls, weightages, remarks, and non-empty deployment points
    And merge waits for all active files cleanly (reusing verified merges when file hashes match) and adds new controls without losing earlier ones

  Scenario: Edit sections, controls, weightages, and run peer review
    Given merged controls exist and the framework is not yet approved
    When the uploader edits sections, controls, sub-controls, deployment points, or weightages (1–10), or requests peer review from another active Global Expert
    Then changes save cleanly (for both Official and Custom categories), original files/extractions/edits stay in history, and the reviewer can approve, return, or reject with mandatory comments
```

#### Acceptance Criteria

AC-01: Extraction reads standard files and scanned PDFs (switching to
300-DPI OCR below 20 lines), skips Table-of-Contents / objective-only
noise, preserves multi-level sub-controls, and guarantees non-empty
Deployment Points (**R4**).

AC-02: Merge is blocked (**R4**) if zero active documents exist, if any
document is Missing, Pending, Processing, or Failed, or if
extraction/merge produces **0 controls** (marked Failed with retry,
never Completed).

AC-03: Merging multiple documents combines controls cleanly across files
--- keeping earlier controls and existing Deployment Points intact,
removing incoming duplicates, storing source traceability, and reusing
prior verified merges when document hashes match.

AC-04: Adding or editing sections and controls follows **R9**: requires
non-empty name/description, valid section or unique new section, valid
weightage (`1–10`, no booleans), blocks dropping merged controls to `0`,
and locks edits once Approved. Custom categories follow these exact same
rules as Official frameworks.

AC-05: Peer review follows **R10**: only the uploader can request review
from an active Global Expert, and duplicate review requests are blocked.

AC-06: Rejecting or returning an official framework is reachable from
Framework Detail UI, strictly requires written comments (never
optional), and unlocks the draft for fixes while keeping full history.

---

### STORY 2.4 --- Finalize & Approve Official Framework Version

**Common Checks Required First:** Pass **R1** (Weightage `1–10`), **R2**
(Authorized Global Expert + Active Category), **R4** (All extractions +
Merge completed), and **R5** (Protect approved framework from unsafe
deletion).

#### User Story

As a Global Expert, I want to finalize and approve a reviewed official
framework version only after all completeness checks pass, so that Super
Admin receives a locked, reliable baseline for customer organizations.

#### Description

```gherkin
Feature: Finalize and approve an official framework version
  As a Global Expert
  I want strict readiness gates checked before finalizing an official framework
  So that only complete, extracted, merged, and weighted frameworks become available for organizations

  Scenario: Approve and finalize a complete framework
    Given the framework has at least 1 document, all active document extractions are Completed, controls are merged (> 0 controls), and every control has weightage 1–10
    When the authorized Global Expert approves/finalizes the version
    Then the framework marks Approved, locks permanently against edits, allows official PDF export, and appears in Super Admin's assignable list
```

#### Acceptance Criteria

AC-01: Approval fails cleanly if zero source documents exist or if any
active document extraction is incomplete or failed.

AC-02: Approval fails cleanly if controls are not merged yet or if
merged controls total `0` (report downloads also stay disabled cleanly
at `0` controls).

AC-03: Approval fails cleanly if any control lacks valid numeric
weightage between **1 and 10** (rejecting 0, negative values, values
over 10, or booleans), or if the framework's category is inactive or
unapproved for that expert.

AC-04: Once approved, repeating approval is blocked, all edits and file
changes lock permanently, deleting an official framework blocks if
linked assignments exist (`409 Conflict`), and Global Experts cannot
delete approved frameworks (**R5**).

---

## 3. Organization Setup, Role Ownership & License Lifecycle

### STORY 3.1 --- Create Organization Users & Enforce Role, Specialist & Single-Admin Rules

**Common Checks Required First:** Pass **R1** (Name, Designation max 15,
Email, Phone vs Secondary Phone, Role), **R2** (Super Admin / Org Admin
only + Tenant Separation + **1 Org Admin per Org**), and **R5** (Safe
Delete & Deactivate + **Framework Specialist Lock**).

#### User Story

As a Super Admin or Org Admin, I want to create and manage organization
users cleanly while enforcing role boundaries, single Org Admin rules,
and safe reassignment before removing assigned specialists, so that each
customer organization maintains secure team ownership.

#### Description

```gherkin
Feature: Organization user creation and role governance
  As a Super Admin or Org Admin
  I want to create and manage organization users under strict contact, single-admin, and specialist-protection checks
  So that unauthorized role promotion, duplicate Org Admins, and accidental removal of assigned specialists never occur

  Scenario: Create an organization user
    Given a Super Admin selects an active organization (or an Org Admin acts inside their own organization)
    When they submit valid Name, Designation, Email, distinct Primary/Secondary Phones, and an allowed Org role (Auditor, Expert, IT Admin, Framework Specialist, or Org Admin by Super Admin)
    Then the user saves inside that organization with temporary-password first-login setup

  Scenario: Block duplicate Org Admin, invalid phones, or assigned Specialist changes
    Given an organization already has 1 Org Admin, phones match, or an Org Framework Specialist holds active assignments
    When someone tries to add another Org Admin, submit matching phones, or change role/deactivate/delete that Specialist
    Then the system blocks the action (409) and lists the active blocking assignments
```

#### Acceptance Criteria

AC-01: **R1** checks Name (3--30 non-space characters), optional
Designation (max 15 characters), valid Email, Primary Phone (required on
creation), distinct Secondary Phone, and valid Role across both UI and
server.

AC-02: Super Admin creating an organization user must choose a valid,
existing, active Organization; only Super Admin and Org Admin can manage
users (`403` for all other roles), Org Admins see and update users
**only inside their own organization**, and notifications fire properly
regardless of whether Super Admin or Org Admin edits the user.

AC-03: Creating or updating a user to `Org Admin` fails (`409 Conflict`)
if that organization already has an `Org Admin`.

AC-04: Org Admins cannot change their own role or active status, delete
their own account, change another admin's role, or create/promote
restricted platform roles.

AC-05: If an **Org Framework Specialist** holds active framework
assignments, changing their role, deactivating them, or deleting them is
blocked (`409 Conflict`) showing those active assignments until
reassigned (**R5**).

AC-06: Deleting or deactivating any `Org Auditor`, `Org Expert`,
`Org IT Admin`, or `Org Framework Specialist` checks **R5** dependencies
across uploaded work, active assignments, and pending reviews before
opening Confirm Delete Modal.

---

### STORY 3.2 --- Assign Approved Frameworks to an Organization With Subscription Dates

**Common Checks Required First:** Pass **R1** (Editable Start & End
subscription dates with End \> Start and End \> Now), **R2** (Super
Admin only + Active Org + Active Category + Approved Finalized
Framework), and **R5** (Must revoke before delete; dependency block if
deployment exists).

#### User Story

As a Super Admin, I want to assign approved, merged official frameworks
to active organizations with valid start and end dates, so that
customers begin their compliance journey only on finalized baselines
within valid license periods.

#### Description

```gherkin
Feature: Assign approved framework with subscription period
  As a Super Admin
  I want to assign approved official frameworks to active organizations with custom start and end dates
  So that organizations work only on approved baselines during active or scheduled subscription terms

  Scenario: Assign finalized framework with subscription dates
    Given an active Organization and one or more Approved, Merged Official Frameworks (> 0 controls) in active categories
    When the Super Admin enters valid Start and End dates (End > Start and End > Now) and assigns them
    Then organization assignments save (Active if started, Scheduled if Start Date is in future) and Org Admin receives a notification and Inbox task for each new assignment

  Scenario: Reject invalid framework, inactive org, duplicate active assignment, or bad dates
    Given a framework is unapproved or unmerged, has 0 controls, is already actively assigned, org/category is inactive, or dates are invalid
    When assignment is submitted
    Then the server rejects the request cleanly without partial skips and cleans up old memberships if re-assigning a revoked assignment
```

#### Acceptance Criteria

AC-01: Only **Super Admin** can assign or revoke organization framework
subscriptions (`403` for Org Admins and all other roles); target
organization must exist and be active.

AC-02: Unapproved frameworks, frameworks without completed merges or
with `0` controls, inactive categories, inactive organizations, empty
selections, and already actively assigned versions are rejected cleanly
(blocking partial silent skips in multi-framework batches). Creating
multiple assignments triggers Inbox tasks and notifications for every
newly assigned framework.

AC-03: Both Subscription Start Date and End Date are selectable on the
screen (not locked to "now" only) and checked on the server: future
Start Dates place the assignment in `Scheduled` state until the start
time arrives, while End Date must be strictly after Start Date and
strictly in the future.

AC-04: Re-assigning a previously **revoked** assignment cleanly closes
old active memberships and starts fresh without leftover Inbox tasks;
revoking updates subscription status cleanly without leaving active
tasks behind.

AC-05: Active assignments cannot be deleted directly (`409` --- must
Revoke first), and deleting a revoked assignment blocks if linked
Deployment Frameworks exist (**R5**).

---

### STORY 3.3 --- Assign & Reassign Primary Role Owners per Framework Assignment (End-to-End Handoff)

**Common Checks Required First:** Pass **R1** (Reason max 500
characters, no `aaa` when updating roles) and **R2** (Org Admin only +
Active users with matching role inside same Organization + Active
unrevoked Assignment).

#### User Story

As an Org Admin, I want to assign and update the 4 primary workflow
owners (`Org Auditor`, `Org Expert`, `Org IT Admin`, and
`Org Framework Specialist`) on each framework assignment, so that work
flows smoothly from control assessment through Evidence Collector and
Compliance verification.

#### Description

```gherkin
Feature: Assign primary workflow owners and run sequential role handoffs
  As an Org Admin
  I want to assign one active primary Auditor, Org Expert, Org IT Admin, and Framework Specialist per framework assignment
  So that every workflow stage runs in sequence with clear ownership history

  Scenario: Assign all 4 primary owners and hand off work sequentially
    Given an active framework assignment inside an organization
    When the Org Admin assigns an active same-organization Org Auditor, Org Expert, Org IT Admin, and Org Framework Specialist
    Then each role saves at most 1 active primary owner, logs Assignment History, creates relevant Inbox tasks, and drives the 5-step handoff:
      1. Primary Org Auditor assesses controls & submits deployment package
      2. Primary Org Expert reviews & approves the deployment package
      3. Org Admin deploys the approved package LIVE
      4. Primary Org IT Admin completes Evidence Collector setup & agent sync
      5. Primary Org Framework Specialist runs/reviews compliance & verifies Dashboard results

  Scenario: Reassign a primary owner mid-workflow without losing work
    Given an assignment is already in progress (including pending Expert approval or after finalization)
    When the Org Admin replaces Primary Auditor, Expert, IT Admin, or Framework Specialist with an optional R1-valid reason
    Then previous edits and packages stay intact, only non-finalized assessments create new assessment tasks for a replaced Auditor, and the old owner loses active access immediately
```

#### Acceptance Criteria

AC-01: Only the organization's **Org Admin** can assign or replace
primary roles on its framework assignments; inactive users, wrong roles,
or users from another organization are rejected (`400`/`403`).

AC-02: Each assignment holds **at most 1 active primary owner** per role
(Auditor, Org Expert, Org IT Admin, Framework Specialist), shown
separately in Assignment Details.

AC-03: Primary Auditor and Primary Expert cannot be cleared to empty
once assigned, while optional unassign for IT Admin or Specialist
records clearly in history.

AC-04: Replacing Primary Org Expert while approval is pending transfers
that pending approval cleanly to the new Expert without losing control
edits; replacing Primary Auditor creates assessment tasks **only when
the baseline is not yet finalized**.

AC-05: Assignment History logs every role assignment, reassignment,
unassignment, and subscription renewal with previous owner, new owner,
Org Admin actor, validated reason (max 500 chars, no `aaa`), and
timestamp (readable by authorized org roles including assigned IT
Admin/Specialist and Super Admin).

AC-06: When any required primary owner across steps `1 -> 5` is missing,
Framework Tracking highlights the missing role and waits until an active
owner is assigned.

---

### STORY 3.4 --- Manage Organization License Lifecycle (Scheduled, Active, Expired, Renew & Revoke/Deactivate)

**Common Checks Required First:** Pass **R1** (Valid future End Date +
optional/required reason max 500 chars) and **R2** (Super Admin
lifecycle control + cross-service read-only lock when non-active).

#### User Story

As a Super Admin and organization user, I want framework licenses to
enforce exact subscription states (`Scheduled`, `Active`, `Expired`,
`Incomplete`, `Revoked`, `Deactivated`) and support renewal without
losing work, so that non-active licenses lock changes everywhere while
keeping history safe.

#### Description

```gherkin
Feature: Organization framework license lifecycle and renewal
  As a Super Admin and organization compliance team
  I want subscription dates and manual deactivations enforced across both UI and all backend services with safe renewal
  So that expired, scheduled, incomplete, revoked, or deactivated frameworks become read-only while historical records remain viewable

  Scenario: Track subscription states, expiry warnings, and auto-lock writes while keeping read access
    Given a framework assignment has subscription start and end dates
    When time approaches end date (30, 14, 7, 1 days), reaches start date (Active), or passes end date (Expired)
    Then Super Admin and Org Admin see countdown badges and non-duplicate expiry alerts, and any non-active state locks all edits, uploads, AI jobs, and collector runs across UI and server
    But authorized users still view historical reports, daily compliance snapshots, and audit logs

  Scenario: Renew an active, expiring, or expired subscription (and block renewing revoked ones)
    Given a framework assignment is Active, Expiring Soon, or Expired (and NOT Revoked)
    When the Super Admin opens Renew Subscription (available from table actions & assignment details), picks a future End Date (> Now), and optionally enters a reason
    Then the license activates immediately, logs the renewal in Subscription History, and resumes all workflow actions with zero data loss

  Scenario: Manually deactivate and explicitly reactivate a license
    Given an organization holds an Active or Expired license
    When the Super Admin deactivates it with a mandatory reason
    Then status immediately becomes Deactivated (distinct from Expired), stops operational changes and automated Evidence Collector / Daily Snapshot feeds, and stays locked until Super Admin explicitly reactivates it with a future End Date and reason
```

#### Acceptance Criteria

AC-01: Every backend service and UI page computes effective license
status uniformly: `Revoked`, `Incomplete` (missing start or end date),
`Scheduled` (before start time), `Expired` (at or after end time), and
`Active` (within `[Start, End)`), with `Deactivated` supported for
manual suspension.

AC-02: Subscription filters support all states (`active`, `expired`,
`scheduled`, `revoked`, `incomplete`, `deactivated`) across dashboards
and Framework Tracking, rejecting invalid filter strings (`400`).

AC-03: Renew Subscription is available for `Active`, `Expiring Soon`,
and `Expired` assignments; non-Super Admins are denied (`403`), and
renewing a **Revoked** assignment fails (`409` --- must re-assign).

AC-04: Renewal rejects missing dates, End Date \<= Start Date, End Date
\<= Now, or invalid reason text (`aaa` or \> 500 chars); Submit stays
disabled until dates pass.

AC-05: Whenever status is `Expired`, `Scheduled`, `Incomplete`,
`Revoked`, or `Deactivated`, UI warning banners and disabled action
controls lock edits uniformly across Assignments, Deployment Packages,
Analysis, and Evidence Collector, and all backend write/AI/collector
endpoints return read-only errors (`403`/`409`) while keeping past
compliance reports, daily snapshots, and audit logs viewable.

AC-06: Every activation, expiry, renewal, deactivation, reactivation,
and revocation appends one immutable entry (`actor`, `action`,
`previous -> new status`, dates, `reason`, timestamp) in Subscription
History.

AC-07: Approaching end dates (`30`, `14`, `7`, `1` day thresholds)
display countdown badges on Super Admin / Org Admin dashboards and send
non-duplicate expiry warnings.

AC-08: Manual Deactivate (with mandatory reason) clearly shows
`Deactivated` separately from `Expired`, pauses automated
collector/snapshot runs, and blocks access until Super Admin explicitly
reactivates with a valid future end date and reason _(target expiry
email worker & Deactivate toggle tracked in Section 9)_.

---

## 4. Framework Assessment & Finalization

### STORY 4.1 --- Assess Control Applicability, Manage Custom Controls & Finalize Organization Baseline

**Common Checks Required First:** Pass **R1** (Text, Remarks, Weightage
1--10), **R2** (Primary Org Auditor / Org Expert + Active
Unrevoked/Unexpired Assignment), **R9** (Custom vs Standard controls &
Weightage 1--10), and **R10** (Conditional Org Expert approval +
comments).

#### User Story

As a Primary Org Auditor (and Primary Org Expert when required), I want
to mark controls Applicable or Not Applicable with remarks, add custom
controls, set weightages (1--10), and finalize our baseline, so that
deployment packages are checked only against the controls that apply to
our organization.

#### Description

```gherkin
Feature: Assess framework controls and finalize organization baseline
  As a Primary Org Auditor and Primary Org Expert
  I want to tailor assigned framework controls, verify weightages, and freeze the approved organization baseline
  So that deployment packages measure compliance only against agreed applicable controls

  Scenario: Tailor controls and submit or finalize baseline
    Given an active, unfinalized framework assignment under an active license
    When the Primary Org Auditor marks controls Applicable or Not Applicable (keeping >= 1 Applicable), records optional/required remarks, edits Custom Controls, sets weightages (1–10), and submits Finalize
    Then if Expert approval is required -> it enters Pending Expert Approval for the assigned Org Expert to approve or return with remarks; if not required -> the Org Auditor finalizes directly

  Scenario: Block Standard control edits, NA weightages, 0 applicable controls, and post-finalization edits
    Given a control is Standard, marked Not Applicable, the last Applicable control, or the assignment is Finalized or non-active
    When a user tries to edit/delete Standard controls, drop the last Applicable control, edit weightage on an NA control, or change a finalized baseline
    Then the system blocks the action cleanly and preserves the frozen baseline
```

#### Acceptance Criteria

AC-01: Only the active **Primary Org Auditor** (verified consistently
across assignment ownership records) --- and **Primary Org Expert**
during approval --- can edit controls, and all edits/finalization lock
whenever the license is not Active (`Scheduled`, `Incomplete`,
`Expired`, `Revoked`, `Deactivated`).

AC-02: Marking controls or deleting custom controls requires at least
**1 control** to remain Applicable at all times (enforced on both screen
and server).

AC-03: **Standard framework controls cannot be edited or deleted** on
either screen or server; only organization-created **Custom Controls**
can be added, edited, and deleted cleanly while editable (requiring
non-empty name/description and **R1** checks on both Add and Edit).

AC-04: Weightage changes (`1–10`, numeric, no booleans) are checked on
both UI and server and work **only on Applicable controls** (blocked on
Not Applicable controls); Finalization checks valid weightages (`1–10`)
across **Applicable controls only** (and re-checks after any Expert
edits before final approval).

AC-05: Control applicability remarks follow **R1** text rules (blocking
`aaa` and supporting configurable required justification per `FR-031`);
if an Org Expert returns or requests changes on assessment (**R10** /
Story 8.2), the system clearly identifies affected controls and returns
the assessment to the Org Auditor for fixes before resubmitting.

AC-06: Once Finalized by the Primary Org Expert (when required) or
Primary Org Auditor, the baseline freezes permanently against edits,
repeats are blocked, and the framework unlocks for Deployment Package
uploads.

---

## 5. Deployment Framework Package & LIVE Deployment

### STORY 5.1 --- Upload Deployment Documents, Run AI Comparison/Gap Analysis & Create Minor/Major Patches

**Common Checks Required First:** Pass **R1** (Text, Section Name),
**R2** (Primary Org Auditor + Active Finalized License), **R3**
(Document uploads + scrollable list), **R4** (Extraction & Merge before
Review), **R7** (Minor/Major Patch rules), **R9** (Section/Control
edits), and **R10** (Submit lock).

#### User Story

As a Primary Org Auditor, I want to upload deployment documents against
a finalized framework, run AI extraction, merge, baseline comparison,
and gap analysis, create Minor or Major patches with full history,
refine draft controls, and submit for Org Expert review, so that
verified packages are ready for approval.

#### Description

```gherkin
Feature: Prepare deployment package, run AI comparison & gap analysis, create patches, and submit for review
  As a Primary Org Auditor
  I want to upload deployment documents, create Minor or Major versions, run extraction, merge, comparison, and gap analysis, and request review
  So that iterative or replacement packages stay accurate, isolated, and properly verified

  Scenario: Upload package, extract, merge, and run Comparison + Gap Analysis
    Given a finalized assigned framework under an active license has no conflicting version
    When the Primary Org Auditor uploads valid deployment documents
    Then AI extracts documents (preserving explicit DP lists and reusing verified extractions), merges files cleanly without sharing across organizations, compares Applicable baseline controls (ID + >= 50% semantic match), and scores Applicable Deployment Points (>= 75% Implemented, >= 50% Partially Implemented, 40.01–49.99% Not Implemented, <= 40% Not Assessed)

  Scenario: Create Minor or Major patches, edit controls in draft, and lock on Request Review
    Given an unlocked Draft or Returned package
    When the Org Auditor creates a Minor patch (with real changes) or Major patch (>= 1 replacement doc), edits draft controls/sections, and clicks Request Review after Merge, Comparison, and Gap Analysis all finish
    Then edits lock against changes, an active Org Expert (or chosen Delegate) is assigned and notified, and prior package history stays preserved
```

#### Acceptance Criteria

AC-01: Upload options list only finalized frameworks actively assigned
to the organization; unfinalized, inactive-license, duplicate-version,
or non-Org-Auditor callers are rejected (`403`/`409`).

AC-02: Uploaded deployment files pass **R3** (0-byte block, valid
content/extension, max size, batch cleanup on failure, scrollable list)
and **R4** (preserving explicit Deployment Points cleanly, failed-file
Retry without dropping completed files, and keeping replaced/excluded
files in history).

AC-03: Package merge combines active documents cleanly (isolated per
organization and framework so shared file hashes never leak edits across
tenants), deduplicates controls/points, and resets outdated Comparison
AND Gap Analysis outputs whenever files or draft controls change.

AC-04: **AI Framework Comparison** checks user permission and valid
24-character IDs, compares **only Applicable baseline controls**
(including sub-controls), and keeps Not Applicable controls separate.

AC-05: Comparison pairs exact Control IDs first, requires **`>= 50%`**
semantic similarity otherwise (with text fallback), blocks concurrent
duplicate runs, and marks missing inputs as `Failed`.

AC-06: **Deployment Point Gap Analysis** scores each Applicable point
using meaning + context matching (keeping the higher score, with safe
fallback) across 4 bands: `Implemented` (`>= 75%`),
`Partially Implemented` (`>= 50%`), `Not Implemented` (`40.01%–49.99%`),
and `Not Assessed` (`<= 40%`).

AC-07: Items `<= 40%` or unmatched force an empty matched point, `0.0%`
similarity, and full gap (`1.0`); duplicate concurrent gap runs are
blocked.

AC-08: Gap threshold settings require admin permission, enforce
`0 <= min < partial < implemented <= 100`, save without collisions, and
support Reset to Defaults.

AC-09: **Minor Patch (`X.Y.Z`)** carries forward unchanged active docs
alongside added/replaced/removed files, rolls minor numbers cleanly at
`patch >= 9` (`1.0.9 -> 1.1.0`), blocks empty/no-change submits, unknown
file IDs, or creating patches when locked or approved, notifies Org
Admin, and reruns extraction/merge/comparison/gap on the combined set.

AC-10: **Major Patch (`X.0.0`)** requires at least 1 replacement
document (`>= 1` file, no empty 0-doc Major patch), excludes prior
documents from scope so old controls never leak, blocks duplicate
filenames, clears modal state cleanly on close, and keeps old package
versions and analysis outputs in history.

AC-11: **Request Review** works only after **Merge, AI Comparison, AND
Gap Analysis are ALL finished**, blocks duplicate requests, locks
package edits/patches, and notifies the active Org Expert (or chosen
Delegate).

AC-12: Deleting a Deployment Framework obeys **R5** and blocks removal
while any package is LIVE or locked for review.

---

### STORY 5.2 --- Review, Add Remarks & Approve or Return Deployment Packages (Plus Package Delete Guard)

**Common Checks Required First:** Pass **R1** (Comments max 500 chars,
no `aaa`), **R2** (Assigned Primary Org Expert + Active License +
Requested state), **R5** (Cannot delete locked or sole package), and
**R10** (Review lock + mandatory Return comments).

#### User Story

As a Primary Org Expert, I want to review submitted packages, inspect
completed comparison and gap results, add remarks, and approve or return
packages with clear comments, so that weak packages are fixed before
going LIVE.

#### Description

```gherkin
Feature: Deployment package review and decision
  As a Primary Org Expert
  I want to inspect submitted deployment packages, add control/gap remarks, and approve or return with mandatory comments
  So that only verified packages can be deployed LIVE

  Scenario: Approve or return a submitted deployment package
    Given a package is submitted for review to the assigned active Org Expert under an active license
    When the Expert reviews completed comparison/gap items, optionally adds R1-valid remarks, and chooses Approve or Return
    Then Approve marks the package Approved and notifies Org Admin for LIVE deployment; Return requires written comments and unlocks a new patch cycle

  Scenario: Lock decided reviews and protect packages from unsafe deletion
    Given a package review decision was already submitted, or a package is locked for review, or it is the only package left
    When someone tries to review again or delete that package
    Then re-review fails cleanly and deletion is blocked (R5)
```

#### Acceptance Criteria

AC-01: Only the active assigned **Org Expert** (or selected Delegate
Expert) for that organization can add comparison/gap remarks (only once
Comparison / Gap Analysis is completed and target alignment exists) or
decide a review (`403` for other roles or organizations).

AC-02: Allowed review actions are `approve` and `return` only;
**Returning a package requires non-empty comments** (max 500 characters,
no `aaa` on both UI and server), and optional approval comments follow
the same text rules.

AC-03: Once a review decision (`approved` or `returned`) is recorded,
the package cannot be edited or reviewed again; returned packages
require creating a new Minor or Major patch before resubmitting.

AC-04: Package deletion obeys **R5**: cannot delete a package locked for
review and cannot delete the only remaining package in a Deployment
Framework (`409 Conflict` / delete parent Deployment Framework instead).

AC-05: Once the Org Expert approves a deployment package, the
**Organization Admin** receives a notification that the package is ready
for LIVE deployment (`SRS 14.1`).

---

### STORY 5.3 --- Deploy an Approved Package LIVE

**Common Checks Required First:** Pass **R2** (Org Admin role + Active
Finalized License + Approved Package + Not Already LIVE).

#### User Story

As an Org Admin, I want to deploy an Expert-approved deployment package
LIVE, so that it becomes our active compliance baseline and kicks off
Evidence Collector setup for the IT Admin and Framework Specialist.

#### Description

```gherkin
Feature: Deploy approved package LIVE
  As an Org Admin
  I want to promote an Expert-approved deployment package to LIVE status
  So that Evidence Collector monitoring and compliance checks run against the approved baseline

  Scenario: Deploy approved package LIVE
    Given a package is Approved and the organization framework license is Active and Finalized
    When the Org Admin confirms LIVE deployment (seeing a warning if another LIVE version will be superseded)
    Then the package becomes LIVE, the previous LIVE version steps down cleanly, merged Deployment Points mark Approved, and Inbox tasks + notifications trigger for active Org IT Admin and Framework Specialist owners

  Scenario: Block deploying unapproved, already-LIVE, or inactive-license packages
    Given a package is Draft, Requested, Returned, or already LIVE, or the license is Scheduled, Expired, Incomplete, Revoked, or Deactivated
    When deployment is attempted
    Then the server denies deployment cleanly and leaves the prior state untouched
```

#### Acceptance Criteria

AC-01: Deploying a package LIVE requires an **Org Admin** of that
organization (**R2**) under an active, finalized, unrevoked, unexpired
assignment; non-Org Admins (`Section 9` message alignment) and invalid
license states are denied (`403`/`409`).

AC-02: Only existing packages with `Approved` review status and non-LIVE
state can deploy LIVE; Draft, Requested, Returned, or already-LIVE
packages are rejected cleanly.

AC-03: If another package version is currently LIVE on that framework,
the UI confirmation dialog warns the Org Admin beforehand and the server
supersedes the older LIVE package automatically so **only 1 LIVE package
runs at a time**, updating current package version cleanly.

AC-04: Deploying LIVE marks all merged Deployment Points in that package
as Approved and logs the LIVE milestone in Framework Tracking.

AC-05: Deploying LIVE cancels stale open Evidence Collector setup tasks
from superseded versions, creates actionable Inbox tasks + alerts for
active **Primary Org IT Admin** and **Primary Org Framework Specialist**
assignees (when setup is incomplete), and notifies Org Admin, Org
Auditor, and Org Expert.

AC-06: If LIVE deployment fails at any point, the prior LIVE package
status remains unchanged with zero half-created tasks or notifications.

---

## 6. Evidence Collector Setup, Agent Management & Monitoring

### STORY 6.1 --- Configure Evidence Sources, Multi-System Paths, Scheduler & Change-Triggered Feeds

**Common Checks Required First:** Pass **R1** (Evidence Paths +
Scheduler Start/End Date-Time order & interval/daily bounds) and **R2**
(Primary Org IT Admin / Primary Org Framework Specialist write access;
**Org Admin strictly read-only**; Active LIVE framework & Active
License).

#### User Story

As a Primary Org IT Admin (or Primary Org Framework Specialist), I want
to configure per-system evidence sources and paths, manage scheduled
collection, and handle automatic fresh evidence feeds when
infrastructure changes, so that each system's evidence stays current and
organized.

#### Description

```gherkin
Feature: Evidence Collector source configuration, scheduler, and change-triggered feeds
  As an assigned Org IT Admin or Org Framework Specialist
  I want to set up multiple systems/servers with validated paths, inline format examples, and isolated scheduled/triggered collection
  So that each framework's evidence stays organized by system and updates reliably on infrastructure changes

  Scenario: Configure multiple system sources and validate paths
    Given a deployment framework has a LIVE package, active license, and assigned Primary Org IT Admin / Framework Specialist
    When they configure single or selected bulk deployment-point paths for Local, AWS S3, Server (SSH/SFTP), WinRM, or GitLab sources
    Then inline examples guide every source format, AWS checks valid 12-digit bucket owner ID, and evidence files store separately per system without filename overwrites

  Scenario: Enforce role scoping, scheduler controls, and change-triggered feeds
    Given Org Admin opens Evidence Collector OR connected infrastructure updates files/hosts
    When Org Admin browses -> all actions stay read-only; when IT Admin runs Scheduler or an infrastructure change fires under an active LIVE license
    Then isolated per-tenant schedules validate date-times, debounce duplicate triggers, ignore temp/lock files, handle extraction HTTP errors cleanly, and alert Org Admin once setup completes
```

#### Acceptance Criteria

AC-01: Org IT Admin and Org Framework Specialist view and configure
**only** LIVE frameworks where they hold active ownership; **Org Admin
is strictly read-only** on both UI and server.

AC-02: Stopping the scheduler asks confirmation first, and live log
streams plus file/report endpoints isolate access strictly by role and
organization.

AC-03: Multiple source systems (`Local`, `AWS S3`,
`Server / SSH / SFTP`, `WinRM`, `GitLab`) work concurrently for single
or selected bulk deployment points with inline path examples per source
type and optional **12-digit AWS Expected Bucket Owner** validation;
collected documents keep distinct per-system folders and origin tags.

AC-04: **Path & Collector Format Validation (R1):**

- **AWS S3:** Accepts valid S3 URI (`s3://bucket/folder`),
  bucket/path, or HTTPS S3 URL, ignores folder-marker keys ending in
  `/`, and validates optional 12-digit account ID.
- **Local / Servers:** Accepts Windows (`C:\...`), UNC
  (`\server\share`), Unix (`/var/...`), Home (`~/...`), `ssh://`,
  `sftp://`, or SCP (`user@host:/path`); blocks illegal characters
  (`[*?"<>|]`) and `aaa`.

AC-05: Setup configurations save both section-level and point-level
sources, and block changes (`409`) without an active LIVE license.

AC-06: Scheduler validates Interval (`>= 1` min) or Daily (`0–23` hr,
`0–59` min), requires both Start and End dates with strict `End > Start`
and `End > Now`, and runs schedules isolated per organization.

AC-07: When files or connected infrastructure change under an active
LIVE license, Evidence Collector debounces duplicates, ignores
temporary/lock files (`~$*`, `*.tmp`, `.DS_Store`), and triggers
evaluation for that framework only.

AC-08: Failed extraction responses or unreachable hosts log clear errors
and retry cleanly without corrupting prior valid evidence.

AC-09: Reassigning or revoking Org IT Admin stops the old assignee from
receiving new tasks/access immediately while background system
collectors continue permitted processing without opening unassigned user
access.

AC-10: Framework Tracking records non-duplicate setup milestones
(`Not Started`, `In Progress`, `Ready/Running`, `Blocked`) and marks
related Inbox tasks complete across all linked LIVE frameworks once
setup checks pass.

AC-11: When the **Org IT Admin** completes the Evidence Collector setup
process, the **Organization Admin** receives a notification that setup
is complete (`SRS 14.8`).

---

### STORY 6.2 --- Send Agent Setup Emails (Single / Bulk / CSV), Register Devices & Monitor Agent States

**Common Checks Required First:** Pass **R1** (Name, Email, 24-char
Framework selection), **R2** (Primary Org IT Admin / Primary Org
Framework Specialist + Active LIVE framework), and **R8** (Bulk
CSV/XLS/XLSX spreadsheet rules).

#### User Story

As a Primary Org IT Admin (or Primary Org Framework Specialist), I want
to send endpoint agent setup emails individually or via validated
CSV/Excel sheets, register connected devices to their exact framework,
and monitor real-time agent status, so that broken invites or offline
endpoints are spotted immediately.

#### Description

```gherkin
Feature: Deployment Agent invitations, registration, and live monitoring
  As an assigned Org IT Admin or Org Framework Specialist
  I want to invite endpoints (single or bulk CSV/Excel), track exact per-recipient status, register devices safely, and monitor connection states
  So that every server reports cleanly and setup problems surface right away

  Scenario: Send individual or CSV/Excel bulk agent invitations safely
    Given an assigned LIVE framework under an active license is selected
    When the IT Admin sends a single invitation or uploads a valid CSV/Excel sheet
    Then valid rows send setup instructions (showing exact Sent or Failed status per recipient without stopping on single failures) and invalid rows report exact row numbers before sending

  Scenario: Register connected agents and monitor states
    Given an endpoint runs the agent installer and reports security status with a valid enrollment token
    When the agent connects and submits status data
    Then the system verifies the enrollment token, maps it to the target LIVE framework and free deployment point slot, converts security/software/SLA checks into a PDF for AI evaluation, and shows live agent connection and collection states
```

#### Acceptance Criteria

AC-01: Inviting an agent (single or bulk) requires selecting an active
assigned LIVE framework on both UI and server (`400`/`409` if missing,
expired, or unassigned --- checked per selected framework, not merely
any framework in the organization).

AC-02: Individual invite checks strict **R1** Recipient Name (3--30
chars, letters/spaces/`-`' only, no `aaa`) and valid Email; Bulk
CSV/XLS/XLSX (**R8**) checks file size, `> 0` bytes, worksheet presence
(`400` if 0 sheets), valid headers
(`reciever_email`/`receiver_email`/`email`/`to`), duplicate handling,
and row-by-row email/name errors with exact row numbers before sending.

AC-03: In bulk sends, if one email fails, sending continues for
remaining recipients, database records accurately save `Failed` with
failure reason (never stuck on `Sent`), and the UI displays per-row
results with one-click Resend against the original framework (preserving
registration history and consistent `30`-day token lifetime).

AC-04: Agent installer/script downloads (`/api/evidence-collector`
consistent URLs, safe curl `-f` error checks, zero embedded plaintext
keys in public downloads, and server file-existence checks for Windows,
Linux, and compliance lock/unlock scripts) link cleanly to machine
registration, verifying matching pending email, target framework ID, and
available deployment point slot.

AC-05: Incoming agent status reports validate non-expired,
tenant-matched enrollment tokens (rejecting invalid/expired/stolen
tokens instead of creating unassigned devices), isolate saved hostname
reports per organization safely without filename collisions, evaluate
approved software (`A.8.19`) and vulnerability SLAs (`A.8.8`), and
generate a compliance status PDF per linked LIVE framework.

AC-06: Invitation and Monitoring lists validate filters
(`sent`/`failed`, search affecting both rows and pagination totals,
framework filter), and display live connection state
(`Connected`/`Disconnected`), source system, framework association,
collection state (`Pending`, `In Progress`, `Completed`, `Failed`,
`Incomplete`), logs, and retry actions while updating Inbox and
Framework Tracking automatically.

---

### STORY 6.3 --- Browse Collected Evidences, Preview/Download Files & Retry Stuck Document Extractions

**Common Checks Required First:** Pass **R2** (Organization & Primary
Assignment Scope + Org Admin view-only) and **R4** (Document Extraction
retry rules).

#### User Story

As an Org IT Admin, Org Framework Specialist, or Org Admin, I want to
browse collected evidence documents with source paths and extraction
status, preview or download permitted files safely, and retry failed or
stuck extractions, so that collected files stay verifiable and never
stay stuck.

#### Description

```gherkin
Feature: Browse collected evidences, preview/download files, and retry extractions
  As an authorized organization user
  I want to view collected evidence documents with extraction status, preview or download permitted files, and retry stuck extractions
  So that evidence completeness stays visible and failures recover safely

  Scenario: Browse collected evidences and preview/download safely
    Given evidence files have been collected or uploaded for an organization's LIVE frameworks
    When an authorized user opens Collected Evidences or Evidence Details
    Then they see only their organization and assigned frameworks, inspect source system path, SHA-256 hash, and AI extraction status, and preview or download permitted files

  Scenario: Retry a failed or stuck deployment document extraction
    Given an evidence document extraction is Pending, Processing (stalled), or Failed
    When an authorized user clicks Retry Extraction on the screen
    Then permissions pass, extraction resets cleanly to Pending, and background AI extraction re-runs without duplicating controls
```

#### Acceptance Criteria

AC-01: Collected Evidences list and Evidence Details show **only**
records belonging to the caller's organization and active primary
assignments across all organization roles (`403` for unassigned or
cross-organization access; empty lists display `"No evidences found"`).

AC-02: Every evidence row and detail view displays deployment framework
name and version, original file name, type, size, SHA-256 hash, **source
path / origin system**, and current **AI Extraction Status** (`Pending`,
`Processing`, `Extracted`, `Failed`).

AC-03: File preview, download, and log/report download routes verify
authentication, role/tenant scope, exact file match, safe non-traversal
paths, and disk file presence (returning `404` if missing on disk and
`403` if unauthorized).

AC-04: Clicking Retry Extraction on a failed or stuck document
(available in both UI and server API with role/assignment checks) resets
only that file's extraction cleanly to `Pending` and re-queues
extraction without creating duplicate controls (**R4**). Admin
diagnostic log downloads require admin authorization and return `404`
when absent.

---

#### STORY 6.4 --- Process Collected Evidence Through AI and Handoff Verified Results to Compliance

```gherkin
Feature: Evidence collection, extraction and compliance evaluation pipeline
  As an Org IT Admin and Org Framework Specialist
  I want collected evidence to be validated, extracted and evaluated against the assigned LIVE deployment package
  So that the Compliance Dashboard reflects traceable evidence-based results

  Scenario: Collect evidence for an assigned LIVE framework
    Given the current Primary Org IT Admin is assigned and the deployment package is LIVE under an active subscription
    When the collector schedule or change-triggered feed runs
    Then only configured sources and paths for that assignment are collected and each file retains its source, hash, collection time and status

  Scenario: Extract valid collected documents
    Given evidence files have been collected
    When the extraction pipeline processes them
    Then supported documents are parsed across all sections, temporary files are excluded, and each extraction has a clear status and traceable source

  Scenario: Evaluate evidence against the correct LIVE package
    Given valid extracted evidence and the assigned LIVE deployment package are available
    When compliance evaluation runs for the active Specialist scope
    Then every applicable control/deployment point is evaluated using that package and evidence, with AI match details and source references retained

  Scenario: Handle missing evidence, collection failure and extraction failure
    Given evidence is missing, collection is partial/failed, or extraction is unreadable/failed
    When compliance evaluation runs
    Then the system reports the correct evidence/extraction state and does not fabricate a Compliant result
```

---

## 7. Compliance Monitoring, Remediation, Specialist Review & Reporting

### STORY 7.1 --- View Compliance Statuses, Source System Info, Matched Evidence Files & Suggested Fixes

**Common Checks Required First:** Pass **R2** (Tenant, Role, and Active
Assignment Scope for Org Auditor, Org Framework Specialist, Org Admin,
and assigned Org IT Admin).

#### User Story

As an authorized organization user with an active assignment scope, I
want to view the compliance information permitted for my role, so that
compliance decisions are transparent and backed by evidence. The Org
Framework Specialist owns compliance verification and feedback; the Org
IT Admin owns evidence collection setup and monitoring and does not
receive the Compliance Dashboard route in the current workflow.

#### Description

```gherkin
Feature: Compliance Dashboard status list and evidence source view
  As an authorized organization user
  I want to see controls and deployment points grouped by status together with exact source evidence details and suggested fixes
  So that I can verify why items passed and see clear fixes only for Non-Compliant gaps

  Scenario: Inspect compliance breakdown and matched evidence files
    Given compliance checks have evaluated a LIVE deployment package and collected evidence
    When an authorized user opens the Compliance Dashboard or Compliance Details
    Then they see controls across all sections grouped by Compliant, Non-Compliant, Partially Compliant, and Not Assessed, with accurate scores, source system info, matched file details, collection status, activity history, and Non-Compliant fix steps
```

#### Acceptance Criteria

AC-01: Compliance Dashboard and report routes are exposed only to roles
explicitly authorized by the workflow and route policy. The Org
Framework Specialist sees only frameworks for which they are the active
primary specialist; the Org IT Admin sees only assigned LIVE framework
evidence-collector setup, monitoring, and evidence pages. The Org IT
Admin must not gain Compliance Dashboard access merely because they can
access evidence collection. Org Admin and Org Auditor access must follow
their separately defined workflow permissions and must be enforced by
backend APIs, not only hidden navigation.

AC-02: Every control and deployment point across **all framework
sections** (never truncating to the first section only, handling null
scores safely) displays Target Control, Deployment Point, Applicability
Decision, Uploaded File Name, Source Type/Path (`Local`, `AWS`,
`Server`), Matched Section/Control/Snippet, Match Method, Match %,
Compliance Score, **AI Relevant (`True`/`False`)**, Confidence,
Evaluation Reason, and latest timestamp.

AC-03: When multiple evidence files exist under an active LIVE package,
each deployment point links to its exact matched winning file; temporary
or lock files are never credited as evidence.

AC-04: Items marked `Not Assessed` due to missing evidence below minimum
threshold display `AI Relevant = False` and
`"No matching evidence found"` with zero fabricated filenames or
snippets.

AC-05: Latest collection timestamp and technical collection status
(`Successful`, `Partial`, `Failed`, or `Not Collected`) show separately
beside compliance status; a `Successful` collection never auto-marks a
control `Compliant`.

AC-06: Missing or failed evidence collection displays a clear
evidence-availability warning instead of silently marking compliance.

AC-07: Non-Compliant and Partially Compliant items show AI-suggested fix
steps matching the gap, while `Compliant` and `Not Assessed` items hide
fix prompts.

AC-08: When **Topic Similarity \>= 60% and `AI Relevant = False`**, the
API returns **`"Evidence Not Verified"`** instead of `"Weak Alignment"`
and the UI shows it verbatim (`SRS 14.6`).

AC-09: Searching Compliance Details matches Control ID, Deployment Point
ID, framework name, AND full **Framework + Version** text while updating
summary cards without clearing URL filters (`SRS 14.4`).

AC-10: Direct control compliance lookups enforce role and organization
isolation (`403` for unauthorized or cross-organization callers).

AC-11: **Org IT Admin** has only assigned-framework Evidence Collector
setup, agent, evidence and monitoring access in the current workflow;
the current frontend route map does not expose the Compliance Dashboard
to this role. Backend APIs must enforce the same boundary (`403` for
unassigned or unauthorized requests).

AC-12: Every Control and Deployment Point maintains a **Compliance
Activity & Status History** tracking `Compliant`, `Non-Compliant`, and
`Not Assessed` transitions with activity description, new status, actor,
and timestamp rather than storing feedback comments alone (`SRS 14.9`).

---

### STORY 7.2 --- Manage Non-Compliant Fixes ("Take Action Manually"), Proof Checks Before Close & Resolved Issues

**Common Checks Required First:** Pass **R1** (Notes, Dates, Mandatory
Reject Comments), **R2** (Active Assignment, Role Scope & Active
License), and **R3** (Fix proof file upload checks).

#### User Story

As an Org Framework Specialist, Org Auditor, or Org Expert, I want to
start fixes on Non-Compliant items via "Take Action Manually", track
work through strict workflow stages with line-item comments, block
closing until fix proof is verified, and inspect closed fixes under
Resolved Issues, so that no compliance gap closes without verified
proof.

#### Description

```gherkin
Feature: Non-Compliant fix workflow, proof check before close, and Resolved Issues
  As an organization compliance team
  I want Non-Compliant items tracked from Open to Closed with proof verification and a Resolved Issues view
  So that every gap is resolved cleanly with auditable proof

  Scenario: Start and finish a manual fix through strict workflow stages
    Given a control or deployment point is Non-Compliant under an active license
    When an authorized user clicks "Take Action Manually", assigns an owner, posts line-item comments, uploads fix proof, and progresses Open -> In Progress -> Action Submitted -> Under Audit Review -> Resolved / Closed
    Then stage skipping is blocked, closing without fix proof or authorized verification is blocked, audit rejections return the item to In Progress with comments, and closed items move to Resolved Issues

  Scenario: View closed fixes in Resolved Issues and block fixes on Compliant/Not Assessed items
    Given fixes are closed while other items remain Compliant or Not Assessed
    When a user views Resolved Issues or tries "Take Action Manually" on Compliant or Not Assessed items
    Then Resolved Issues shows Framework/Version, Control, DP, Fix Applied, Resolved By, Dates, Days Taken, Proof, and Final Status (excluding open tasks)
    But "Take Action Manually" stays hidden on screen and blocked on server for Compliant and Not Assessed items
```

#### Acceptance Criteria

AC-01: **"Take Action Manually"** appears only on `Non-Compliant`
controls and deployment points and is hidden on screen and blocked on
server for `Compliant` and `Not Assessed` items (`SRS 14.10`).

AC-02: Clicking `"Take Action Manually"` opens a remediation task in the
**Open** stage with an assignable owner linked to the organization,
framework, package version, control, deployment point, and gap details.

AC-03: Remediation stages transition strictly in order: **Open -\> In
Progress -\> Action Submitted -\> Under Audit Review -\> Resolved /
Closed**; out-of-order jumps are rejected cleanly.

AC-04: Authorized users (`Org Auditor`, `Org Expert`,
`Org Framework Specialist`, or assigned task owner) can add line-item
comments saved with author name, role, and timestamp.

AC-05: Moving a task in **Under Audit Review** to `Resolved` or `Closed`
is blocked unless a valid fix proof attachment (**R3**) and authorized
verification approval with notes are submitted (`SRS 14.10`).

AC-06: Submitting valid fix proof and approval completes the task as
`Resolved / Closed`, storing resolver identity, closure timestamp, and
fix proof link.

AC-07: Rejecting a submitted fix in **Under Audit Review** requires a
written **R1** reason, moves the task back to `In Progress` for rework,
and logs the rejection in history.

AC-08: Closed tasks list under the **"Resolved Issues"** tab displaying
Framework/Version, Control, Deployment Point, Corrective Action Applied,
Resolved By, Opened Date, Resolved Date, Days Taken to Resolve (handling
same-day closure accurately), Verified Evidence Notes/Proof, and Final
Status --- excluding open/in-progress tasks (`SRS 14.11`).

AC-09: Authorized users can inspect any Resolved Issue's supporting
proof and full timeline; background compliance re-runs never overwrite
active remediation tasks or Resolved Issues, and cross-organization or
unauthorized callers are blocked (`403`).

---

### STORY 7.3 --- Trigger Manual Compliance Runs, Submit Specialist Reviews, Download Filtered/Full Reports & Keep Report History

**Common Checks Required First:** Pass **R1** (remark validation) and
**R2** (active Primary Org Framework Specialist, tenant scope, assigned
LIVE framework, and active subscription).

#### User Story

As the active Primary Org Framework Specialist, I want to trigger or
verify compliance for my assigned LIVE framework and submit status
feedback with remarks and priority, while preserving the original AI
result, so that compliance decisions are human-verified and accountable.
Report viewing and downloading must remain limited to roles explicitly
granted by the workflow.

#### Description

```gherkin
Feature: Manual compliance run, Specialist review, full/filtered report download, and generation history
  As a Primary Org Framework Specialist or Org Auditor
  I want clear Specialist control over manual runs and status overrides, accurate full/filtered PDF & Excel exports, and immutable report history
  So that human verification preserves AI traceability and every generated report is logged

  Scenario: Run compliance manually and submit Specialist review edits
    Given a Primary Org Framework Specialist views an assigned LIVE framework under an active license
    When they click Run Compliance Check (per framework or all assigned) or update Compliant <-> Non-Compliant with remarks and priority
    Then unauthorized roles cannot see or trigger these actions, the check runs for permitted frameworks only, and the updated status saves alongside original AI metrics in history

  Scenario: Download full or filtered compliance reports and log report history
    Given an authorized Org Auditor or assigned Framework Specialist exports a compliance report
    When they download an unfiltered or filtered report (including date filters)
    Then unfiltered exports include 100% of active package points with full org/framework/version/period/applicability/review/evidence details; filtered exports apply all UI filters and show filtered vs full counts separately; and every export logs to Report Generation History
```

#### Acceptance Criteria

AC-01: **"Run Compliance Check"** and **"Add / Edit Feedback"** buttons
are shown **only to the active `Org Framework Specialist`** (never
inverted or exposed to other roles) and enforced strictly on the server
for their active assigned frameworks under an active license; wrong
roles, unassigned specialists, inactive licenses, or other organizations
are denied (`403`/`409`).

AC-02: Specialist overrides restrict status choices strictly to
`Compliant <-> Non-Compliant` with valid priority, require non-empty
R1-valid remarks (max 500 chars, no `aaa`), and append reviewer
identity, timestamp, previous status, and new status to audit history
while keeping original AI Match %, `AI Relevant`, and original AI reason
preserved.

AC-03: Manual Compliance Runs support single-framework or
assigned-framework evaluation, verify deployment documents exist (`404`
if none), queue evaluation safely in the background without freezing UI,
and refresh dashboard data cleanly.

AC-04: Downloading an **unfiltered** compliance report (PDF or Excel)
includes 100% of active package points along with Organization,
Framework & Version, Package Version, Reporting Period, Applicability
Decision, Control Status, Specialist Review metadata (when reviewed),
and Evidence References (file name, scoped path, matched snippet, match
score, AI relevance, latest collection time).

AC-05: Downloading a **filtered** report passes **all** active filters
(Status, Framework, Confidence, Priority, Search, **and Start/End
Dates**), exports only matching rows, and labels applied filters
separately from total active package counts.

AC-06: Every report download saves an entry in **Report Generation
History** recording Report Reference, Generated By, Timestamp,
Organization, Framework, Package Version, Reporting Period, Applied
Filters, Review Revision, Format, and Status; ordinary users cannot edit
or delete history records.

AC-07: Zero matching rows under active filters or backend PDF failures
return clean empty-filter/error messages without crashing or creating
fake rows; unauthorized or cross-organization report/history requests
fail (`403`).

---

### STORY 7.4 --- Automated Hybrid AI Compliance Evaluation Per Framework & Organization

**Common Checks Required First:** Pass **R2** (Organization & Framework
separation + Active License) and **R4** (All sibling extractions
completed + Valid LIVE Deployment Package).

#### User Story

As an organization compliance team, I want AI compliance checks to
isolate each framework, wait for all active sibling files, combine
meaning similarity and cross-verification models with Qwen LLM checks
across clear score bands, and save evidence file links accurately, so
that scores stay fast, grounded, and never mix across frameworks.

#### Description

```gherkin
Feature: Per-framework hybrid AI compliance evaluation and Qwen verification
  As an organization compliance team
  I want isolated, serialized AI compliance evaluation matching summary points, control descriptions, and raw text with dynamic cutoffs
  So that compliance results reflect the complete framework evidence without cross-framework mixing or invented claims

  Scenario: Trigger compliance update safely per framework using hashes and sibling wait
    Given Evidence Collector saves updated documents and extraction finishes
    When all sibling active files in that framework finish extraction (or fail/timeout) and file hashes changed
    Then compliance evaluation runs one framework at a time (queueing one rerun if newer changes arrive mid-run) without re-running unrelated frameworks

  Scenario: Match across summary points, descriptions, and raw text using 4 score cutoffs
    Given active threshold settings (40% / 60% / 80% / 95%)
    When evaluation indexes deployment points, control description clauses, and raw document chunks (ignoring temp/lock files)
    Then items < 40% mark Not Assessed without calling AI LLM; 40–59.9% mark Non-Compliant directly; 60–94.9% verify facts via Qwen; >= 95% fast-track Compliant; and single-item AI errors fail safely
```

#### Acceptance Criteria

AC-01: Evaluating one framework (for example, `ISO 27001:2022`)
processes only that organization's target deployment framework and its
own evidence documents; sibling frameworks (such as `ISO 27001:2013`)
never mix or re-run unnecessarily.

AC-02: Evaluation waits for all active sibling files in a framework to
finish extraction (up to `600s`, tracking recent retries) and skips
unchanged file-hash sets.

AC-03: An exclusive per-framework lock runs 1 check at a time, queues 1
follow-up run on mid-run updates, and loads cached local AI models
first.

AC-04: Evidence indexing ignores temporary/lock files and searches
summary points, control description clauses (`25–260` chars), and raw
text chunks (`>= 15` chars, running raw fallback whenever structured
scores `< 50%`).

AC-05: Matching prioritizes exact/slashed Control IDs (`>= 40%`), then
top-`5` semantic + cross-encoder matches (`>= 50%`, skipping heavy
rerank under `30%`, with safe fallback).

AC-06: Compliance statuses and `0–100` scores apply 4 exact rules
(`SRS 14.5`, `14.6`):

- **Below `40%` (or no evidence):** `Not Assessed` (`score = 0.0`,
  `AI Relevant = False`, no matched file/DP forced, no LLM call).
- **`40.0% – 59.9%`:** `Not Compliant` directly
  (`AI Relevant = False`, score scaled up to `30.0` max --- no
  unnecessary LLM call).
- **`60.0% – 94.9%`:** Verified by LLM (`qwen7b`): `Relevant = True`
  -\> `Compliant` (High confidence `>= 80%`, Medium `60–79.9%`, score
  `85.0–95.0`); `Relevant = False` -\> `Not Compliant` displaying
  **`"Evidence Not Verified"`** instead of `"Weak Alignment"`
  (`SRS 14.6`).
- **`95.0%` or higher:** Fast-tracked to `Compliant` (`score = 100.0`,
  `AI Relevant = True`) without an extra LLM call.

AC-07: Prompts sent to `qwen7b` pass the matched line and surrounding
control text (within `1,400` characters / `950`-char snippet limit),
instruct the model to cite only facts clearly written in that snippet,
pick domain-expert context by control section, and never show
`AI Relevant = True` on forced low-score failures.

AC-08: Individual LLM failures or timeouts fall back safely without
losing sibling controls, saving progress every `15` controls; bad manual
request JSON (`400`) or missing documents (`404`) fail cleanly.

AC-09: Every evaluated deployment point stores status, match %,
compliance score, `AI Relevant`, confidence, clear reason, remediation
guidance, matched control/section/DP, source document traceability (ID,
filename, path, source type), and timestamps --- restricted on manual
triggers to the active Primary Org Framework Specialist (`403` for
unauthorized roles or tenants).

---

### STORY 7.5 --- View Role Analytics Dashboards, Overall Protection, Critical Gaps & Extra Controls

**Common Checks Required First:** Pass **R2** (Tenant, Role, and Active
Primary Assignment Scope) and **R1** (Date filter validation without
clearing sibling filters).

#### User Story

As a Super Admin, Global Expert, Org Admin, Org Auditor, Org Expert, or
Org Framework Specialist, I want role-specific Analytics Dashboards
along with Overall Protection, Critical Gaps, Extra Controls, and
Framework Health views, so that every role sees accurate metrics and
priorities inside their permitted scope.

#### Description

```gherkin
Feature: Role-scoped analytics dashboards and compliance drill-downs
  As a signed-in VORA user
  I want analytics dashboards and compliance drill-downs isolated strictly to my role and permitted frameworks
  So that leaders see real organizational health and auditors/specialists immediately spot critical gaps and extra controls

  Scenario: Load role-specific analytics dashboard
    Given an active user opens their Dashboard
    When analytics load with optional date range filters
    Then each role sees only its permitted metrics (platform totals for Super Admin, category/framework metrics for Global Expert, org/subscription/readiness metrics for Org Admin/Expert, and compliance drill-downs for Auditor/Specialist) while cross-role API calls return 403

  Scenario: Drill into Overall Protection, Critical Gaps, and Extra Controls
    Given active LIVE compliance evaluations exist
    When an authorized user views Overall Protection, Critical Gaps, or Extra Controls
    Then status filters, default sort keys, detail navigation links, and chart percentages match real LIVE compliance analyses without chart crashes on empty data
```

#### Acceptance Criteria

AC-01: Every role dashboard (`Super Admin`, `Global Expert`,
`Org Admin`, `Org Expert`, `Org Auditor`, `Org Framework Specialist`)
enforces role and organization checks directly on the server; calling
another role's analytics endpoint directly returns `403`.

AC-02: **Overall Protection**, **Critical Gaps**, **Extra Controls**,
and **Framework Health** pick active LIVE packages safely, support
status filters and valid sort fields cleanly, provide working detail
links, and return counts matching real underlying compliance
evaluations.

AC-03: Empty organizations, missing chart series, or frameworks with
zero evaluations show clean empty states and 0% charts without crashes
or fake placeholder slices.

AC-04: Organization dashboards (`Org Admin`, `Super Admin`,
`Org Expert`) display accurate framework subscription status badges
(`Active`, `Scheduled`, `Expired`, `Revoked`, `Deactivated`), expiry
countdown alerts (`30/14/7/1` days), and primary role readiness.

---

### STORY 7.6 --- Generate Daily Compliance Snapshots, Keep Historical Dashboard Records & Locked AI/User Change Audit Log

**Common Checks Required First:** Pass **R2** (Tenant & Role scope +
Active License for new daily snapshots; read-only history after expiry).

#### User Story

As an Org Auditor, Org Framework Specialist, Org Admin, or assigned Org
IT Admin, I want the Compliance Service to capture one daily snapshot of
our compliance status and score along with historical dashboard records,
allow comparing any two dates cleanly, and maintain a locked Audit Log
of every AI and user change, so that compliance posture can always be
traced over time.

#### Description

```gherkin
Feature: Daily Compliance Snapshots, historical date comparison, and locked AI+User Audit Log
  As an authorized compliance stakeholder
  I want one immutable daily snapshot per framework per calendar day inside the Compliance Service plus a complete locked AI and user Audit Log
  So that we can compare yesterday vs today (e.g. Compliant turning Non-Compliant) and audit every change cleanly

  Scenario: Capture one daily compliance snapshot per calendar day inside the Compliance Service
    Given an organization has a LIVE deployed framework under an active license
    When the scheduled daily snapshot job runs once per calendar day (or carries forward the active baseline)
    Then exactly 1 immutable snapshot is saved for that organization, framework, package version, and calendar date without duplicating same-day retries or overwriting older days

  Scenario: View Compliance Snapshot History and compare changes between dates
    Given multiple daily snapshots exist across calendar dates
    When an Org Auditor or authorized user opens Compliance Snapshot History or selects two dates to compare
    Then past snapshots list in date order (with historical dashboard records) and clearly highlight status changes (for example, Compliant yesterday turning Non-Compliant today) and score differences
    But expired or deactivated licenses stop generating new snapshots while keeping saved snapshots readable under the retention policy

  Scenario: Record every AI and user compliance change in a locked Audit Log
    Given the Compliance Service recalculates scores, a Specialist edits report text or overrides Compliant <-> Non-Compliant, a manual fix changes state, or Evidence Collector / Agents update
    When any update finishes
    Then a locked Audit Log entry saves previous value, new value, actor or AI service name, role, timestamp, and framework/control/DP link without allowing ordinary users to edit or delete history
```

#### Acceptance Criteria

AC-01: Daily snapshot generation inside the Compliance Service creates
**at most 1 snapshot per organization, framework assignment, package
version, and calendar date** (subject to configured settings), saving
total compliance score, status counts, and every control/deployment
point status as of that day (`SRS 14.12`).

AC-02: Re-running or retrying the daily snapshot job on the same
calendar date never duplicates today's snapshot and never overwrites any
earlier day's saved snapshot (`SRS 14.12`).

AC-03: Each snapshot preserves the day's score and historical dashboard
state
(`daily dashboard screenshots or equivalent historical dashboard records`);
**Compliance Snapshot History** lists snapshots by date and lets Org
Auditors and permitted users compare two dates cleanly to spot
regressions or fixes (`Compliant -> Non-Compliant`, score delta)
(`SRS 14.12`, `14.14`).

AC-04: When a framework subscription expires or is deactivated (**R2**),
new daily snapshot generation pauses cleanly for that assignment while
all previously saved snapshots stay read-only and accessible under
organization retention rules (`SRS 14.12`, `14.14`).

AC-05: **Locked Audit Log (`SRS 14.13`, `14.14`):** Every AI compliance
calculation, report edit, and Specialist status override writes an audit
entry with previous and new values, actor/AI name, role, and timestamp.

AC-06: Every manual remediation update, Evidence Collector run, and
agent status change appends to the same chronological audit log linked
to its framework, control, and deployment point.

AC-07: Audit Log and Snapshot History records cannot be edited or
deleted via UI or API by ordinary users, enforce strict organization and
role isolation (`403` for cross-organization or unauthorized access),
and keep complete history to reconstruct compliance changes over time
(`SRS 14.13`, `14.14`).

---

#### STORY 7.7 --- Restrict Compliance Evaluation, Feedback and Status Overrides to the Active Framework Specialist

```gherkin
Feature: Specialist-only compliance evaluation and feedback
  As the active Primary Org Framework Specialist
  I want to run permitted compliance evaluations and submit human feedback for my assigned LIVE framework
  So that compliance decisions are verified by the accountable role

  Scenario: Allow the assigned Specialist to evaluate and submit feedback
    Given the caller is the active Primary Org Framework Specialist for the selected assignment, the package is LIVE and the subscription is active
    When the Specialist runs the permitted evaluation or submits valid feedback
    Then the server processes only that assignment and records the actor, timestamp, previous status and new status

  Scenario: Block feedback and manual evaluation from other roles
    Given the caller is an Org Admin, Org IT Admin, Org Auditor, Org Expert, another tenant user or a replaced Specialist
    When the caller attempts a Specialist-only feedback or evaluation action
    Then the server rejects the request even if the UI/API endpoint is called directly

  Scenario: Preserve original AI evidence when a Specialist changes a status
    Given an AI compliance result already exists
    When the Specialist changes an allowed status and submits a remark
    Then the human-reviewed status and remark are stored separately without overwriting original AI match, confidence, recommendation or evidence details
```

#### STORY 7.8 --- Preserve Immutable Compliance Run History and Date-Based Trend Views

```gherkin
Feature: Immutable compliance run snapshots and historical dashboard
  As an authorized compliance viewer
  I want every completed compliance run preserved with its own timestamp and results
  So that I can inspect compliance status on a past date and compare changes over time

  Scenario: Save a snapshot for every completed run
    Given a compliance evaluation has completed for a framework assignment and package version
    When the run is finalized
    Then the system stores a unique run record and immutable per-control results with timestamp, framework/package context and evidence references

  Scenario: Preserve earlier runs when another run completes
    Given one or more previous runs already exist
    When a new compliance run completes
    Then previous run results remain unchanged and independently retrievable, including multiple runs on the same date

  Scenario: Filter history and trend by date
    Given multiple completed runs exist
    When the user selects a date range or an individual run
    Then summary cards, charts and detail rows show the same selected historical scope and use documented timezone boundaries

  Scenario: Compare two runs
    Given two completed runs are selected
    When comparison is requested
    Then the system shows improved, declined, unchanged, newly assessed and no-longer-present results without mixing framework/package versions
```

---

## 8. Additional Organization & Security Workflows

### STORY 8.1 --- Distribute Verified Frameworks to Both SaaS and On-Premises Organizations

**Common Checks Required First:** Pass **R2** (Super Admin export /
Authorized Customer Import).

#### User Story

As a Super Admin and On-Premises customer administrator, I want verified
finalized frameworks distributed directly in SaaS or exported and safely
imported for On-Premises, so that both deployment models run the same
end-to-end compliance workflow.

#### Description

```gherkin
Feature: SaaS allocation and On-Premises verified framework export/import
  As a Super Admin or On-Premises customer administrator
  I want finalized, expert-verified frameworks assigned in SaaS or exported and verified cleanly on import for On-Premises
  So that every organization starts from verified, tamper-free framework baselines

  Scenario: Assign in SaaS vs Export and Import On-Premises
    Given an Official Framework is finalized and verified
    When Super Admin assigns it in SaaS (Story 3.2) OR exports a signed package and the On-Premises admin imports it
    Then the On-Premises instance verifies package format, completeness, version, signature, and duplicate conflicts cleanly before starting Steps 3 onward
    But damaged, altered, unverified, or duplicate packages fail cleanly with nothing half-saved
```

#### Acceptance Criteria

AC-01: Exporting an On-Premises framework package is allowed **only**
when the Official Framework is finalized and verified.

AC-02: Importing an On-Premises package validates format, completeness,
version, verification signature, and duplicate version conflict
together; damaged, altered, unverified, or duplicate packages fail
cleanly with zero partial import.

AC-03: After On-Premises import (or SaaS assignment), Steps `3` through
`7` (Roles, Applicability Assessment, Deployment Packages, Approvals,
LIVE Deploy, Evidence Collector, Compliance Dashboard) run with
identical workflow rules.

AC-04: **Deletion Policy Alignment (from Meeting Notes):** Deleting an
official framework in an organization context requires customer
confirmation and expired subscription; permanent Category deletion stays
hidden in normal user screens, and Category inactivation requires all
linked organizations to be unlinked first.

---

### STORY 8.2 --- Support Conditional Internal Expert Involvement, Lead Auditor Final Approval & Package Expert Delegation

**Common Checks Required First:** Pass **R1** (Mandatory return/reject
comments, max 500-char delegation reason) and **R2** (Org Admin, Org
Auditor, Internal Expert, and Lead Auditor permissions + Active
License).

#### User Story

As an Org Admin, Org Auditor, Internal Expert, and Lead Auditor, I want
clear applicability approval rules (optional Internal Expert step plus
Lead Auditor final approval) and Internal Expert delegation when an
assigned reviewer is away, so that reviews follow governance without
stalling.

#### Description

```gherkin
Feature: Formal applicability approval stages and Internal Expert delegation
  As an organization compliance team
  I want optional Internal Expert applicability review, Lead Auditor final approval, and delegate Internal Expert selection when the primary reviewer is away
  So that governance stays strict without blocking reviews when one person is unavailable

  Scenario: Finalize applicability with conditional Internal Expert and Lead Auditor approval
    Given the Org Auditor finishes applicability assessment and custom controls
    When Internal Expert review IS required -> Internal Expert reviews before Lead Auditor final approval; when NOT required -> Org Auditor approves applicability directly and passes to Lead Auditor final approval
    Then framework assessment completes according to the organization's configured approval stages

  Scenario: Delegate an Internal Expert for deployment package review
    Given the assigned Primary Internal Expert is unavailable during deployment package review
    When the Org Admin adds another active Internal Expert as a delegate for that organization
    Then the Org Auditor can select the delegated Internal Expert in Request Review, and the delegate reviews, approves, or returns the package cleanly
```

#### Acceptance Criteria

AC-01: The workflow supports conditional Internal Expert applicability
review based on agreed organization settings, keeping **Lead Auditor
final framework approval** distinct from **Internal Expert deployment
package review**.

AC-02: When the Primary Internal Expert is unavailable, **Org Admin**
can add a **Delegate Internal Expert** (active Internal Expert in the
same organization), making them selectable on screen when requesting
deployment package review.

AC-03: Every approval, modification, return, delegation, and Lead
Auditor decision records actor, role, reason/comments, and timestamp in
saved history.

AC-04: Both applicability finalization and deployment package review
support configurable multi-step approval sequences (at least 3 steps
when required by customers) and allow Internal Experts to approve,
modify (where enabled), or return packages with mandatory comments.

---

### STORY 8.3 --- Reassign Org Auditor Mid-Deployment & Manage Multiple Deployment Packages

**Common Checks Required First:** Pass **R2** (Org Admin reassignment
permission + Active Primary Org Auditor scope + Active License).

#### User Story

As an Org Admin and Org Auditor team, I want Org Admin to reassign the
Org Auditor after an initial package exists while supporting multiple
separate packages, so that teams can upload fresh packages without
losing earlier work or clearing the assigned Internal Expert.

#### Description

```gherkin
Feature: Reassigning Org Auditor later and approving multiple separate packages
  As an Org Admin and Org Auditor
  I want to change the Org Auditor after package 1 exists while keeping every package's own review and history
  So that new deployment work continues seamlessly without resetting the assigned Internal Expert

  Scenario: Reassign Org Auditor and submit separate new packages
    Given the first Org Auditor created and submitted an initial deployment package
    When the Org Admin assigns another active Org Auditor to that framework assignment
    Then the assigned Internal Expert remains unchanged, existing packages keep their status and remarks, and new packages submitted by the new Auditor go through separate review cleanly
```

#### Acceptance Criteria

AC-01: Reassigning Org Auditor after initial package creation **does
not** change or clear the assigned Internal Expert (`Org Expert`).

AC-02: Both the original Org Auditor's initial package and any newly
assigned Org Auditor's newer packages retain their own status, version
numbers, review remarks, and approval outcomes independently.

AC-03: Once reassigned, the former Org Auditor immediately loses
write/delete access to that framework assignment while historical read
history stays intact.

AC-04: Only active same-organization Org Auditors can be assigned, and
assignment history tracks clearly who created and submitted each
package.

---

### STORY 8.4 --- Organization Password Policy, Approved Identity Provider (SSO/IdP) & Locked Audit History

**Common Checks Required First:** Pass **R1** (Password & field checks)
and **R2** (Role/Organization access control & immutable audit
protection).

#### User Story

As a security administrator and auditor, I want organization password
policies / approved Identity Provider sign-in support and a locked,
organization-scoped audit history across every workflow action, so that
security standards are enforced and all decisions stay traceable.

#### Description

```gherkin
Feature: Organization login policy and locked audit history
  As a security administrator and auditor
  I want configurable password/IdP rules and protected, time-ordered audit records across all key actions
  So that security rules are followed and history can never be tampered with

  Scenario: View protected workflow and compliance audit history
    Given an authorized auditor or admin opens Framework Tracking or Audit History in their organization
    When they review account, assignment, control, package review, deployment, evidence, and Specialist compliance events
    Then every entry shows actor, role, organization, framework/version, action, outcome, reason, and timestamp in chronological order
    But no user can edit or delete audit records, and passwords or secrets are never stored in logs
```

#### Acceptance Criteria

AC-01: All identity, role, category grant, and framework actions
(account creation/updates, role/status changes, category
grants/revocations, official uploads/merges/finalization, organization
assignments, and role reassignments) write locked audit entries with
actor, role, organization, framework, action, reason, and timestamp.

AC-02: All deployment, evidence, and compliance actions (package
submissions/returns/approvals, LIVE deploys, evidence
configuration/agent invites/lock scripts, and Specialist
reviews/overrides) append chronological records to the locked audit log.

AC-03: No user can edit or delete audit records via UI or server APIs
(`403` blocked).

AC-04: Audit queries and exports filter strictly by organization, role,
and assigned scope (**R2**); raw passwords, OTPs, API keys, and tokens
are never written into audit logs or server logs, and outgoing email
templates escape HTML safely with valid TLS checks.

AC-05: Organization password policy rules enforce complexity cleanly,
and enterprise Identity Provider (SSO/IdP) login or extended org
password rules integrate before enterprise rollout once confirmed by
Product Owner.

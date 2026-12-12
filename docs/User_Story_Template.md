# OpenProject User Story Template

> **Required structure:** Keep the one-sentence statement under **User Story**. Put the Feature and Gherkin scenario under **Description**. Write acceptance criteria as sequential `AC-01`, `AC-02`, etc. There is no Tasks field in a User Story.

## Reusable Template

### USER STORY — [Short, outcome-focused title]

#### User Story

As a [type of user/role], I want [goal or action], so that [expected value or benefit].

#### Description

```gherkin
Feature: [Short name of the capability]
  As a [type of user/role]
  I want to [action or feature]
  So that [expected value or benefit]

  Scenario: [Specific situation or flow]
    Given [initial context or precondition]
    And [additional context, if needed]
    When [user action or system event]
    Then [expected outcome or observable result]
    But [exception or negative assertion, if needed]
```

#### Acceptance Criteria

AC-01: [Scope or first verifiable outcome, traceable to its source requirement.]

AC-02: [Next verifiable outcome, permission rule, boundary, or exception.]

AC-03: [Additional verifiable outcome, if applicable.]

---

## Filled Example — Activate the Initial Super Admin Account

### USER STORY — Activate the initial Super Admin account

#### User Story

As a VORA platform owner, I want to establish and activate the initial Super Admin account, so that platform administration can begin securely.

#### Description

```gherkin
Feature: Initial Super Admin account activation
  As a VORA platform owner
  I want to establish and activate the initial Super Admin account
  So that platform administration can begin securely

  Scenario: Activate the first Super Admin account
    Given no Super Admin account exists
    When the initial account is established through an approved bootstrap method
    Then the account can complete email or OTP verification and become active
    But later registrations cannot grant another user the initial Super Admin privilege
```

The initial account may be established by a controlled database seed or the first-user registration flow. After activation, the Super Admin can sign in and begin platform administration.

#### Acceptance Criteria

AC-01: The first Super Admin account can be established through an approved bootstrap method when no Super Admin exists.

AC-02: The initial account becomes active only after completing the configured email or OTP verification.

AC-03: Once a Super Admin exists, later registrations cannot grant another user the initial Super Admin privilege.

---

## Rules for New Stories

1. Use the sections in this order: **User Story**, **Description**, and **Acceptance Criteria**.
2. Keep the one-sentence user story under **User Story** in the exact form: `As a [user], I want [goal], so that [benefit].` Use “As an” when grammar requires it.
3. Under **Description**, include the Feature name, the `As a` / `I want to` / `So that` lines, and one or more specific Gherkin scenarios.
4. Use `Given`, optional `And`, `When`, `Then`, and optional `But` to describe preconditions, actions, observable outcomes, and exceptions.
5. Give each story sequential, unique acceptance-criterion IDs (`AC-01`, `AC-02`, …). Criteria must be verifiable and traceable to their source requirements. Epic-level criteria about child stories, repository integration, and unresolved SRS decisions apply only when relevant.
6. Do not add a **Tasks** field to a User Story. Track delivery tasks separately in OpenProject.

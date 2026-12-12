# Task: Generate Release Version & GitHub Release Notes

## Objective

Analyze the latest changes in both Frontend and Backend Git repositories and generate the next release version, release title, and GitHub release notes.

## 1. Repository Analysis

Identify the Git roots of both repositories independently.

For each repository:

1. Check the current branch and working tree status.
2. Identify the latest valid SemVer release tag reachable from the current branch.
3. Analyze all commits and actual code changes after that tag up to HEAD.
4. Review changed files and understand the actual implementation.
5. Ignore merge commits as standalone changes.
6. Do not include uncommitted changes in release notes.

If remote tags are available, fetch them safely without changing branches or modifying code. Otherwise, use locally available tags.

## 2. Version Calculation

Follow Semantic Versioning:

- **PATCH:** Bug fixes, corrections, maintenance and backward-compatible refactoring.
- **MINOR:** New backward-compatible features or significant enhancements.
- **MAJOR:** Confirmed breaking changes to APIs, configurations, database contracts or workflows.

Rules:

- MAJOR takes priority over MINOR; MINOR takes priority over PATCH.
- Calculate frontend and backend versions independently.
- Use the latest valid release tag as the baseline.
- Do not invent versions or assume both repositories share one version.
- If no meaningful changes exist, report no release recommended.
- If compatibility is uncertain, clearly mention it.

## 3. Release Title

Generate a short, professional title based on the actual changes.

Format:

`vX.Y.Z - Short Release Description`

Generate separate titles when frontend and backend versions differ.

## 4. Release Notes

Generate concise, professional, user-friendly Markdown ready to paste directly into GitHub Releases.

Use only relevant sections:

- Features
- Improvements
- Bug Fixes
- Breaking Changes
- Performance & Security
- Maintenance

Rules:

- Include only changes supported by actual code differences.
- Combine related frontend/backend changes.
- Avoid duplicate points.
- Explain outcomes, not raw commit messages.
- Do not include unnecessary technical details.
- Do not include empty sections.
- Do not invent features or fixes.

## 5. Final Output — STRICT FORMAT

**Return ONLY the following information. Do not provide lengthy analysis, explanations, tutorials, or general summaries.**

For each repository:

### Frontend / Backend

- **Current Version:**
- **Release Type:** PATCH / MINOR / MAJOR
- **Next Version:**
- **Tag Name:**
- **Release Title:**

**Release Notes:**

Provide complete copy-paste-ready GitHub Markdown.

If no release is required, state that clearly.

If a critical breaking-change decision is uncertain, mention only that specific uncertainty.

Do not repeat the same changes in multiple sections.

## 6. Safety Rules

- This is a read-only task.
- Do not create tags, commits, or GitHub releases.
- Do not push, pull, merge, rebase, reset, or switch branches.
- Do not modify source code, package versions, changelogs, or configuration.
- Do not discard or overwrite local changes.
- Do not include secrets or credentials.
- Never fabricate Git history, versions, or release notes.

**Final Goal:** Deliver accurate frontend and backend release versions, titles, and ready-to-publish GitHub release notes with minimum unnecessary text.

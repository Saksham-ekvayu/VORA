# Endpoint monitoring - frontend integration guide

Everything the frontend needs for the "machines" feature of `evidence-collector-service`: inviting people to install
the agent, tracking who has, and showing each machine's security status and history.

* **Machine-readable spec:** [`evidence-collector-openapi.json`](./evidence-collector-openapi.json) (OpenAPI 3) - generate your client and
  types from it. The service also serves it live at `/openapi.json` and Swagger at `/docs`.
* **This file** explains the flow, the screens, and shows real responses. The TypeScript types below are
  generated from the backend models, not hand-written.

> **Check before you start:** the examples use the service's own paths (`/evidence-collector/...`, port 7010).
> How the API gateway exposes `/evidence-collector` is configured in gateway (`/api/evidence-collector`).

---

## 1. Auth, roles, conventions

**Headers (all endpoints in this guide):** `Authorization: Bearer <JWT>` and `x-tenant-id: <tenantId>`
(the same as every other VORA service). The agents and ops scripts use `X-API-Key` instead - not for browsers.

| Role | Can read machines / invitations | Can send invitations |
|---|---|---|
| `superadmin` | every organisation (optional `?tenant_id=` to narrow, `?unassigned=true` for machines with no organisation yet) | yes - must say which organisation (`tenant_id`, or it is taken from `merge_id`) |
| `org-admin` | own organisation | yes |
| `org-auditor`, `org-expert` | own organisation | no (403) |
| `global-expert`, others | no (403) | no (403) |

* An organisation user **never sees another organisation's data**. Asking for a machine of another
  organisation returns **404**, exactly like an id that does not exist - do not special-case it.
* **Dates** are ISO-8601 strings in UTC.
* **Pagination** is the same block every VORA list returns: `pagination: { currentPage, totalPages, totalItems, itemsPerPage, hasNextPage, hasPrevPage }`. `limit` max 100.
* **Errors:** `{ "detail": "message" }` with 400 / 403 / 404 / 422 (bad query value) / 502 (email could not be sent).
* **The `{device_id}` in paths is the `id` field of a machine** (a 24-char id), not the hardware GUID.

## 2. The whole flow

```
 ADMIN (frontend)                     CLIENT MACHINE                       SERVER
 ----------------                     --------------                       ------
 1 pick frameworks / free slots  -->  GET  frameworks-overview
 2 send invitation(s)            -->  POST send-agent-email | /bulk | /bulk-csv     (or POST invitations: no email)
                                                |                           creates an invitation + one-time token,
                                                v                           emails a personal link
 3                                    client clicks the link, runs the installer as administrator
                                      installer reads the token from its file name, then the
                                      agent script POSTs its first report with the token
                                                |                           token -> organisation + control:
                                                v                           machine registered automatically,
                                                                            report stored, evidence sent to the AI
 4 track progress                -->  GET invitations        sent -> reporting
 5 fleet dashboard               -->  GET devices/overview, GET devices
 6 machine page                  -->  GET devices/{id}, /reports, /checks, /checks/history
 7 framework / AI results        -->  existing dashboard + compliance-agent APIs (unchanged)
```

Step 3 happens on the client's computer - no frontend involved. The agent then reports **every 24 hours**.

## 3. Screens and the API behind each

### 3.1 Invite machines  (role: org-admin / superadmin)

1. **Pick what the machines are for** - `GET /evidence-collector/frameworks-overview`
   Lists the organisation's LIVE frameworks, their sections/controls and **how many slots are free**
   (`empty_slots`) per control. Skip choosing a control and the server takes the first free slot in every
   LIVE framework automatically.
   Response: `{ status, total_frameworks, frameworks: [{ framework_id, framework_name, package_version, merge_id, total_controls, controls_covered, coverage_percentage, sections: [{ section_id, controls: [{ control_id, empty_slots, evaluated, covered, ... }] }] }] }`

2. **Send** - one of:

| Call | Body | Notes |
|---|---|---|
| `POST /evidence-collector/send-agent-email` | `{ "to_email", "client_name"? }` - the rest is optional, see below | 200 `{ status, message }`; **502** if the email could not be sent |
| `POST /evidence-collector/send-agent-email/bulk` | `{ "recipients": [{ "to_email", "client_name"? }] }` | never fails as a whole: `{ status, total, sent_count, failed_count, results: [{ to_email, sent, error }] }` - show `error` per row |
| `POST /evidence-collector/send-agent-email/bulk-csv` | multipart: `file` (CSV with an `email` column, optional `name`) | same response as bulk; CSV rows carry no control |

   **The minimal body is just `to_email` (and `client_name` for the greeting).** Everything else is optional:

   | Field | When you need it |
   |---|---|
   | `tenant_id` | **Never for an org-admin** (the organisation comes from the login). Only a superadmin must say which organisation. |
   | `merge_id`, `section_id`, `control_id` | Only to pin the machine to one specific control. Leave them out and the server picks the first free slot in each of the organisation's LIVE frameworks. |
   | `company_name` | Normally not sent: it is the **organisation's name**. Send it only to override. |
   | `sender_name` | Normally not sent: it is the **logged-in user's name** (or `The <organisation> team` when the system key sends). Send it only to override. |

   The old field name `to` is still accepted, but use `to_email`.

```json
{
  "status": true,
  "message": "Setup email sent to priya@acme.test"
}
```

```json
{
  "status": true,
  "total": 2,
  "sent_count": 1,
  "failed_count": 1,
  "results": [
    {
      "to_email": "sam@acme.test",
      "sent": true,
      "error": null
    },
    {
      "to_email": "lee@acme.test",
      "sent": false,
      "error": "merge_id is not a LIVE framework of your organisation"
    }
  ]
}
```
| `POST /evidence-collector/invitations` | `{ "email", "client_name"?, "platform": "linux"\|"windows", "merge_id"?, ..., "tenant_id"? }` | **no email** - returns the one-time token and ready-made instructions, shown **once**: `{ status, invitation_id, tenant_id, enroll_token, windows_installer_link, linux_command }` (`<API_KEY>` in the command is a placeholder the admin fills in) |

```json
{
  "status": true,
  "invitation_id": "6ac8e56ada446977b7102d7d",
  "tenant_id": "tenant-one",
  "enroll_token": "<ENROLL_TOKEN>",
  "windows_installer_link": "http://localhost:7010/evidence-collector/bootstrap-download?t=<ENROLL_TOKEN>",
  "linux_command": "sudo ./collect-security-status-linux.sh --server-url http://localhost:7010 --api-key <API_KEY> --enroll-token <ENROLL_TOKEN> --register"
}
```

   `merge_id`, `section_id`, `control_id` come from step 1. Give all three to pin a control, or none to
   let the server place the machine. An org-admin passing another organisation's `merge_id` / `tenant_id` gets **403**.

   Use **`POST /invitations`** for **Linux machines** (the emailed installer is a Windows `.exe`) or when
   mail is blocked.

### 3.2 Who was sent the installer, and how many installed it  (read: org-admin, auditor, expert, superadmin)

**Per organisation - the numbers for a summary table or cards:** `GET /evidence-collector/invitations/summary?tenant_id=`

| Field | Meaning |
|---|---|
| `invited` | people an email was successfully sent to |
| `installed` | of those, a machine has reported from any of their invitations |
| `not_installed` | `invited - installed` - the people to chase |
| `downloaded_not_installed` | of those, opened the link and downloaded the installer but nothing reported yet |
| `send_failed` | addresses where every send failed - the email never reached them |
| `reporting` / `silent` | of the installed: data in the last 48 h / nothing for 48 h |
| `install_rate_percent` | `installed / invited`, or `null` when nobody was invited |

An organisation user gets **one row (their own)**; a superadmin gets one row per organisation (a row with
`tenant_id: null` collects invitations that belong to no organisation) and may narrow with `?tenant_id=`.
`totals` adds the rows up.

```json
{
  "status": true,
  "totals": {
    "invited": 12,
    "installed": 4,
    "not_installed": 8,
    "downloaded_not_installed": 1,
    "send_failed": 1,
    "reporting": 3,
    "silent": 1,
    "install_rate_percent": 33.3
  },
  "organisations": [
    {
      "invited": 9,
      "installed": 3,
      "not_installed": 6,
      "downloaded_not_installed": 1,
      "send_failed": 1,
      "reporting": 2,
      "silent": 1,
      "install_rate_percent": 33.3,
      "tenant_id": "tenant-one",
      "organisation_name": "Acme Security Ltd"
    },
    {
      "invited": 2,
      "installed": 1,
      "not_installed": 1,
      "downloaded_not_installed": 0,
      "send_failed": 0,
      "reporting": 1,
      "silent": 0,
      "install_rate_percent": 50.0,
      "tenant_id": "tenant-two",
      "organisation_name": "Globex Corp"
    },
    {
      "invited": 1,
      "installed": 0,
      "not_installed": 1,
      "downloaded_not_installed": 0,
      "send_failed": 0,
      "reporting": 0,
      "silent": 0,
      "install_rate_percent": 0.0,
      "tenant_id": null,
      "organisation_name": null
    }
  ]
}
```

**Per person - who it went to:** `GET /evidence-collector/invitations?stage=&page=&limit=&tenant_id=`

Latest invitation per email address, with where it stands. Every item names its organisation
(`organisation_name`) and says whether the person ever installed (`installed`):

| `stage` | Meaning | Suggested UI |
|---|---|---|
| `send_failed` | the email did not go out | red; offer "resend" (send again) |
| `sent` | emailed, nothing back yet | grey; show `days_since_sent`, `downloaded_at` ("opened the link but did not install" if set) |
| `registered` | hostname known, no data yet | amber |
| `reporting` | data in the last 48 h | green; link to the machine page via `device.id` |
| `silent` | has reported, but not for 48 h | amber/red |

Response: `{ status, total, counts: { send_failed, sent, registered, reporting, silent }, invitations: [...], pagination }`.
`counts` covers **all** invitations (use for filter chips); `stage` only filters the list.
An invitation's token expires after 30 days if nobody uses it, and it binds to the **first machine** that reports with it -
a second computer needs its own invitation. To resend, just send again - `installed` stays true if the person
already installed from an earlier invitation.

```json
{
  "status": true,
  "total": 10,
  "counts": {
    "send_failed": 1,
    "sent": 6,
    "registered": 0,
    "reporting": 2,
    "silent": 1
  },
  "invitations": [
    {
      "id": "6ac8e56ada446977b7102d7d",
      "tenant_id": "tenant-one",
      "organisation_name": "Acme Security Ltd",
      "email": "ops@acme.test",
      "client_name": "Ops",
      "platform": "linux",
      "stage": "sent",
      "installed": false,
      "sent_at": "2026-10-09T13:00:26.924820Z",
      "days_since_sent": 0,
      "send_error": null,
      "assigned_control": {
        "merge_id": null,
        "section_id": null,
        "control_id": null
      },
      "hostname": null,
      "downloaded_at": null,
      "registered_at": null,
      "claimed_at": null,
      "token_expires_at": "2026-11-08T13:00:26.924887Z",
      "device": null
    },
    {
      "id": "6ac8e56afe7d1631a60cf89f",
      "tenant_id": "tenant-one",
      "organisation_name": "Acme Security Ltd",
      "email": "sam@acme.test",
      "client_name": "Sam",
      "platform": "windows",
      "stage": "sent",
      "installed": false,
      "sent_at": "2026-10-09T13:00:26.918294Z",
      "days_since_sent": 0,
      "send_error": null,
      "assigned_control": {
        "merge_id": null,
        "section_id": null,
        "control_id": null
      },
      "hostname": null,
      "downloaded_at": null,
      "registered_at": null,
      "claimed_at": null,
      "token_expires_at": "2026-11-08T13:00:26.918882Z",
      "device": null
    }
  ],
  "pagination": {
    "currentPage": 1,
    "totalPages": 4,
    "totalItems": 10,
    "itemsPerPage": 3,
    "hasNextPage": true,
    "hasPrevPage": false
  }
}
```

### 3.3 Fleet dashboard

`GET /evidence-collector/devices/overview` - cards and charts in one call.

```json
{
  "status": true,
  "devices": {
    "total": 3,
    "reporting": 2,
    "silent": 1,
    "compliant": 0,
    "non_compliant": 3
  },
  "unknown_compliance": 0,
  "average_score_percent": 54.0,
  "by_os": {
    "linux": 1,
    "windows": 2
  },
  "by_control": [
    {
      "control_id": "A.8.1",
      "passed": 13,
      "failed": 8,
      "unknown": 9
    }
  ],
  "top_failing_checks": [
    {
      "control_id": "A.8.1",
      "check_name": "USB storage blocked",
      "failing_devices": 3
    }
  ]
}
```

* `devices` - cards: total / reporting / silent / compliant / non-compliant.
* `by_control[]` - one stacked bar per Annex A control (passed / failed / unknown across every machine's **latest** report).
* `top_failing_checks[]` - "fix these first": the ten checks failing on the most machines. Click-through to
  `GET /devices?check_name=<check_name>` for the list of those machines.

### 3.4 Machine list

`GET /evidence-collector/devices`

Query: `page`, `limit` (<=100), `search` (hostname / user / email / serial / model), `os_family` (`windows`|`linux`),
`compliant` (`true`|`false`), `status` (`reporting`|`silent`), `check_name` + `check_status` (default `fail`),
`sort` (`hostname`|`last_checkin_at`|`score_percent`|`created_at`), `order` (`asc`|`desc`),
and for superadmin only `tenant_id` / `unassigned`.

`summary` counts **all machines matching the filters**, so the cards stay correct while the table is paged.

```json
{
  "status": true,
  "summary": {
    "total": 3,
    "reporting": 2,
    "silent": 1,
    "compliant": 0,
    "non_compliant": 3
  },
  "devices": [
    {
      "id": "6ac8e5731228eee26e585ab5",
      "tenant_id": "tenant-one",
      "hostname": "ASHA-LAPTOP",
      "device_id": "g-asha",
      "os_family": "windows",
      "os_name": "Microsoft Windows 11 Home Single Language",
      "os_version": "25H2",
      "manufacturer": "Dell",
      "model": "Latitude 5440",
      "serial_number": "SN123456789",
      "assigned_user": "asha",
      "registered_email": null,
      "mdm_enrolled": false,
      "agent_version": "0.3.0",
      "last_boot_at": "2026-10-05T05:16:47.500000Z",
      "last_checkin_at": "2026-10-09T13:00:35.421456Z",
      "status": "reporting",
      "compliant": false,
      "score_percent": 58.6,
      "checks": {
        "passed": 17,
        "failed": 12,
        "unknown": 12
      },
      "binding": {
        "deployment_framework_id": "ffffffffffffffffffffffff",
        "merge_id": "mmmmmmmmmmmmmmmmmmmmmmmm",
        "section_id": "S1",
        "control_id": "C1",
        "deployment_point_id": "dp1"
      }
    }
  ],
  "pagination": {
    "currentPage": 1,
    "totalPages": 1,
    "totalItems": 3,
    "itemsPerPage": 20,
    "hasNextPage": false,
    "hasPrevPage": false
  }
}
```

### 3.5 Machine page

* `GET /evidence-collector/devices/{device_id}` - header + latest result + **what is failing right now** + the invitation it came from.

```json
{
  "status": true,
  "device": {
    "id": "6ac8e5731228eee26e585ab5",
    "tenant_id": "tenant-one",
    "hostname": "ASHA-LAPTOP",
    "device_id": "g-asha",
    "os_family": "windows",
    "os_name": "Microsoft Windows 11 Home Single Language",
    "os_version": "25H2",
    "manufacturer": "Dell",
    "model": "Latitude 5440",
    "serial_number": "SN123456789",
    "assigned_user": "asha",
    "registered_email": null,
    "mdm_enrolled": false,
    "agent_version": "0.3.0",
    "last_boot_at": "2026-10-05T05:16:47.500000Z",
    "last_checkin_at": "2026-10-09T13:00:35.421456Z",
    "status": "reporting",
    "compliant": false,
    "score_percent": 58.6,
    "checks": {
      "passed": 17,
      "failed": 12,
      "unknown": 12
    },
    "binding": {
      "deployment_framework_id": "ffffffffffffffffffffffff",
      "merge_id": "mmmmmmmmmmmmmmmmmmmmmmmm",
      "section_id": "S1",
      "control_id": "C1",
      "deployment_point_id": "dp1"
    }
  },
  "latest_report": {
    "id": "6ac8e57326521d7f258d0dec",
    "collected_at": "2026-10-06T06:53:01.113328Z",
    "received_at": "2026-10-09T13:00:35.421423Z",
    "schema_version": "1.0",
    "agent_version": "0.3.0",
    "compliant": false,
    "score_percent": 58.6,
    "checks": {
      "passed": 17,
      "failed": 12,
      "unknown": 12
    },
    "deployment_document_id": null
  },
  "failing_checks": [
    {
      "control_id": "A.8.1",
      "check_name": "Device enrolled in MDM",
      "expected": "true",
      "actual": "false",
      "status": "fail",
      "collected_at": "2026-10-06T06:53:01.113328Z"
    }
  ],
  "invitation": {
    "id": "6ac8e573d4063feb45fe739a",
    "email": "asha@t1.com",
    "client_name": "Asha",
    "sent_at": "2026-10-09T13:00:35.574648Z",
    "downloaded_at": null,
    "claimed_at": "2026-10-09T13:00:35.575860Z"
  }
}
```

* `GET /evidence-collector/devices/{device_id}/checks?report_id=&status=&control_id=` - the full checklist (expected vs actual).
  `counts` and `controls` always describe the **whole** report (for headers / progress bars); `status` and
  `control_id` only narrow `checks`.

```json
{
  "status": true,
  "report_id": "6ac8e57326521d7f258d0dec",
  "collected_at": "2026-10-06T06:53:01.113328Z",
  "counts": {
    "passed": 17,
    "failed": 12,
    "unknown": 12
  },
  "controls": [
    {
      "control_id": "A.8.1",
      "passed": 5,
      "failed": 2,
      "unknown": 3
    },
    {
      "control_id": "A.8.15",
      "passed": 1,
      "failed": 0,
      "unknown": 1
    },
    {
      "control_id": "A.8.17",
      "passed": 0,
      "failed": 0,
      "unknown": 1
    },
    {
      "control_id": "A.8.18",
      "passed": 1,
      "failed": 1,
      "unknown": 0
    },
    {
      "control_id": "A.8.19",
      "passed": 0,
      "failed": 1,
      "unknown": 0
    },
    {
      "control_id": "A.8.20",
      "passed": 2,
      "failed": 0,
      "unknown": 0
    },
    {
      "control_id": "A.8.23",
      "passed": 0,
      "failed": 2,
      "unknown": 0
    },
    {
      "control_id": "A.8.5",
      "passed": 0,
      "failed": 1,
      "unknown": 4
    },
    {
      "control_id": "A.8.7",
      "passed": 3,
      "failed": 2,
      "unknown": 1
    },
    {
      "control_id": "A.8.8",
      "passed": 2,
      "failed": 0,
      "unknown": 0
    },
    {
      "control_id": "A.8.9",
      "passed": 3,
      "failed": 3,
      "unknown": 2
    }
  ],
  "checks": [
    {
      "control_id": "A.8.1",
      "check_name": "Device enrolled in MDM",
      "expected": "true",
      "actual": "false",
      "status": "fail",
      "collected_at": "2026-10-06T06:53:01.113328Z"
    },
    {
      "control_id": "A.8.1",
      "check_name": "Disk encryption enabled",
      "expected": "true (all volumes)",
      "actual": "{\"enabled\":null,\"volumes\":[]}",
      "status": "unknown",
      "collected_at": "2026-10-06T06:53:01.113328Z"
    },
    {
      "control_id": "A.8.1",
      "check_name": "Firewall enabled on all profiles",
      "expected": "true,true,true",
      "actual": "{\"private\":true,\"domain\":true,\"public\":true}",
      "status": "pass",
      "collected_at": "2026-10-06T06:53:01.113328Z"
    }
  ]
}
```

* `GET /evidence-collector/devices/{device_id}/checks/history?check_name=&limit=` - one check over time (trend line / history table), newest first.

```json
{
  "status": true,
  "control_id": "A.8.9",
  "check_name": "Guest account disabled",
  "history": [
    {
      "report_id": "6ac8e57388b3d392d92d9d55",
      "collected_at": "2026-10-06T06:53:01.113328Z",
      "status": "pass",
      "actual": "true"
    },
    {
      "report_id": "6ac8e5734e908a3e6002df29",
      "collected_at": "2026-10-06T06:53:01.113328Z",
      "status": "pass",
      "actual": "true"
    },
    {
      "report_id": "6ac8e57326521d7f258d0dec",
      "collected_at": "2026-10-06T06:53:01.113328Z",
      "status": "pass",
      "actual": "true"
    }
  ]
}
```

* `GET /evidence-collector/devices/{device_id}/reports?page=&limit=` - every report, newest first, **summaries only**.

```json
{
  "status": true,
  "total": 3,
  "reports": [
    {
      "id": "6ac8e57326521d7f258d0dec",
      "collected_at": "2026-10-06T06:53:01.113328Z",
      "received_at": "2026-10-09T13:00:35.421423Z",
      "schema_version": "1.0",
      "agent_version": "0.3.0",
      "compliant": false,
      "score_percent": 58.6,
      "checks": {
        "passed": 17,
        "failed": 12,
        "unknown": 12
      },
      "deployment_document_id": null
    }
  ],
  "pagination": {
    "currentPage": 1,
    "totalPages": 1,
    "totalItems": 3,
    "itemsPerPage": 20,
    "hasNextPage": false,
    "hasPrevPage": false
  }
}
```

* `GET /evidence-collector/devices/{device_id}/reports/{report_id}` - one report with its full `payload` (device, `controls` per A.8.x, `logs`, software list, `evidence_results`). Large (tens of KB) - load it on demand, not for lists.

### 3.6 Framework / AI results (other services - unchanged)

The evidence from each report is also turned into a document and judged against the organisation's framework
by the AI services. Read those results through the existing APIs
(`/api/compliance-agent/...`, `/api/dashboard/...`); this service only links a report to its document through
`deployment_document_id` on a report.
What the AI sees is **only the checks that passed** (as "deployment points"); failed checks are not phrased as evidence -
the verdict for failures is the rule-based `status: "fail"` above. So in a framework view, a failing control shows as
"no evidence", while *this* API tells you exactly what failed. Show both where they matter.

## 4. Meanings you will need

| Field | Values | Meaning |
|---|---|---|
| check `status` | `pass` / `fail` / `unknown` | `unknown` = the agent could not read it (e.g. it was not run as administrator). It is **not** a failure - show it neutrally, with the check name so someone can fix it. |
| machine `status` | `reporting` / `silent` / `never` | last report within 48 h / older / none yet |
| `compliant` | `true` / `false` / `null` | rule-based verdict of the latest report; `null` = no report yet. `unknown` checks do not make a machine non-compliant. |
| `score_percent` | 0-100 or `null` | passed / (passed + failed); `unknown` excluded |
| `binding` | ids or all `null` | the framework control the machine's evidence is registered under; `null` until registered |
| `tenant_id` | id or `null` | `null` = machine not tied to an organisation yet (only superadmin sees these) |

Check names (use them exactly for `?check_name=`):

* **A.8.1** - `Device enrolled in MDM`; `Disk encryption enabled`; `OS automatic updates enabled`; `Last patch installed recently`; `No pending critical updates`; `Firewall enabled on all profiles`; `Screen lock enabled`; `Local administrator count`; `USB storage blocked`; `Remote wipe supported`
* **A.8.5** - `Minimum password length`; `Password complexity required`; `Account lockout threshold`; `Idle lock timeout (minutes)`; `MFA enrolled`
* **A.8.7** - `EDR / antivirus product present`; `Real-time protection enabled`; `Tamper protection enabled`; `Signatures updated recently`; `Full scan run recently`; `No unremediated detections (30d)`
* **A.8.8** - `Vulnerability scan run recently`; `No findings past remediation SLA`
* **A.8.9** - `Baseline compliance score (<baseline name>)`; `No failed baseline checks`; `Guest account disabled`; `RDP disabled`; `SSH disabled`; `TLS 1.0 disabled`; `TLS 1.1 disabled`; `TLS 1.2 enabled`
* **A.8.15** - `Log retention (days)`; `No log source silent > 1h`
* **A.8.17** - `Clock within tolerance of NTP`
* **A.8.18** - `Application allow-listing enforced`; `Privileged tools restricted`
* **A.8.19** - `No unapproved software installed`
* **A.8.20** - `No weak Wi-Fi security in use`; `VPN / ZTNA active`
* **A.8.23** - `Web filtering enabled`; `Web filtering policy applied`

## 5. Behaviour worth knowing

* **Nothing is pushed to the browser.** Poll `GET /invitations` every ~30 s while the invitation screen is open if you want a "waiting for install" view; machines report once a day, so lists do not need faster polling.
* **Empty states:** a new organisation has no machines (`devices: []`, all `summary` zeros, `overview.top_failing_checks: []`); a machine that exists but never reported has `status: "never"`, `checks` all `null`.
* **A machine can change organisation only through a new invitation** - the API never moves one.
* **Old agents** (before v0.2) show up with `checks` populated from fewer fields and no `device` details beyond the hostname.
* **Legacy endpoints** `GET /remote-status`, `/remote-status/summary`, `/machine-compliance/{hostname}` still work (file-based) - prefer `/devices*`, which has history and filters.

## 6. TypeScript types

```ts
// date-time fields are ISO-8601 strings, e.g. "2026-10-09T10:15:00Z"
/** The framework control the machine's evidence is registered against (null until registered). */
export interface Binding {
  deployment_framework_id: string | null;
  merge_id: string | null;
  section_id: string | null;
  control_id: string | null;
  deployment_point_id: string | null;
}

export interface CheckCounts {
  passed: number | null;
  failed: number | null;
  unknown: number | null;
}

export interface DeviceSummary {
  id: string;
  /** Organisation; null = not yet tied to one (unassigned). */
  tenant_id: string | null;
  hostname: string;
  /** Stable machine identity (Windows MachineGuid / Linux machine-id). */
  device_id: string;
  os_family: string | null;
  os_name: string | null;
  os_version: string | null;
  manufacturer: string | null;
  model: string | null;
  serial_number: string | null;
  assigned_user: string | null;
  /** Address of the invitation this machine enrolled with. */
  registered_email: string | null;
  mdm_enrolled: boolean | null;
  agent_version: string | null;
  last_boot_at: string | null;
  last_checkin_at: string | null;
  /** reporting = sent data in the last 48h; silent = older than that; never = no report yet. */
  status: "reporting" | "silent" | "never";
  /** Rule-based verdict of the latest report. */
  compliant: boolean | null;
  /** passed / (passed + failed) of the latest report. */
  score_percent: number | null;
  checks: CheckCounts;
  binding: Binding;
}

export interface DevicesSummaryCounts {
  total: number;
  reporting: number;
  silent: number;
  compliant: number;
  non_compliant: number;
}

/** Same shape every other VORA list endpoint returns. */
export interface Pagination {
  currentPage: number;
  totalPages: number;
  totalItems: number;
  itemsPerPage: number;
  hasNextPage: boolean;
  hasPrevPage: boolean;
}

export interface DeviceListResponse {
  status: boolean;
  /** Counts over ALL machines matching the filters, not just this page. */
  summary: DevicesSummaryCounts;
  devices: DeviceSummary[];
  pagination: Pagination;
}

export interface CheckResult {
  /** ISO/IEC 27001:2022 Annex A control, e.g. A.8.1 */
  control_id: string;
  check_name: string;
  expected: string | null;
  actual: string | null;
  status: "pass" | "fail" | "unknown";
  collected_at: string;
}

export interface InvitationInfo {
  id: string;
  email: string;
  client_name: string | null;
  sent_at: string;
  downloaded_at: string | null;
  claimed_at: string | null;
}

export interface ReportSummary {
  id: string;
  collected_at: string;
  received_at: string;
  schema_version: string | null;
  agent_version: string | null;
  compliant: boolean | null;
  score_percent: number | null;
  checks: CheckCounts;
  /** The AI-evaluated evidence document made from this report. */
  deployment_document_id: string | null;
}

export interface DeviceDetailResponse {
  status: boolean;
  device: DeviceSummary;
  latest_report: ReportSummary | null;
  /** Checks that FAILED in the latest report. */
  failing_checks: CheckResult[];
  invitation: InvitationInfo | null;
}

export interface ReportListResponse {
  status: boolean;
  total: number;
  reports: ReportSummary[];
  pagination: Pagination;
}

export interface ReportDetailResponse {
  status: boolean;
  report: ReportSummary;
  /** The full enriched report exactly as the agent sent it (+ server fields). */
  payload: Record<string, unknown>;
}

export interface ControlCounts {
  control_id: string;
  passed: number;
  failed: number;
  unknown: number;
}

export interface ChecksResponse {
  status: boolean;
  report_id: string | null;
  collected_at: string | null;
  counts: CheckCounts;
  /** Per-control tallies, for section headers / progress bars. */
  controls: ControlCounts[];
  checks: CheckResult[];
}

export interface CheckHistoryPoint {
  report_id: string;
  collected_at: string;
  status: "pass" | "fail" | "unknown";
  actual: string | null;
}

export interface CheckHistoryResponse {
  status: boolean;
  control_id: string | null;
  check_name: string;
  /** Newest first. */
  history: CheckHistoryPoint[];
}

export interface FailingCheck {
  control_id: string;
  check_name: string;
  failing_devices: number;
}

export interface OverviewResponse {
  status: boolean;
  devices: DevicesSummaryCounts;
  /** Machines with no verdict yet. */
  unknown_compliance: number;
  average_score_percent: number | null;
  by_os: Record<string, number>;
  /** Across every machine's LATEST report. */
  by_control: ControlCounts[];
  /** The ten checks failing on the most machines. */
  top_failing_checks: FailingCheck[];
}

export interface SendEmailResponse {
  status: boolean;
  message: string;
}

export interface SendResult {
  to_email: string;
  sent: boolean;
  /** Why this recipient was skipped or failed. */
  error: string | null;
}

export interface BulkSendResponse {
  status: boolean;
  total: number;
  sent_count: number;
  failed_count: number;
  results: SendResult[];
}

export interface CreateInvitationResponse {
  status: boolean;
  invitation_id: string;
  tenant_id: string | null;
  /** Shown only here. The database keeps just its hash. */
  enroll_token: string;
  windows_installer_link: string;
  /** `<API_KEY>` is a placeholder for the admin to fill in. */
  linux_command: string;
}

export interface AssignedControl {
  merge_id: string | null;
  section_id: string | null;
  control_id: string | null;
}

export interface InvitationDevice {
  /** Use it for /devices/{id}. */
  id: string;
  last_checkin_at: string | null;
  compliant: boolean | null;
  score_percent: number | null;
  checks_failed: number | null;
}

export interface InvitationItem {
  id: string;
  /** The organisation this invitation belongs to. */
  tenant_id: string | null;
  organisation_name: string | null;
  email: string;
  client_name: string | null;
  /** windows | linux */
  platform: string;
  stage: "send_failed" | "sent" | "registered" | "reporting" | "silent";
  /** A machine reported from ANY invitation sent to this address (a re-send does not reset it). */
  installed: boolean;
  sent_at: string;
  days_since_sent: number;
  /** Why the email failed, when stage = send_failed. */
  send_error: string | null;
  assigned_control: AssignedControl;
  /** Known once the machine has reported. */
  hostname: string | null;
  /** The email link was opened. */
  downloaded_at: string | null;
  registered_at: string | null;
  /** The machine's first report with the token. */
  claimed_at: string | null;
  token_expires_at: string | null;
  /** null until the machine has reported. */
  device: InvitationDevice | null;
}

export interface StageCounts {
  send_failed: number;
  sent: number;
  registered: number;
  reporting: number;
  silent: number;
}

export interface InvitationListResponse {
  status: boolean;
  total: number;
  /** Over ALL invitations in scope, whatever `stage` filters the list to. */
  counts: StageCounts;
  invitations: InvitationItem[];
  pagination: Pagination;
}

export interface InstallCounts {
  /** Addresses an email was successfully sent to. */
  invited: number;
  /** Of those, a machine reported (or was registered) from any of their invitations. */
  installed: number;
  not_installed: number;
  /** Opened the link and downloaded the installer, but no machine reported. */
  downloaded_not_installed: number;
  /** Addresses where every send failed - the email never reached them. */
  send_failed: number;
  /** Of the installed: data in the last 48 h. */
  reporting: number;
  /** Of the installed: nothing for 48 h. */
  silent: number;
  /** installed / invited; null when nobody was invited. */
  install_rate_percent: number | null;
}

export interface OrganisationInstallSummary {
  /** Addresses an email was successfully sent to. */
  invited: number;
  /** Of those, a machine reported (or was registered) from any of their invitations. */
  installed: number;
  not_installed: number;
  /** Opened the link and downloaded the installer, but no machine reported. */
  downloaded_not_installed: number;
  /** Addresses where every send failed - the email never reached them. */
  send_failed: number;
  /** Of the installed: data in the last 48 h. */
  reporting: number;
  /** Of the installed: nothing for 48 h. */
  silent: number;
  /** installed / invited; null when nobody was invited. */
  install_rate_percent: number | null;
  /** null = invitations that belong to no organisation (system sends). */
  tenant_id: string | null;
  organisation_name: string | null;
}

export interface InstallSummaryResponse {
  status: boolean;
  totals: InstallCounts;
  organisations: OrganisationInstallSummary[];
}
```

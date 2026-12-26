# Baab Settings — Single DocType (2 tabs)

A drop-in Frappe DocType for the `baab` app: **Baab Settings** (Single),
with exactly two tabs — **Details** and **Baab Settings**.

## File placement

Copy the files into your app tree so Frappe picks them up on migrate:

```
baab/baab/doctype/baab_settings/
├── __init__.py
├── baab_settings.json
├── baab_settings.js
└── baab_settings.py
```

Then:

```bash
cd frappe-bench
bench --site <site> migrate      # creates the doctype
bench --site <site> clear-cache
```

Open it from the desk: search **Baab Settings** (System User only, via standard single-doctype permissions).

## Tabs

### 1. Details
General mobile-app backend configuration:

| Section                | Fields                                                                                                                                                              |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **General**            | Enabled, API Base URL, Push Relay Server URL, Push Project Name                                                                                                     |
| **Push Notifications** | Auto-subscribe on Student Group Update, Notify Class Updates (Newsletter), Notify Leave Applications, Notify Absence Marks, Notify Invoices, Notify Payment Entries |
| **User Sync & Roles**  | Auto-assign Student/Guardian Role, Default Student Role, Default Guardian Role                                                                                      |

### 2. Baab Settings
Client-school (Baab) profile and policy:

| Section                 | Fields                                                                                                                        |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| **School Profile**      | School Name, Short Name, Logo, Primary Color, Contact Phone, Contact Email, Address, Website                                  |
| **Academic Policy**     | Academic Year (Link), Attendance Threshold, Consecutive Absences Before Alert, Leave Application Window (days), Working Days  |
| **App Content & Links** | Show Attendance Percent / Fee Balance / Assessment Results, Announcements Sender (Link → User), Play Store URL, App Store URL |

## Reading settings from code

```python
import frappe

settings = frappe.get_cached_doc("Baab Settings")

if settings.enabled:                     # master switch for the integration
    relay = settings.relay_server_url    # https://portal.greensync.dev
    project = settings.push_project_name # must match PWA Push project name
```

A small helper module is included in `baab_settings.py`
(`get_settings()`, `is_enabled()`, `get(key, default)`) — copy it to
`baab/utils/settings.py` if you want request-level caching.

## Validation (server-side)

- Relay Server URL must start with `http://` or `https://`
- Primary Color must be a hex value starting with `#`
- Attendance Threshold / Absence Alert / Leave Window must be non-negative

## Wiring into existing hooks (suggested)

```python
# baab/baab/hooks.py
fixtures = [{"dt": "Custom Field", "filters": [["module", "=", "Baab"]]}]
```

Optionally gate the existing event handlers:

```python
# inside baab/utils/events.py handlers
if not frappe.get_cached_doc("Baab Settings").enabled:
    return
```

## Conventions

- Fieldnames for Baab-specific settings are prefixed `baab_` so they never clash with core Frappe/ERPNext fields.
- Defaults (project name `baab`, relay `https://portal.greensync.dev`, thresholds 75 / 3 / 7) match the current demo deployment; adjust on the form.

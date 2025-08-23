---
name: "Cascade Event Report"
about: Report a real-world cascade using the shared schema
title: "Cascade Event: <short name> — <date>"
labels: ["cascade","report"]
assignees: []
---

### Summary
- **Type:** (subsea_fault | kernel_update_fault | export_control | liquidity_run | gnss_failure | other)
- **Plane:** (infrastructure | operator | force | shadow)
- **Start (UTC):** <!-- 2025-08-23T14:05:12Z -->
- **Severity:** (yellow | red | black_swan)

### Metrics & Evidence
- Key metrics (attach plots/screens)
- Evidence links (advisories, telemetry, regulator notices)

### Actions Taken
- Failovers, throttles, manual processes, comms

### Impacts
- Customers affected, revenue at risk, regulatory exposure

### Attachments
- `events.json` matching the cascade_event_schema.json
- scribe log CSV (if available)

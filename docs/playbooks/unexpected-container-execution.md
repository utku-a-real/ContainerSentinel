# Incident Response Playbook | Unexpected Container Process Execution

**Version:** 1.0.0  
**Scope:** Authorized ContainerSentinel laboratory and its canonical Docker Compose workloads  
**Primary trigger:** Falco CS-R001; analogous unexpected database execution alerts (CS-R002) may be triaged using the same methodology.

## 1. Purpose and trigger

This playbook describes how to investigate unexpected process execution, preserve evidence, select proportionate response actions and validate recovery.

A runtime alert indicates a deviation from the defined behavior baseline. It does not, by itself, prove malicious activity or compromise.

Initiate triage when Falco or another trusted monitoring source reports unexpected execution in a monitored workload, particularly when accompanied by inconsistent execution identity, sensitive-file access, file modification or network activity.

## 2. Triage and scope

Record the following before making changes:

| Field | Record |
|---|---|
| Case reference | Unique incident or exercise ID |
| Detection source | Sensor, rule, priority and original alert |
| Time | UTC event time and investigation window |
| Affected asset | Host, current container name, full container ID, image ID and Compose project/service labels |
| Execution context | Process, executable, parent, PID, UID and command context where available |
| Authorization | Expected operation, authorized exercise, investigator activity or unknown |
| Operational impact | Service health, affected dependencies and observed disruption |

For v1.0.0, the custom Falco rules target the canonical `containersentinel` Compose project. Verify the project and current container identity rather than assuming a familiar container name is sufficient. Inspect related alerts and correlate their time and identity; startup activity, maintenance, health checks and investigator actions may affect the telemetry.

Read-only host-side starting points:

```bash
sudo systemctl is-active falco-modern-bpf.service

sudo docker ps --no-trunc \
  --filter label=com.docker.compose.project=containersentinel

sudo docker inspect \
  --format '{{.Name}} ID={{.Id}} Image={{.Image}} State={{.State.Status}}' \
  containersentinel-api-1 containersentinel-db-1
```

Review relevant Falco journal records in an appropriate UTC incident window. Preserve the original records and record the window used, rather than relying solely on a filtered summary.

### Triage decision

| Finding | Next action |
|---|---|
| Confirmed authorized simulation or maintenance | Document authorization; preserve relevant evidence; avoid unnecessary disruption |
| Unexplained but limited anomaly | Preserve evidence, investigate related activity and assess scope |
| Suspected active compromise or ongoing harmful activity | Escalate promptly and select containment with appropriate authorization |
| Evidence insufficient | Retain uncertainty; gather additional available evidence and reassess |

A suspected compromise may require urgent containment before collection is complete. Document the reason and the evidence that could not be captured.

## 3. Evidence preservation

Prioritize volatile artifacts where safe. The acquisition should cover, as available, runtime and application logs, container state, process relationships, namespace and mount information, filesystem differences, network/socket state and host/runtime journals.

From the repository root, select and verify the affected canonical container. The following example acquires the API workload; select the DB service instead when it is the verified target.

```bash
TARGET=containersentinel-api-1
TARGET_ID=$(sudo docker inspect --format '{{.Id}}' "$TARGET")

sudo docker inspect \
  --format '{{.Name}} {{.Id}} {{index .Config.Labels "com.docker.compose.project"}}' \
  "$TARGET_ID"

sudo python3 -B scripts/forensics/acquire.py \
  --container "$TARGET_ID" --tail 200
```

Record the acquisition directory, outcome and any reported failures. Confirm that the acquired initial/final workload identity matches the intended target; investigate any change during collection.

Use the case directory actually printed by the acquisition tool. Verify its manifest from that directory:

```bash
# Replace this illustrative path with the actual acquisition directory.
CASE=/srv/evidence/cases/REPLACE_WITH_ACTUAL_CASE

sudo bash -s -- "$CASE" <<'BASH'
set -euo pipefail
cd "$1"
sha256sum -c SHA256SUMS
sha256sum SHA256SUMS
BASH
```

Record the manifest digest and verification outcome in the incident record separately from the manifest. A matching hash establishes agreement with the recorded manifest, not completeness, original source authenticity or an independently protected chain of custody.

- Retain the original acquired files and metadata under restricted evidence storage.
- Record collector errors, truncation, unavailable artifacts and sampling limitations.
- Document investigator-generated events, including health probes and diagnostic execution.
- Preserve evidence before cleanup when the operational risk permits.
- Do not publish raw evidence or secret values in the repository.

The log-tail parameter requests a bounded tail; it is not a guarantee that the complete incident window is available. Preserve relevant journal and application records separately when required.

## 4. Containment

Select containment according to incident severity, authorization and service dependencies.

- **Authorized simulation:** Avoid unnecessary network changes, workload termination or database interruption.
- **Unexplained anomaly:** Assess whether access restrictions or additional monitoring are appropriate while the investigation continues.
- **Suspected active compromise:** Evaluate isolation, credential/access restrictions, or workload termination with the responsible operator. Preserve volatile artifacts when safe, but do not delay necessary containment of ongoing harm.

Record the action, decision owner, UTC time, target identity, expected business impact and observed result.

Do not use a blanket Compose teardown as a default incident response. In particular, removal of persistent database volumes or evidence storage is not a routine containment action.

## 5. Eradication

Revalidate current container identity and process relationships before performing any remediation. Historical PIDs can be reused and containers can be replaced.

- For an authorized simulation, remove only confirmed unwanted artifacts or processes belonging to the exercise.
- For suspected actual compromise, investigate the cause and affected scope. Consider trusted redeployment from an assessed image rather than assuming that deleting an artifact restores trust.
- Review potentially affected credentials and access paths; rotate credentials when warranted through the authorized provisioning procedure.
- Record every remediation action and result.

Do not weaken security controls to make cleanup easier. Coordinate any changes to the deployed workload or network with the documented deployment procedure.

## 6. Recovery

Restore the intended workload state using the [deployment guide](../DEPLOYMENT.md).

For the canonical laboratory, confirm:

- Running image identity matches the intended assessed artifact.
- API executes under its expected UID/GID (10001:10001).
- Application health and database readiness pass.
- PostgreSQL data and the existing named volume are preserved where the response permits.
- Expected authentication, access restrictions and service connectivity are restored.
- Falco is active, its deployed rules match the intended source, and its network baseline matches the actual DB destination.

Non-mutating health checks for the canonical deployment:

```bash
curl --noproxy '*' -fsS --max-time 15 http://127.0.0.1:8000/health
curl --noproxy '*' -fsS --max-time 15 http://127.0.0.1:8000/ready
```

During authorized validation, distinguish expected response-generated alerts from unresolved anomaly activity. Healthy endpoints alone do not establish that credentials, data or the broader host are uncompromised.

## 7. Validation and closure

Complete the following checklist before recording a closed response:

- [ ] Investigation disposition and authorization documented.
- [ ] Target identity, scope and material findings established.
- [ ] Evidence acquisition outcomes and integrity verified.
- [ ] Containment and remediation actions documented, or explicitly marked unnecessary with justification.
- [ ] Recovery and expected workload behavior validated.
- [ ] Response-generated alerts distinguished from ongoing abnormal activity.
- [ ] Operational impact, evidence limitations and residual risks recorded.
- [ ] Incident report updated with a supported closure status and any follow-up actions.

An investigation can be completed while remediation or formal response closure remains undocumented. Do not mark an incident closed merely because collection or a health check succeeded.

## 8. Related documentation

- [Representative DFIR case study: CS-IR-001](../../reports/incidents/CS-IR-001.md) — historical v0.4.0 exercise, not a current incident.
- [Deployment and recovery procedures](../DEPLOYMENT.md)
- [Security posture](../security/security-posture.md)
- [Threat model](../security/threat-model.md)

This playbook describes a reusable laboratory response process. It is not a substitute for an organization's incident response authority, operational requirements or evidence-handling procedures.

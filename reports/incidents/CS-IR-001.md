# CS-IR-001 | Unexpected Container Process Execution

## 1. Incident overview

| Field | Value |
|---|---|
| Incident ID | CS-IR-001 |
| Exercise date | 2026-12-18 (UTC) |
| Environment | ContainerSentinel v0.4.0 laboratory |
| Target | `containersentinel-api-1` |
| Classification | Authorized security simulation |
| Alert priority | Warning |
| Detection rule | CS-R001 |
| Investigation status | Completed |
| Response status | Execution and validation not documented |
| Publication context | Historical DFIR case study retained in the v1.0.0 repository |

This report records a specific exercise conducted during the v0.4.0 milestone. It is not a claim that the same container, image, process IDs or evidence remain current in v1.0.0.

## 2. Executive summary

A controlled security exercise was conducted to validate runtime detection, forensic acquisition, evidence integrity and incident reconstruction.

Two authorized executions introduced unexpected shell, temporary-file creation and sleep processes into the FastAPI container. Falco detected all six observed execution events. Live and persistent forensic artifacts were acquired using the ContainerSentinel acquisition framework.

Process execution telemetry, sampled process state and recovered file contents were correlated to reconstruct the exercise. All 52 manifest entries across the primary and supplemental acquisitions passed integrity verification.

No actual malicious compromise or vulnerability exploitation was demonstrated. The investigation was completed; execution and validation of the subsequent response recommendations were not recorded in this report.

## 3. Scope and affected assets

| Asset | Observed value during exercise |
|---|---|
| Host | `container-node01` |
| Target container | `containersentinel-api-1` |
| Container ID (short) | `bf85fa1e0572` |
| Image | `containersentinel-api:0.1.0` |
| Expected application process | `uvicorn` |
| Main application PID | 1699 |
| Execution identity | UID/GID 10001 |
| Dependent PostgreSQL workload | Healthy at observed checkpoints |

The exercise used authorized Docker exec operations. Its scope was the laboratory API container; it was not an attempt to exploit an application vulnerability or gain unauthorized access.

## 4. Incident timeline

All timestamps are UTC on 2026-12-18.

| Timestamp | Event | PID |
|---|---|---|
| 10:47:14.774 | API container started | 1699 |
| 10:48:55.021 | Healthy baseline verified | — |
| 10:51:09.892 | Unexpected shell execution | 2859 |
| 10:51:09.893 | Temporary file creation utility executed | 2865 |
| 10:51:09.896 | Sleep process executed | 2866 |
| 10:52:17.605 | Second unexpected shell execution | 3221 |
| 10:52:17.606 | Temporary file creation utility executed | 3227 |
| 10:52:17.607 | Second sleep process executed | 3228 |
| 10:52:54.396 | Falco journal acquisition completed | — |

Subsequent acquisition, integrity verification and supplemental evidence preservation completed successfully.

The first execution used a 60-second sleep duration; the second used the intended 600-second duration. Both executions belong to the same controlled exercise rather than separate incidents.

## 5. Technical findings

### 5.1 Runtime detection

Falco CS-R001 detected six unexpected execution events. The records identified the container, process name, executable, parent process, PID, UID and event timestamp. All six events were present in the preserved journal.

This validates the detection of the six observed exercise events; it does not establish the rule's detection rate for every possible unexpected process.

### 5.2 Process analysis

The acquired live process tree contained:

| PID | Process | Observed relationship |
|---|---|---|
| 1699 | `uvicorn` | Main application process |
| 3221 | `sh` | Unexpected shell |
| 3228 | `sleep` | Child of PID 3221 |

All three observed processes used UID/GID 10001. The short-lived `mktemp` processes were recorded by Falco but were absent from the sampled live process tree. This distinction illustrates why historical runtime telemetry complements point-in-time forensic acquisition.

### 5.3 Filesystem analysis

Docker filesystem differences identified two exercise files:

- `/tmp/containersentinel-ir-001.BZJ8fx`
- `/tmp/containersentinel-ir-001.cBqPPB`

Both files were acquired through Docker copy operations. Their recovered contents were:

```text
ContainerSentinel controlled incident CS-IR-001
```

Other filesystem differences were present but were not attributed to this exercise without supporting evidence.

### 5.4 Network analysis

The sampled network state contained:

- Docker internal DNS sockets.
- Uvicorn listening on TCP port 8000.
- Internal PostgreSQL connections in TIME-WAIT state.

No unexpected external connection was observed in the acquired network snapshot. This does not exclude activity outside the sampling window.

### 5.5 Operational impact

Initial and final container IDs, image IDs, main process PID and startup timestamps remained consistent. The API and PostgreSQL workloads reported healthy at the final acquisition checkpoint.

No service interruption was observed during the sampled checks. Continuous availability and performance impact were not independently measured.

### 5.6 Evidence correlation

| Question | Supporting evidence | Finding |
|---|---|---|
| Did abnormal execution occur? | Preserved Falco CS-R001 events | Six observed execution events |
| Which processes remained visible? | Live process tree | The second shell and its sleep child were sampled |
| Were exercise artifacts created? | Docker filesystem differences and recovered marker archives | Two expected marker files recovered |
| Did the target change during acquisition? | Initial and final state records | Observed workload identity remained consistent |
| Was service health affected? | Final health and sampled checks | Both workloads healthy at the observed checkpoints |

## 6. Evidence inventory

### Primary acquisition

Case: `container-acquisition-2if4yjnb`

| Artifact | Purpose |
|---|---|
| `raw/journal-falco-modern-bpf.stdout` | Runtime execution events |
| `raw/process-tree.stdout` | Process relationships |
| `raw/container-diff.stdout` | Filesystem changes |
| `raw/container-sockets.stdout` | Sampled network activity |
| `raw/initial-state.stdout` | Initial container identity |
| `raw/final-state.stdout` | Final container identity |
| `raw/final-workload-health.stdout` | Workload health |
| `metadata/acquisition.jsonl` | Acquisition provenance |

Integrity verification: **45/45 manifest entries**, exit code 0.

### Supplemental acquisition

Case: `cs-ir-001-supplemental-lnag0wyn`

| Artifact | Purpose |
|---|---|
| `raw/incident-falco-journal.stdout` | Incident-window telemetry |
| `raw/marker-first.stdout` | First marker TAR archive |
| `raw/marker-second.stdout` | Second marker TAR archive |
| `metadata/acquisition.jsonl` | Acquisition provenance |

Integrity verification: **7/7 manifest entries**, exit code 0.

Combined verification: **52/52 manifest entries**. These counts refer only to the December 18 exercise, not the separate v1.0.0 regression acquisitions.

Raw evidence is retained outside the repository in restricted evidence storage. This public-facing report documents selected findings and the verification results; it does not distribute raw evidence, credentials or private journals.

## 7. Investigation limitations

- Live acquisition represents point-in-time observations.
- Short-lived processes may disappear before sampling.
- Evidence integrity does not establish completeness or independently authenticate original sources.
- No memory acquisition was performed for this exercise.
- Continuous network activity was not reconstructed.
- No real compromise was demonstrated.
- The documented results do not establish exhaustive detection coverage.

An initial examination appeared to show missing Falco records. Targeted timestamp filtering subsequently confirmed that the expected incident events were present.

## 8. Response recommendations

1. Preserve and verify collected evidence before cleanup.
2. Confirm whether the simulated processes remain active, using current container and process identities rather than historical PIDs.
3. Remove only the confirmed, authorized simulation artifacts.
4. Verify application and database health.
5. Reverify persisted evidence after remediation.
6. Document investigator-generated activity and response outcomes separately.

These are recommendations from the historical investigation. The report does not establish that these actions were completed or that a formal response closure was recorded. The original PIDs and temporary paths must not be used as current remediation targets.

For the reusable procedure, see the [unexpected container process execution playbook](../../docs/playbooks/unexpected-container-execution.md).

## 9. Conclusion

Falco successfully detected the observed abnormal process execution. The forensic acquisition framework preserved evidence that supported reconstruction of the controlled exercise, correlating runtime telemetry, process state and filesystem artifacts.

**Disposition:** True-positive detection of authorized abnormal activity. Investigation completed; malicious incident not established; formal response closure not documented.

This case is retained as a representative example of ContainerSentinel's detection and DFIR methodology.

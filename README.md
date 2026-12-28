# ContainerSentinel

A self-hosted container security engineering laboratory demonstrating the complete lifecycle of securing a containerized application: infrastructure design, threat assessment, runtime detection, digital forensics, hardening, secure software delivery and controlled deployment.

**Status:** v1.1.0 — Kubernetes orchestration and workload security · **Stack:** Docker, Docker Compose, Kubernetes, kind, FastAPI, PostgreSQL, Falco, Trivy, GitHub Actions

## AI Assistance & Attribution

**ContainerSentinel** was built as a hands-on learning laboratory for container security engineering.

- **AI assistance:** Conceptual explanations, engineering planning, configuration and script drafting, troubleshooting, validation methodology and documentation.
- **Human ownership:** Laboratory provisioning, implementation, command execution, experimental testing, evidence review and engineering decisions were performed by me.
- **Validation:** AI-generated suggestions were not accepted as independent security attestations. Implemented controls and reported results are evaluated against observed laboratory evidence and documented limitations.

## Highlights

- **Secure software delivery:** Digest-pinned build inputs, hash-locked Python dependencies, workload SBOMs, local provenance and automated CI/security gates. The final 1.0.0 image passed local integration and vulnerability validation before deployment.
- **Recovery and controlled rollout:** Reproduced the RC from a fresh clone, restored 45 reports with matching data fingerprints, and reconciled database privileges. A verified backup and exact-image promotion preserved the original database and its 45-report count.
- **Runtime detection:** Corrected the deployment-specific Falco network baseline and improved container-ID attribution. Five live RC detections and filesystem prevention passed; the final 1.0.0 image passed targeted runtime identity/attribution verification.
- **Container DFIR:** Built a Python evidence acquisition toolkit, independently verified **106/106 RC evidence artifacts**, and recovered a known application event. See the [sanitized incident report](reports/incidents/CS-IR-001.md).
- **Security hardening:** Implemented or explicitly dispositioned 17 applicable v0.5 hardening objectives; infrastructure, API, DB and policy controls were revalidated for v1.0. See the [security posture](docs/security/security-posture.md).

**Extras:**
- **Kubernetes orchestration:** Deployed the existing v1.0.0 application on a single-node kind cluster using a two-replica Deployment, PostgreSQL StatefulSet, internal Services, ConfigMaps, independently provisioned Secrets and persistent storage. Validated scaling, self-healing, Service load balancing, rolling restart and database persistence.
- **Kubernetes workload security:** Verified non-root execution, dropped Linux capabilities, RuntimeDefault seccomp, read-only root filesystems, resource limits, restricted secret permissions and disabled automatic ServiceAccount token mounting. Added advisory Kubernetes manifest scanning without removing existing blocking security gates.
## Scope

**Goal:** Demonstrate how containerized infrastructure can be securely designed, assessed, monitored, investigated, hardened and delivered through an evidence-backed security engineering lifecycle.

**Methodology:** Research → Design → Build → Assess → Detect → Investigate → Harden → Validate → Deliver

A representative FastAPI and PostgreSQL reporting service provides the workload for studying Linux internals, isolation boundaries, identity and access, runtime behavior, incident response, software supply chain security and deployment reproducibility.

**Out of scope:** Production deployment, real malware, unauthorized targets, real sensitive data, comprehensive detection coverage and commercial security platform functionality. This is a laboratory and portfolio project, not a production CWPP.

## Architecture

![ContainerSentinel architecture](docs/diagrams/drawio_ContainerSentinel_Diagram.png)

The canonical laboratory runs on a dedicated Linux VM. Its API is published to loopback; PostgreSQL is reachable through the internal backend network and is not published to the host. Runtime credentials are file-backed, database data is retained on a named volume, Falco provides host-side runtime telemetry, and the forensic collector writes to restricted evidence storage. CI uses independent disposable workloads and credentials rather than the canonical laboratory.
### Kubernetes deployment

An additional single-node kind cluster hosts an independently configured deployment of the existing application images.

- FastAPI Deployment with two replicas and a ClusterIP Service.
- PostgreSQL StatefulSet with one replica, internal ClusterIP and headless Services.
- Dedicated namespace, ConfigMaps and independently provisioned Secrets.
- A 2 GiB PersistentVolumeClaim backed by local-path storage.
- Readiness and liveness probes, resource requests and limits, and explicit security contexts.
- Loopback-only access through kubectl port-forwarding during testing.

The Kubernetes deployment operates independently of the canonical Docker Compose laboratory.

See the [Kubernetes deployment guide](docs/KUBERNETES-DEPLOYMENT.md).

## Results

| Area                                  | Finding                                                   | Action                                                                                                                                    | State                                 |
| ------------------------------------- | --------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- |
| Resource and runtime isolation        | Missing quotas and excess runtime privileges              | CPU, memory and PID limits; reduced capabilities, non-root API, NoNewPrivs and read-only root filesystems                                 | Validated                             |
| Network and administration            | Enforcement and administrative access gaps                | Network isolation, loopback-only publishing, firewall and administrative access checks                                                    | Validated                             |
| Application access and data integrity | Authentication, ownership, input and query-bounding gaps  | Server-enforced identity/RBAC, ownership, API/SQL validation and bounded pagination                                                       | Validated                             |
| Secrets and DB privileges             | Credential exposure and excessive permissions             | Scoped file-backed credentials and least-privilege application role                                                                       | Validated                             |
| Runtime detection                     | Deployment-specific rule scope and stale network baseline | Six custom rules, corrected DB destination, improved container-ID attribution; five live RC detections and filesystem prevention retested | Validated (scoped)                    |
| Digital forensics                     | Collection and evidence integrity needed verification     | Structured acquisition, restricted access, SHA-256 manifests and known log-event recovery                                                 | Validated (scoped)                    |
| Software supply chain                 | Mutable inputs and incomplete dependency/build records    | Digest pinning, hash-locked dependencies, SBOMs and local provenance                                                                      | Validated (unsigned provenance)       |
| CI/CD policy                          | Manual validation lacked repeatable release gates         | Automated build/integration, source scans, Compose policy and image gate; noncompliant privileged model rejected                          | Validated                             |
| Vulnerability management              | Blocking findings and contextual exceptions               | Fresh scans, exact-artifact policy gates and time-bounded risk treatment; final local image gate passed                                   | Validated gate; residual risk remains |
| Recovery and release                  | Restore and rollout needed repeatable evidence            | Isolated logical recovery and ACL regression; verified pre-upgrade backup, exact-image promotion and retained live DB count               | Validated (local lab)                 |
| Kubernetes orchestration              | Workload reconciliation and replica management            | Horizontal scaling, Pod replacement, Service load balancing and rolling restart                                                           | Validated (single-node)               |
| Kubernetes persistence                | Database survival across Pod recreation                   | StatefulSet and persistent storage; matching fingerprints for 31 database records                                                         | Validated                             |
| Kubernetes workload security          | Runtime privileges and manifest configuration             | Security contexts, resource controls, scoped Secrets and advisory Trivy audit                                                             | Validated (scoped)                    |

**Validation checkpoint — December 26, 2026:** 8/8 candidate baseline stages passed; all API/database suites completed, including 53 pagination and 10 database-privilege checks; 10/10 pre-upgrade backup manifest entries and 106/106 RC forensic artifacts verified. The release candidate's fresh scan had zero unapproved blockers (33 DB exceptions matched); the separately built final version image passed local assessment and live acceptance checks. Results are scoped to the tested artifact, platform, settings and evidence period, not blanket security guarantees. See the [security posture](docs/security/security-posture.md) for control details and limitations.

**Kubernetes validation checkpoint — December 28, 2026:** 133/133 API regression checks passed. API replicas were scaled from two to three and restored to two. Deleted Pods were automatically replaced, 60/60 Service requests succeeded across three replicas, and a rolling restart completed successfully. Database Pod recreation preserved all 31 records with matching integrity fingerprints.

Runtime security controls were verified directly inside the containers. Trivy audited all ten Kubernetes manifests, reporting two HIGH false-positive secret-reference findings and two LOW findings associated with PostgreSQL UID/GID 999. Kubernetes findings are retained for advisory review rather than automatic release blocking.

**State terminology:** Validated = demonstrated in a scoped test; configured or observed controls are not assumed effective without test evidence. A passed vulnerability gate does not mean the images are vulnerability-free.

## Quick start - Docker Compose 

**Requires:** A prepared, isolated Ubuntu Server VM with Docker Engine/Compose, Python 3, Trivy, SSH, dedicated runtime/evidence storage and the host controls in the [deployment guide](docs/DEPLOYMENT.md). The tested lab used 4 vCPUs, 8 GiB RAM and 80 GiB storage; these are tested allocations, not minimum requirements. Falco and its authorized runtime configuration are required for detection/DFIR exercises.

Use the deployment guide to prepare the host, provision the API identity registry and DB application/admin credential files, confirm network and storage configuration, and check the vulnerability-exception validity window **before** starting the workload. Never use placeholder credentials or omit a failing security gate. For an existing installation, follow the separate upgrade and rollback procedure rather than these new-lab instructions.

```bash
git clone https://github.com/utku-a-real/ContainerSentinel.git
cd ContainerSentinel
git checkout v1.0.0
```

On the prepared canonical lab, create the persistent deployment environment file described in the guide. Select `CS_API_IMAGE=containersentinel-api:v1.0.0` and `CS_API_PORT=8000` instead of relying on the legacy image default. Do not overwrite an existing deployment configuration or remove an existing database volume.

```bash
# After host preparation, credential provisioning and environment setup:
ENV_FILE="$HOME/.config/containersentinel/deployment-v100.env"
COMPOSE=(sudo env -u CS_API_IMAGE -u CS_API_PORT \
  -u CS_IDENTITY_FILE -u CS_DB_APP_SECRET -u CS_DB_ADMIN_SECRET \
  docker compose --project-name containersentinel \
  --env-file "$ENV_FILE" -f compose.yaml)

"${COMPOSE[@]}" config --quiet
(
  set -o pipefail
  "${COMPOSE[@]}" config --format json | python3 scripts/security/check-compose-policy.py
)
```

Follow the [deployment guide](docs/DEPLOYMENT.md) to build or select the intended image, assess both exact artifacts, and start only after all required gates pass:

```bash
# Only after the selected local images have passed the required security gates:
"${COMPOSE[@]}" up -d --no-build --pull never --wait --wait-timeout 90
```

The reproducibility exercise validated a fresh clone in a separate, prepared lab deployment on the same VM; it was not a from-zero VM provisioning or general-purpose production installation.

**Check it works:** Both services should be healthy; the loopback health endpoint should report version `1.0.0`, and readiness should report a connected database.

```bash
"${COMPOSE[@]}" ps
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8000/ready
```

## Quick start — Kubernetes

The Kubernetes extension requires a prepared Docker-backed kind cluster, kubectl, locally available approved workload images and independently provisioned laboratory credentials.

Follow the [Kubernetes deployment guide](docs/KUBERNETES-DEPLOYMENT.md) for image import, namespace preparation, configuration, secret provisioning, deployment, validation and orchestration experiments.

The Kubernetes environment is intended for isolated learning and validation, not production deployment.

## Repository layout

```text
.github/workflows/     CI validation pipeline
app/                   FastAPI, authentication, schema models and locked dependencies
config/falco/          Custom rules and sensor configuration
config/postgres/       DB initialization, schema and migrations
config/security/       Vulnerability exception policy data
infra/                 Host and infrastructure configuration
infra/kubernetes/      Kubernetes workload and configuration manifests
scripts/auth/          Laboratory identity provisioning
scripts/ci/            Disposable integration and scanner tooling
scripts/security/      Source/image assessment and release gates
scripts/forensics/     Evidence acquisition and integrity tooling
scripts/validate.sh    Canonical baseline validation
tests/                 API, database, runtime and security-policy regressions
docs/                  Architecture, deployment, security and playbooks
reports/incidents/     Sanitized synthetic incident reports
compose.yaml           Workload, credentials, networks and storage configuration
```

## Documentation

**Engineering milestones:** v0.1 infrastructure foundation → v0.2 security assessment → v0.3 runtime detection → v0.4 container DFIR → v0.5 security hardening → v1.0 secure software delivery and final operational validation → v1.1 Kubernetes orchestration and workload security.

- [Deployment guide](docs/DEPLOYMENT.md): Lab prerequisites, configuration, validation, upgrade and rollback.
- [Threat model and residual risks](docs/security/threat-model.md): Trust boundaries, threats and risk treatment.
- [Security posture](docs/security/security-posture.md): Implemented controls, scoped verification and limitations.
- [CS-IR-001](reports/incidents/CS-IR-001.md): Sanitized report of an authorized synthetic incident.
- [Incident response playbook](docs/playbooks/unexpected-container-execution.md): Investigation and response procedure.
- [Kubernetes deployment guide](docs/KUBERNETES-DEPLOYMENT.md): Cluster preparation, workload deployment, orchestration experiments, security validation and limitations.

Detailed engineering journals and raw forensic evidence are retained privately.

## Limitations and next steps

**For Docker Compose:**
- Vulnerability findings remain. The December 26, 2026 RC gate matched 33 time-bounded DB exceptions (32 risk accepted, one not affected) with expiry on January 7, 2027 UTC, exclusive. Reassess before expiry or on image, platform, package, exposure or upstream-fix changes; do not extend approvals automatically.
- Falco's custom rules target the canonical Compose project and its manually reconciled DB IP. Adapt the deployment baseline before measuring detection coverage on a different project or network. CS-R005 successful-write detection is distinct from denied-attempt prevention; the live read-only test demonstrated prevention, not an independent denied-attempt alert.
- Local logical recovery and controlled rollout were validated. Full host-loss recovery, point-in-time recovery, independent off-host evidence storage and centralized log retention were not demonstrated. An earlier historical evidence integrity discrepancy remains unresolved; the new cases were independently checksum-verified.
- Build provenance is local and unsigned; the dependency lock and tests are scoped to the tested Linux AMD64/Python 3.13 environment. Wider platform coverage, automated dependency refresh, signed attestations, credential rotation and more comprehensive adversarial gate testing remain improvement areas.

**For Kubernetes:**
- Kubernetes validation is limited to a single-node kind cluster. Replica redundancy does not provide node-level high availability, and local-path storage does not provide protection against node or host loss.
- Kubernetes-specific Falco detection coverage, NetworkPolicy enforcement and encryption of Secrets at rest have not been validated.
- Kubernetes manifest scanning is advisory. Findings require manual review; existing source-secret, non-Kubernetes misconfiguration and image vulnerability gates remain blocking where applicable.

## Safety

Authorized, isolated laboratory use only. Use synthetic data and disposable workloads for experiments. Do not expose the baseline to public networks or production systems. Never commit credentials, tokens, database dumps or raw forensic evidence. Detection alerts alone do not establish compromise; hash manifests alone do not establish independent source authenticity.

## License

No license has been selected yet.

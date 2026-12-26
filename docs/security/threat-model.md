# ContainerSentinel — Threat Model and Residual Risk Register

## 1. Scope

**Assessment milestone:** v1.0.0 — Secure Software Delivery & Final Validation  
**Assessment date:** 2026-12-26

This assessment evaluates the isolated ContainerSentinel laboratory: host administration, Docker/container isolation, application and database, runtime detection, evidence and persistent storage, and software supply chain/CI delivery. Only synthetic data and authorized, controlled experiments are in scope. Commercial platform functionality, production use, real sensitive data, multi-host resilience and comprehensive attack coverage are outside scope.

The original v0.2 threat identifiers, baseline scores and v0.5 residual estimates are preserved for continuity. The v1.0 review updates implemented treatments, validation and outstanding risk; it does not claim quantitative reductions or re-score risks without a new assessment.

## 2. Methodology

Threat identification: STRIDE.

Risk = Likelihood × Impact

Likelihood:
- 1 — Unlikely
- 2 — Plausible
- 3 — Likely

Impact:
- 1 — Limited
- 2 — Significant
- 3 — Severe

Risk classification:
- 1–2: Low
- 3–4: Medium
- 6–9: High

Scores are qualitative estimates for the reference lab, not statistical probabilities or CVSS ratings. Mitigated means a control addresses an identified threat under the tested conditions, not that the threat is eliminated. Residual estimates require reconsideration if topology, artifacts, exposure, platform or data sensitivity changes.

## 3. Trust boundaries

| ID | Boundary | Security controls |
|---|---|---|
| TB-01 | Remote administration | SSH keys, restricted forwarding, firewall |
| TB-02 | Linux user and Docker administration | Restricted administrative access; Docker admin remains highly privileged |
| TB-03 | Container and host kernel | Cgroups, namespaces, capability minimization, NoNewPrivs, seccomp, AppArmor, read-only root |
| TB-04 | API and database | Internal network isolation, file-backed credentials and restricted DB role |
| TB-05 | Database and persistent storage | Restricted volume access, backup, restoration and ACL validation |
| TB-06 | Client and API | Authentication, RBAC, ownership, input validation, bounded pagination |
| TB-07 | Runtime and evidence | Host-side Falco, acquisition tooling, evidence access restrictions and integrity manifests |
| TB-08 | Source, CI/build and runtime artifact delivery | Digest-pinned inputs, dependency hashes, isolated CI/job credentials, read-only workflow token, configuration/source/image gates, exact-artifact promotion |

TB-08 makes the previously cross-cutting supply chain concern explicit and maps to THR-10/11 rather than introducing new numerical threat scores. Hosted CI and independent integration projects use disposable credentials; the canonical lab is not a deployment target of the workflow. The API is loopback-only and the database is not directly published.

## 4. Residual risk register

| ID | Threat | Baseline | v1.0 treatment and test basis | Carried-forward residual | Disposition |
|---|---|---|---|---|---|
| THR-01 | Resource exhaustion | 2×3=6 | CPU, memory and PID limits; host/cgroup and policy checks | 1×3=3 | Mitigated; bounded exhaustion remains |
| THR-02 | Database recovery failure | 2×3=6 | Verified isolated logical restore, fingerprints, DB ACL reconciliation, 21 recovery checks, pre-upgrade backup and retained count | 2×3=6 | Residual high risk: local failure domain, no complete independent recovery |
| THR-03 | False report ownership | 2×2=4 | Authenticated identity and ownership binding; authorization tests | 1×2=2 | Mitigated |
| THR-04 | Unauthorized report access | 2×2=4 | Role and classification-based authorization, restrictive DB grants | 1×2=2 | Mitigated |
| THR-05 | Packet capture disclosure | 2×2=4 | Restricted access to private evidence storage and non-public artifacts | 1×2=2 | Mitigated; privileged-host access remains |
| THR-06 | Inconsistent input validation | 2×2=4 | API and SQL constraints, bounded pagination, DB negative tests | 1×2=2 | Mitigated |
| THR-07 | Insufficient accountability | 2×2=4 | Structured authenticated events, bounded logs, Falco JSON and verified marker recovery | 2×2=4 | Partial mitigation; retention/coverage gaps |
| THR-08 | Evidence modification | 1×3=3 | Restricted acquisition storage, manifests and independent verification of 106 RC artifacts | 1×3=3 | Partial mitigation; no independent immutable custody |
| THR-09 | Unauthorized privilege increase | 1×3=3 | Capability restrictions, NoNewPrivs, non-root API, read-only roots and deny privileged model regression | 1×3=3 | Mitigated (scoped prevention/detection); shared kernel residual |
| THR-10 | Supply chain tampering | 1×3=3 | Image digest pinning, hash-locked dependencies, SBOMs, local provenance, pinned/checksum-verified tooling, CI and verified artifact promotion | 1×3=3 | Further treated; unsigned provenance/trusted-builder controls remain |
| THR-11 | Vulnerable dependencies | 1×3=3 | Fresh image scans, exact-artifact fail-closed gates and narrowly bounded exception register | 1×3=3 | Partial mitigation; accepted/not-affected findings require review |
| THR-12 | Unauthorized communication | 1×3=3 | Internal backend, loopback-only API, host firewall; corrected Falco DB-address baseline | 1×3=3 | Mitigated within policy; egress/IPv6/detection scope incomplete |
| THR-13 | Credential disclosure | 1×3=3 | Scoped file-backed secrets and private client tokens; independent temporary credentials in CI | 1×3=3 | Mitigated; token lifecycle gaps remain |
| THR-14 | Administrative privilege misuse | 1×3=3 | Restricted SSH/privileged access, private evidence/host storage and read-only CI repository token permission | 1×3=3 | Mitigated within model; trusted-operator/host compromise remains |

The qualitative v0.5 score is carried forward rather than presented as a newly measured v1.0 score. In particular, the successful local restore does not justify lowering THR-02's High residual classification without addressing the common failure domain. Database vulnerability dispositions are tracked separately in the digest/platform-scoped exception register at `config/security/vulnerability-exceptions.json`; they are not replacements for STRIDE risk assessments.

## 5. Control validation

| Threat | Supporting validation at the tested milestones |
|---|---|
| THR-01 | v0.5 effective cgroups inspected; v1.0 host baseline and Compose policy passed |
| THR-02 | v1.0 isolated logical restoration of 45 reports with matching fingerprints, DB ACL reconciliation and 21/21 recovery checks; 10/10 pre-upgrade backup entries; original 45-count retained after two narrow API promotions |
| THR-03/04 | v0.5 64 authorization assertions; v1.0 candidate/final isolated API integration and restricted database regression |
| THR-05 | v0.5 unauthorized evidence access negative tests; private acquisition/manifest storage retained |
| THR-06 | v1.0 candidate API/SQL suites, explicit 53 pagination and 10 DB privilege checks; final isolated integration passed |
| THR-07 | Structured events and retention baseline; recovered known HTTP event from the RC acquisition |
| THR-08 | Both RC acquisitions completed without reported failures; 49 + 57 artifact hashes independently verified; historical integrity discrepancy retained as an outstanding limitation |
| THR-09 | Scope-specific read-only write prevention, exact-identity runtime checks; rejected privileged synthetic Compose model without deploying it |
| THR-10/11 | Locked/pinned inputs, clean isolated build, local provenance/SBOMs, verified CI/source/config gates, exact identity-bound image gates and final artifact promotion |
| THR-12 | Host and runtime network checks, corrected DB destination, controlled normal DB operation and unexpected loopback detection at RC checkpoint |
| THR-13 | Scoped metadata and real-role database authentication; independent fresh credentials and existing credential-preserving promotion |
| THR-14 | v0.5 restricted access/forwarding regression, least-privilege declared CI token and isolated build runner |

Evidence scope: five exact ID-attributed custom detections and a live read-only prevention test, the controlled negative test, and 106 forensic artifact validations were performed against the RC. The final application version 1.0.0 artifact separately passed local integration, vulnerability gate, live health/readiness/persistence and a targeted identity and CS-R001 attribution check. This is not a repeat of all RC forensic tests on the final image. Detailed engineering journals, raw evidence and operational secrets are retained privately.

## 6. Outstanding risks and limitations

- **THR-01 — Load:** Resource exhaustion remains possible within limits; broad load and concurrency testing was not completed.
- **THR-02 — Recovery:** Backup and original runtime remain in a local failure domain. The isolated post-hardening archive restore passed after explicit DB-level ACL reconciliation; the fresh pre-upgrade archive was verified but not restored again. Off-host recovery, PITR, independent image/credential recovery, and full API operation on the restored dataset remain unproven.
- **THR-07 — Accountability:** Audit coverage is not comprehensive. Bounded local logs can expire before evidence collection; centralized/independent retention is absent.
- **THR-08 — Evidence:** An earlier unexplained historical integrity mismatch remains. New-case manifest verification does not prove historical correctness, authenticity or immunity to a privileged adversary. Preserve private evidence and verify case-level seals.
- **THR-09 — Runtime isolation:** Workloads share the Linux host kernel. No container control proves prevention of every privilege-escalation technique. CS-R005 covers successful writes; live prevention of a write does not prove a denied-attempt alert.
- **THR-10 — Build trust:** Digest pinning, hash-locked dependencies, CI checks and local provenance improve integrity but do not establish a signed, independently trusted builder. SBOM/provenance were established in the supply-chain phase, not asserted regenerated for every final image. Check artifact identity, repository access and final CI; lock regeneration and broader platform validation are future work.
- **THR-11 — Vulnerabilities:** The RC gate matched 33 approved DB exceptions (32 risk accepted, one not affected), with zero unapproved blockers. The separately built final version image passed its local assessment and gate, but the RC's exact counts are not substituted for its scan summary. All existing exceptions expire 2027-01-07 UTC (exclusive). Reassess affected scope, installed versions, upstream fixes and exposure changes; never automatically renew or suppress blockers. This is contextual laboratory risk treatment, not eradication of vulnerabilities.
- **THR-12 — Communication and detection:** Exhaustive egress and routed IPv6 validation remain incomplete. Custom Falco rules match the canonical project label; its fixed DB destination must be checked and updated if the topology changes, and alternative projects are not automatically covered. Sampled normal/positive tests do not measure global false-positive/negative rates or lossless event delivery.
- **THR-13 — Identity lifecycle:** Bearer-token expiration, revocation, credential rotation and centralized secret lifecycle management are future controls. File-backed secrets must remain outside Git.
- **THR-14 — Privileged operators and publication:** Host administrators retain extensive authority. A read-only CI token is not a complete platform audit; branch protection, independent action review and final publication controls require review. A checkout source scan does not prove Git history secret absence.

## 7. Assessment summary

| Risk classification | v0.2 baseline | v0.5 residual estimates carried into v1.0 |
|---|---:|---:|
| High | 2 | 1 |
| Medium | 12 | 9 |
| Low | 0 | 4 |
| Total | 14 | 14 |

The v1.0 treatment and validation review is evidence-based, but the carried-forward numerical scores are not a recalculated statistical risk reduction. The remaining High risk concerns database recovery in a shared local failure domain. Mitigated risks are not eliminated. Any change to external exposure, data sensitivity, runtime topology, vulnerability evidence or delivery architecture requires reassessment.

## 8. Release decision

Local v1.0 operational acceptance is complete for the isolated laboratory: the final assessed image is healthy, application version is 1.0.0, the original database remains in place and report count remained 45. The earlier accepted v0.5 laboratory scope remains the boundary; the existing vulnerability-exception approvals are retained only within their exact documented scope and validity period. This document records the final engineering risk review; it does not create new or renewed exception approvals or authorize use outside the lab.

Before formal publication, confirm the repository and history sanitization review, final source and configuration checks, successful hosted CI against the final documentation-inclusive revision, exact artifact evidence, current exception validity and remaining case-level evidence seals. Retain the documented limitations in the release communication.

Status: **Local engineering and residual-risk review complete; formal publication subject to final release checks.** This is not production readiness.

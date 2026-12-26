# ContainerSentinel — Security Posture

**Milestone:** v1.0.0 — Secure Software Delivery & Final Validation  
**Assessment checkpoint:** December 26, 2026  
**Scope:** Authorized, isolated laboratory using synthetic workloads and data.

This document summarizes controls implemented across the engineering lifecycle and their verified v1.0 status. Results establish scoped laboratory behavior, not production readiness or absence of vulnerabilities.

## Security improvements

| Control | Initial posture | v1.0 treatment / outcome |
|---|---|---|
| Resource limits | Unbounded workloads | CPU, memory and PID limits |
| Capability bounding sets | 14 per container in the original assessment | API: 0, DB: 5 in the hardened baseline |
| Process privilege / filesystem | Broader privileges; writable roots | Non-root API (10001:10001), NoNewPrivs, capability restrictions and read-only roots |
| Network security | Segmented but not fully validated | Internal DB network, loopback-only API, firewall enforcement |
| Administration | Broader privileges | Restricted SSH, forwarding and administrative access |
| API authorization | None | Authenticated RBAC and ownership enforcement |
| Credential handling | Configured environment passwords | Scoped file-backed DB secrets; read-only identity registry and separate private client tokens |
| Input and pagination | Inconsistent constraints / unbounded queries | Strict API/SQL validation, maximum 100 reports/request |
| Database privileges | Excess defaults | Explicit grants and denials, verified using actual restricted role |
| Build inputs | Mutable image tags and unpinned dependencies | Digest-pinned base/DB references and hash-locked Python dependencies; restricted build context |
| Supply chain visibility | Limited artifact inventory/provenance | CycloneDX SBOMs for workload images during assessment and local build provenance |
| Secure delivery | Manual build and checks | Isolated integration runner, least-privilege GitHub Actions workflow, pinned scanner installation and fail-closed gates |
| Image vulnerability management | Earlier comparative findings 947 → 873 (v0.5) | Fresh per-artifact scanning and time-bounded exceptions; final local image gate passed |
| Runtime detection | Baseline/scope assumptions | Six custom Falco rules; corrected DB destination and enhanced container-ID attribution |
| Forensics and logging | Inconsistent evidence access / no explicit log limits | Restricted evidence directory, bounded Docker/journal retention, structured acquisition and hash manifests |
| Database recovery | Restore initially untested | Verified isolated recovery, data fingerprint comparison, explicit DB ACL reconciliation |
| Upgrade discipline | Separate build and deployment steps | Verified backup and rollback image, exact-artifact promotion, live database retained |

The v0.5 comparative finding count is a historical same-scanner-database comparison, not a direct comparison with a later vulnerability database. It is not the current vulnerability total.

## Validation results

### Infrastructure, applications and recovery

| Verification | Result | Scope |
|---|---|---|
| v0.5 applicable hardening objectives | 17/17 addressed or explicitly dispositioned | Historical baseline |
| v0.5 authentication/authorization | 64/64 assertions passed | Historical test baseline |
| Fresh-clone prepared-lab reproduction | Independent credentials, DB initialization and restart persistence verified | Separate project on the same VM |
| Isolated backup recovery | 15/15 input backup manifest entries, 45 report fingerprints matched; 21/21 recovered DB input/privilege checks | Separate recovery database; ACL correction applied |
| Candidate baseline | 8/8 stages completed (initial interruption followed by bounded retry) | Reproduction RC |
| Candidate application/DB suites | All suites passed; 53 pagination checks, 10 privileges explicitly reported | Isolated RC |
| Pre-upgrade recovery checkpoint | 10/10 hash entries verified; archive readable; before/after original report count 45 | Fresh backup not independently restored |
| Live promotion | Exact assessed RC, then final 1.0.0 image promoted; original DB container and count of 45 reports retained | Canonical lab; API-only replacements |
| Final application acceptance | Healthy version 1.0.0, DB connected; final image/UID/GID/project/detection attribution check passed | Final artifact |

### Software supply chain and CI

- Digest pinning, dependency integrity verification, build context review, clean builds and workload SBOM generation completed during v1.0 engineering.
- Source secret and high/critical misconfiguration gate reported zero blockers at the RC checkpoint.
- Scoped resolved Compose configuration passed; a deliberately privileged temporary model was correctly rejected. No privileged workload was deployed.
- Fresh RC artifact assessment reported API 0 blocking findings/0 exceptions and DB 0 blocking findings/33 matching exceptions under the configured policy.
- The version-bumped API was rebuilt in the independent integration runner. The final local integration and identity-bound vulnerability gates passed, and the assessed image was promoted unchanged.
- Hosted CI run #3 passed for the earlier tested release-branch revision. A final documentation-inclusive hosted workflow must pass before publication; local acceptance is not evidence of that later result.

The release gate rejects unapproved Critical findings and unapproved fixable High findings, as well as invalid scans, report/identity errors and mismatched or expired approvals. A passing gate is not a statement that all vulnerabilities were eliminated. The exact final gate logs and exceptions are retained privately.

### Runtime detection and DFIR

| Control / rule | Evidence |
|---|---|
| CS-R001 — unexpected API process | RC alert correlated by exact API ID; targeted final-image attribution check also passed |
| CS-R002 — unexpected DB process | RC alert correlated by DB ID |
| CS-R003 — unexpected API execution identity | RC alert correlated by added container-ID output |
| CS-R004 — protected-file read | RC alert correlated by API ID |
| CS-R005 — successful application-file modification | Live read-only filesystem prevented the attempted write; earlier v0.5 isolated writable fixture validated the success-based rule |
| CS-R006 — unexpected outbound connection | Corrected DB baseline, RC loopback test alert correlated by API ID; normal DB activity produced no attributed custom alerts during the controlled negative test |
| Forensic acquisition | Both RC workloads collected with zero reported failures; 49 API + 57 DB artifacts independently hash-verified (106/106); known API log marker recovered |

The final version bump changed only application version strings. It received its own integration/image gate, health/version/data and targeted runtime identity verification; the complete five-alert and 106-artifact results refer to the earlier live RC, not a second full acquisition against the final image.

## Remaining limitations

- **Vulnerability risk:** the approved DB exception register contains 33 exact-artifact/platform-scoped entries (32 risk accepted, one not affected). The RC gate matched all 33; the final local gate passed. Expiry is 2027-01-07 UTC (exclusive). Reassess on expiry, platform/image/installed-package or exposure changes and upstream fixes. Do not renew automatically. Contextual triage and exceptions are not remediation.
- **Runtime coverage:** custom rules are scoped to the canonical Compose project. CS-R006's expected DB IPv4 address must be reconciled after topology changes. Denied application-file writes are prevented by the read-only root filesystem; a dedicated failed-open detection is not implemented. Coverage, telemetry completeness and false-positive rates are not exhaustive.
- **Build trust:** local build provenance is unsigned, not a trusted-builder attestation. Workload SBOMs were produced during the supply-chain assessment, not claimed to be regenerated for the final version-only image. Lock/build validation is scoped to Linux AMD64/Python 3.13.
- **Recovery and evidence:** logical restoration was tested on an isolated local target and corrected for database-level ACLs. The pre-upgrade archive was subsequently verified for readability and integrity, not fully restored again. Independent host-loss/PITR recovery and off-host evidence protection are not demonstrated. One historical evidence integrity mismatch remains unresolved. SHA-256 manifests verify collected bytes, not independent authenticity.
- **Identity, audit and host trust:** bearer token expiration, revocation, credential rotation, comprehensive audit coverage, centralized immutable logging and defense against a privileged host adversary remain outside the tested scope.
- **Publication controls:** review Git history for sensitive material and the final source scan, confirm final CI success and verify final evidence seals before tagging/publishing. Checkout scanning alone does not establish that Git history is clean.

See [Threat model and residual risk register](threat-model.md) and the [deployment guide](../DEPLOYMENT.md) for treatment constraints and operational procedures. Private evidence and engineering journals are not published.

## Conclusion

v1.0.0 reduces the laboratory's attack surface, retains functional and forensic capabilities, and adds validated secure build and delivery controls. The final application is operational in the canonical laboratory on the exact locally assessed image, while the original DB remained intact. Acceptance is limited to this authorized laboratory and its verified configuration, artifacts and evidence period. Residual risks remain; the validation does not establish production readiness.

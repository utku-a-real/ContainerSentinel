# ContainerSentinel — Kubernetes deployment

- **Release target:** v1.1.0 (Kubernetes Orchestration & Workload Security)
- **Application baseline:** v1.0.0, commit `9a34c05`
- **Scope:** single-node kind laboratory, linux/amd64, Docker-backed node.
- **Validation status:** constituent deployment steps were demonstrated on the original lab on 2026-12-28. This guide consolidates them for a fresh isolated install; an independent end-to-end replay and v1.1.0 publication remain pending.

Docker Compose is still supported. Kubernetes is an additional deployment method for the existing FastAPI application and PostgreSQL database; it does not migrate a Compose database or its credentials.

## 1. Design

```text
Local client    kubectl port-forward (127.0.0.1 only)
       |                   |
       +-------------------+
                 |
           API Service :8000
             /           \
      FastAPI Pod 1   FastAPI Pod 2
             \           /
            DB Service :5432
                    |
           PostgreSQL db-0
                    |
             db-data PVC -> PV
```

The Deployment maintains two stateless API replicas. Services provide a stable DNS name and endpoint selection. The StatefulSet supplies the stable database Pod name; its governing headless Service is separate from the regular DB Service used by the API. PostgreSQL stores its database in a separately created 2 GiB claim on kind's default local-path storage. ConfigMaps carry non-confidential environment variables and initialization scripts; Secrets carry credentials. The API has no database-administrator password mount. The diagram depicts the API Service's in-cluster routing; a port-forward to the Service actually picks one backing Pod.

## 2. Prerequisites and preflight

- A Linux amd64 VM with Docker, kind, kubectl and Python 3; curl for functional checks; Trivy for manifest scanning. The demonstrated environment was Ubuntu with about 7.2 GiB usable RAM, 26 GiB free disk and four logical CPUs. Provide sufficient headroom for the node, image archives and Pods.
- Observed versions: Docker 29.10.1, kind v0.33.0, kubectl v1.38.0 and Kubernetes v1.37.0. Use a compatible kind/kubectl combination and the verified node image below. Follow official [kind installation](https://kind.sigs.k8s.io/docs/user/quick-start/) and [kubectl installation](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/) instructions as appropriate.
- A checkout containing the release candidate's `infra/kubernetes/` and original v1.0 application, SQL, auth provisioning script and tests. The exact approved API and DB image artifacts must be locally available or obtained from a trusted archive or registry. This repository guide does not assume a public registry hosts the approved API artifact.

From the repository root:

```bash
git status --short --branch
git log -1 --oneline
sudo docker version
sudo kind version
kubectl version --client
sudo kind get clusters
sudo docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
free -h
df -h /
```

Keep the existing Compose and Kubernetes installations untouched. The following examples use a fresh named cluster `containersentinel-repro` so an existing `containersentinel` cluster and its data remain isolated. Choose a unique name before running creation commands; the namespace inside each cluster remains `containersentinel`.

## 3. Create a dedicated kind cluster

Run in Bash as your normal account. The demonstrated workflow used sudo for Docker/kind and normal-user kubectl with an explicit protected kubeconfig.

```bash
CLUSTER=containersentinel-repro
CTX="kind-$CLUSTER"
NODE="$CLUSTER-control-plane"
NS=containersentinel
KCFG="$HOME/.kube/$CLUSTER.yaml"
mkdir -p "$HOME/.kube"

# Run the following only if the chosen cluster and config do not exist.
sudo kind get clusters
test ! -e "$KCFG"
```

If the cluster exists or the target kubeconfig already exists, **stop** and choose another fresh name or explicitly inspect the existing cluster. Do not recreate over a database you intend to preserve.

```bash
ROOTCFG=$(sudo mktemp /root/cs-kind-config.XXXXXXXX)
sudo kind create cluster --name "$CLUSTER" \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5 \
  --kubeconfig "$ROOTCFG" --wait 300s
sudo install -m 0600 -o "$(id -u)" -g "$(id -g)" "$ROOTCFG" "$KCFG"
sudo rm -- "$ROOTCFG"
export KUBECONFIG="$KCFG"

kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A
kubectl get --raw='/readyz?verbose'
kubectl get storageclass
```

Expected context: `kind-containersentinel-repro`; expected one Ready node, healthy system workloads and default `standard` storage class with WaitForFirstConsumer. Confirm the context before every mutating step. For a later terminal reset both `KCFG` and `KUBECONFIG` to the dedicated file and verify the context. Do not print or commit the kubeconfig: it contains cluster administrator credentials.

## 4. Verify and import the approved images

Do not infer artifact identity from a mutable tag. The original lab selected:

| Artifact | Historical host identifier | Expected imported amd64 configuration digest |
|---|---|---|
| containersentinel-api:v1.0.0 | sha256:08c6b19ad204be553b66a12498243800d643f8acdafe4339905d6659cdbe8984 | sha256:3790251e15e64c6573faa0267bd43e96343f6391d6c7e5d1464e8d5b10f33094 |
| approved PostgreSQL 17.12 bookworm | sha256:b05ed042e6779f57c6a9b67eb475035c254a7ac8b6dfb1280491aa5bd83da3b8 | sha256:41bd62b1c39c6fc5d2d7d29f684f5a0039f7ffecd215e31a92a807494c201b09 |

A host ID may identify a different kind of OCI object than the platform-specific configuration hash shown by CRI. The imported config digest was checked against the source archive's manifest and configuration bytes. A digest in one column is not interchangeable with one in the other.

The proven PostgreSQL source reference is:

```text
postgres:17.12-bookworm@sha256:b05ed042e6779f57c6a9b67eb475035c254a7ac8b6dfb1280491aa5bd83da3b8
```

If using the original host, inspect the approved local artifacts and assign the dedicated alias:

```bash
sudo docker image inspect containersentinel-api:v1.0.0 \
  --format 'ID={{.Id}} tags={{.RepoTags}} digests={{.RepoDigests}} arch={{.Architecture}}'
sudo docker image inspect sha256:b05ed042e6779f57c6a9b67eb475035c254a7ac8b6dfb1280491aa5bd83da3b8 \
  --format 'ID={{.Id}} tags={{.RepoTags}} digests={{.RepoDigests}} arch={{.Architecture}}'

# Only after confirming the input is the approved PostgreSQL image:
sudo docker tag sha256:b05ed042e6779f57c6a9b67eb475035c254a7ac8b6dfb1280491aa5bd83da3b8 \
  containersentinel-db:k8s-v1.0.0
```

If the exact PostgreSQL image is absent, acquire it by the pinned source reference, not an unpinned version tag. For the API, obtain the approved archive or rebuild from the v1.0.0 source and locked dependencies using the original delivery procedure. A rebuild must be separately validated, and any new artifact identity recorded; do not assume or claim byte-for-byte equivalence. The exact-image replay below assumes the original approved artifacts.

Docker's host image store is separate from the kind node's containerd store. The original direct `kind load docker-image` hit a missing-content-digest error during all-platform import. Export just the intended platform and import the resulting archives instead:

```bash
IMPORT_DIR=$(mktemp -d "$HOME/cs-k8s-import.XXXXXXXX")
sudo docker image save --platform linux/amd64 containersentinel-api:v1.0.0 > "$IMPORT_DIR/api.tar"
sudo docker image save --platform linux/amd64 containersentinel-db:k8s-v1.0.0 > "$IMPORT_DIR/db.tar"
sha256sum "$IMPORT_DIR"/api.tar "$IMPORT_DIR"/db.tar

python3 - "$IMPORT_DIR" <<'PY'
import hashlib
import json
import sys
import tarfile
from pathlib import Path

expected = {
    "api.tar": ("containersentinel-api:v1.0.0",
                "sha256:3790251e15e64c6573faa0267bd43e96343f6391d6c7e5d1464e8d5b10f33094"),
    "db.tar": ("containersentinel-db:k8s-v1.0.0",
               "sha256:41bd62b1c39c6fc5d2d7d29f684f5a0039f7ffecd215e31a92a807494c201b09"),
}
for filename, (tag, digest) in expected.items():
    with tarfile.open(Path(sys.argv[1]) / filename) as archive:
        entries = json.load(archive.extractfile("manifest.json"))
        matches = [e for e in entries if tag in (e.get("RepoTags") or [])]
        if len(matches) != 1:
            raise SystemExit(f"{filename}: expected exactly one matching image")
        actual = "sha256:" + hashlib.sha256(archive.extractfile(matches[0]["Config"]).read()).hexdigest()
        print(filename, tag, actual)
        if actual != digest:
            raise SystemExit(f"{filename}: config digest differs from approved baseline; stop and review")
PY
```

Continue only if both checks passed. A different build needs its own documented approval, not an edited expected digest just to force success.

```bash
sudo kind load image-archive "$IMPORT_DIR/api.tar" --name "$CLUSTER"
sudo kind load image-archive "$IMPORT_DIR/db.tar" --name "$CLUSTER"
sudo docker exec "$NODE" crictl images --no-trunc | grep containersentinel
```

Verify that the two reference names and imported configuration digests match the approved table. Both workload manifests use `imagePullPolicy: Never`; an absent local image should produce a clear failure rather than pull an unintended remote tag.

## 5. Apply namespace and configuration

From the repository root (verify context again):

```bash
kubectl config current-context
kubectl apply -f infra/kubernetes/namespace.yaml
kubectl apply --dry-run=server -f infra/kubernetes/api-config.yaml -f infra/kubernetes/db-config.yaml
kubectl apply -f infra/kubernetes/api-config.yaml -f infra/kubernetes/db-config.yaml
kubectl get configmaps -n "$NS"
```

The API uses `DB_HOST=db`, `DB_NAME=sentinel`, `DB_USER=sentinel_app`. PostgreSQL bootstraps the admin role `sentinel_admin` and reads its password from `/run/secrets/db_admin_password`. ConfigMaps contain a file pointer, not that password.

## 6. Provision independent credentials

**Fresh database only.** Do not replace Secrets with randomly generated values for an already initialized database; password rotation requires database-side changes. Never copy the existing Compose credential files into this installation.

```bash
mkdir -p -m 0700 "$HOME/.config/containersentinel"
K8S_CREDS=$(mktemp -d "$HOME/.config/containersentinel/k8s-lab.XXXXXXXX")

python3 - "$K8S_CREDS" <<'PY'
import os
import secrets
import sys
from pathlib import Path

os.umask(0o077)
base = Path(sys.argv[1])
for name in ("db_admin_password", "db_app_password"):
    with (base / name).open("x") as file:
        file.write(secrets.token_hex(32))
    print("Generated:", name)
PY

# The existing script is HOME-relative and creates files exclusively.
HOME="$K8S_CREDS" python3 scripts/auth/provision-identity.py
K8S_AUTH_DIR="$K8S_CREDS/.config/containersentinel/auth-v050"
ls -ld "$K8S_CREDS" "$K8S_AUTH_DIR"
ls -l "$K8S_CREDS"/db_*_password "$K8S_AUTH_DIR"
```

Record the private `K8S_CREDS` path for later tests. Verify 0700/private directories and 0600 files. The existing script creates four test identities; raw client tokens remain on the host. Do not paste or display file contents.

```bash
kubectl -n "$NS" create secret generic db-app-password \
  --from-file=db_app_password="$K8S_CREDS/db_app_password"
kubectl -n "$NS" create secret generic db-admin-password \
  --from-file=db_admin_password="$K8S_CREDS/db_admin_password"
kubectl -n "$NS" create secret generic api-identities \
  --from-file=identities.json="$K8S_AUTH_DIR/identities.json"
kubectl get secrets -n "$NS"
```

| Secret | Mounted by | Content location inside Pod |
|---|---|---|
| db-app-password | API and DB | /run/secrets/db_app_password |
| db-admin-password | DB only | /run/secrets/db_admin_password |
| api-identities | API only | /app/identities.json |

The three Secret objects are deliberately not part of the Git manifests. Never commit Secret values, generated identity files, client tokens or kubeconfig.

## 7. Initialize storage and PostgreSQL

Review the checked-in init ConfigMap against the existing SQL/shell sources. This command regenerates a reference without changing a running cluster:

```bash
INIT_REF=$(mktemp)
kubectl -n "$NS" create configmap db-init \
  --from-file=10-role.sh=config/postgres/10-role.sh \
  --from-file=10-role.sql.inc=config/postgres/10-role.sql \
  --from-file=20-schema.sql=config/postgres/schema.sql \
  --dry-run=client -o yaml > "$INIT_REF"
diff -u infra/kubernetes/db-init.yaml "$INIT_REF"
rm -- "$INIT_REF"
```

Inspect any differences before proceeding; do not replace files blindly. The role script consumes the mounted app password at runtime. The .sql.inc suffix prevents the official image entrypoint from independently executing the SQL file that the shell script invokes.

```bash
kubectl apply --dry-run=server -f infra/kubernetes/db-init.yaml -f infra/kubernetes/db-pvc.yaml
kubectl apply -f infra/kubernetes/db-init.yaml -f infra/kubernetes/db-pvc.yaml
kubectl get pvc -n "$NS"

kubectl apply --dry-run=server -f infra/kubernetes/db-headless.yaml -f infra/kubernetes/db-statefulset.yaml
kubectl apply -f infra/kubernetes/db-headless.yaml -f infra/kubernetes/db-statefulset.yaml
kubectl rollout status statefulset/db -n "$NS" --timeout=180s
kubectl get statefulset,pods,pvc,svc -n "$NS" -o wide
kubectl logs db-0 -n "$NS" --tail=40
```

A new claim can be Pending until the first consumer is scheduled. Confirm the claim becomes Bound, db-0 reaches Ready, and initial logs show role/schema initialization followed by normal readiness. The StatefulSet declares one database replica, non-root UID/GID 999, a read-only root filesystem, a persistent PGDATA subdirectory and a separate writable memory-backed socket directory. On later Pod recreation an initialized PGDATA is reused and the init scripts are skipped.

Apply the ordinary ClusterIP Service and test application-role authentication through it:

```bash
kubectl apply --dry-run=server -f infra/kubernetes/db-service.yaml
kubectl apply -f infra/kubernetes/db-service.yaml
kubectl get endpointslices -n "$NS" -l kubernetes.io/service-name=db -o wide
kubectl exec db-0 -n "$NS" -- sh -ec '
  PGPASSWORD="$(cat /run/secrets/db_app_password)" PGCONNECT_TIMEOUT=5 \
  psql -h db -U sentinel_app -d sentinel --no-password \
    --set=ON_ERROR_STOP=1 -c "SELECT current_user, current_database();"
'
```

Expected role/database: `sentinel_app | sentinel`. This tests application-role login, not every database privilege.

## 8. Start FastAPI

```bash
kubectl apply --dry-run=server -f infra/kubernetes/api-deployment.yaml -f infra/kubernetes/api-service.yaml
kubectl apply -f infra/kubernetes/api-deployment.yaml
kubectl rollout status deployment/api -n "$NS" --timeout=180s
kubectl apply -f infra/kubernetes/api-service.yaml
kubectl get deployment,rs,statefulset,pods,svc,pvc -n "$NS" -o wide
kubectl get endpointslices -n "$NS" -l kubernetes.io/service-name=api -o wide
```

Expected: Deployment 2/2 Available, StatefulSet 1/1 Ready, both API Pods and db-0 Running, two ready API endpoints, database endpoint and the Bound claim. The API's startup/liveness/readiness probes serve different purposes; readiness must report working database connectivity for a Pod to receive normal Service traffic.

| Workload | Default replicas | CPU request / limit | Memory request / limit |
|---|---:|---|---|
| API | 2 | 100m / 1 CPU per Pod | 128 MiB / 512 MiB per Pod |
| DB | 1 | 250m / 2 CPU | 256 MiB / 1 GiB |

## 9. Verify and run tests

```bash
for pod in $(kubectl get pods -n "$NS" -l app=containersentinel-api -o name); do
  echo "=== $pod ==="
  kubectl exec -n "$NS" "$pod" -- python -c \
    'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/ready", timeout=8).read().decode())'
done
```

Expected for each API Pod: `{"status":"ready","database":"connected"}`.

For a temporary test session use an unused loopback port; 18003 is suggested for a clean replay alongside Compose (18000/18001) and the original Kubernetes lab (18002). Check that it is free first. In terminal A:

```bash
export KUBECONFIG="$HOME/.kube/containersentinel-repro.yaml"
kubectl config current-context
kubectl -n containersentinel port-forward --address 127.0.0.1 svc/api 18003:8000
```

Terminal B, from the same checkout, set the actual private `K8S_CREDS` directory from step 6 (do not use another deployment's credentials). Run:

```bash
curl -fsS http://127.0.0.1:18003/ready
echo
# K8S_CREDS must already hold the actual private directory path from step 6.
(
  set -euo pipefail
  test -n "${K8S_CREDS:-}"
  test -r "$K8S_CREDS/.config/containersentinel/auth-v050/client-tokens.json"
  export HOME="$K8S_CREDS"
  export CS_TEST_REPORTS_URL="http://127.0.0.1:18003/api/v1/reports"
  for test_file in tests/api/*.py; do
    echo "=== $test_file ==="
    timeout -k 5s 180s python3 "$test_file"
  done
)
```

Expected original baseline: authentication 64/64, input 16/16, pagination 53/53. These scripts generate synthetic report fixtures; run on the intended isolated test environment only. The port-forward targets one selected Pod, not balanced connections across both. Once finished, stop the temporary port-forward with Ctrl+C in terminal A. The workloads continue running.

For operations after changing HOME in a new shell, re-export the dedicated KUBECONFIG; do not mistake a localhost:8080 kubectl error for a cluster failure.

## 10. Security verification and review

Inspect declared contexts and actual enforcement:

```bash
kubectl get pods -n "$NS" -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{.spec.securityContext}{"\n"}{.spec.containers[0].securityContext}{"\n"}{.spec.automountServiceAccountToken}{"\n\n"}{end}'
for pod in $(kubectl get pods -n "$NS" -o name); do
  echo "=== $pod ==="
  kubectl exec -n "$NS" "$pod" -- sh -c '
    id
    grep -E "^(Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):" /proc/1/status
    awk '\''$5 == "/" {print "Mount options:", $6}'\'' /proc/1/mountinfo
    cat /sys/fs/cgroup/cpu.max /sys/fs/cgroup/memory.max
    if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then
      echo "[FAIL] automatic token mount exists"; exit 1
    fi
    echo "[PASS] automatic token mount absent"
  '
done
```

Expected API UID/GID 10001, DB 999; capability sets zero, NoNewPrivs 1, seccomp 2 (filter), root filesystem ro, no automatic ServiceAccount token, limits above. Inspect mounted file permissions with stat only, never echo credentials. API should have no admin database Secret; DB PGDATA must be writable by PostgreSQL.

Scan all manifests and retain full results:

```bash
SCAN_DIR=$(mktemp -d "$HOME/cs-k8s-scan.XXXXXXXX")
trivy --version
date -u
sha256sum infra/kubernetes/*.yaml | tee "$SCAN_DIR/manifests.sha256"
(
  set -o pipefail
  trivy config --include-non-failures \
    --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL --ignorefile /dev/null \
    --format json --output "$SCAN_DIR/trivy-k8s.json" infra/kubernetes \
    2>&1 | tee "$SCAN_DIR/trivy-scan.log"
)
python3 - "$SCAN_DIR/trivy-k8s.json" <<'PY'
import json
import sys
from collections import Counter
with open(sys.argv[1]) as f:
    report = json.load(f)
counts = Counter()
for result in report.get("Results", []):
    print(result["Target"], result.get("MisconfSummary"))
    for finding in result.get("Misconfigurations", []):
        if finding.get("Status") == "FAIL":
            counts[finding["Severity"]] += 1
            print(finding["Severity"], finding["ID"], finding["Title"])
print("Raw failure counts:", dict(counts))
PY
```

Historical scan (Trivy 0.77.0, 2026-12-28): 10 YAML files, 689 successful checks and four failures (2 HIGH, 2 LOW; 0 CRITICAL/MEDIUM/UNKNOWN). Findings reviewed:

- KSV-0109 in db-config: password-file path, not a credential.
- KSV-0109 in db-init: shell/SQL runtime password references and PGHOST, not hardcoded values.
- KSV-0020/KSV-0021: PostgreSQL UID/GID 999 below scanner recommendations of >10000, accepted for this isolated lab because the approved image and initialized data use those non-root identities. Reassess if deployment model changes.

Retain original findings and re-evaluate on any manifest change. Do not treat the original numeric counts as a permanent expected output; scan checks change. No confirmed HIGH/CRITICAL finding among the four reviewed, not a guarantee of zero security risks. A fresh release should separately re-evaluate image CVEs and exception expiry when required.

## 11. Lifecycle exercises and final desired state

For an isolated learning environment only:

- Scale the API to 3 and inspect Deployment, ReplicaSet, Pods and EndpointSlice endpoints. Reapply a changed manifest for declarative scaling; a live imperative scale does not update Git.
- Delete only a selected API Pod and watch replacement. Observe a new name/IP and recovery to desired count.
- Send identified independent HTTP requests via the in-cluster Service name `api:8000` and correlate the unique markers with Pod logs. Original sample: 60/60 HTTP 200, distribution 18/21/21 across three Pods.
- Use `kubectl rollout restart deployment/api -n "$NS"` and watch the new ReplicaSet replace old Pods. Original experiment reached 3/3 Ready with new API endpoints.
- Before deliberately recreating db-0, take a secure logical backup, verify archive catalog and record a deterministically ordered report snapshot. Delete only the database Pod; compare new Pod UID, stable name, same bound claim and actual report fingerprint. The original test preserved 31 rows and the exact fingerprint. Do not delete the PVC/PV/namespace to test ordinary Pod recovery.

If scaled to three, return to the repository's declared value of two:

```bash
kubectl apply --dry-run=server -f infra/kubernetes/api-deployment.yaml \
  -o jsonpath='{.spec.replicas}{"\n"}'
# Continue only when this prints 2 and live desired replicas is 3.
kubectl scale deployment/api -n "$NS" --current-replicas=3 --replicas=2
kubectl rollout status deployment/api -n "$NS" --timeout=180s
kubectl get deployment,statefulset,pods,pvc -n "$NS" -o wide
kubectl get endpointslices -n "$NS" -l kubernetes.io/service-name=api -o wide
```

Confirm two healthy API replicas, one healthy DB and same claim. Recheck per-Pod readiness. Use a fresh port-forward if the earlier selected Pod was replaced.

## 12. Troubleshooting

| Symptom | First check |
|---|---|
| kubectl contacts localhost:8080 or wrong cluster | Dedicated kubeconfig and context; explicit export in current terminal |
| Missing content digest during kind image import | Select amd64 with Docker image save and import archive; verify config digests |
| ErrImageNeverPull | Confirm exact names/tags in the kind node's CRI store and image pull policy |
| PVC Pending | WaitForFirstConsumer before DB scheduling is expected; once consumer exists inspect Pod/PVC Events and provisioner |
| Pod Running but not Ready | Probe, logs, Secret key/mount permissions, DB/Service DNS and EndpointSlices |
| DB initialization fails | Inspect logs and configuration; do not delete existing PGDATA to suppress a problem |
| DB authentication failure | Check intended role and matching mounted key; new Secret does not change initialized role password |
| Connection reset in port-forward | Check tunnel and Pods; transient errors are not necessarily application failures; confirm test exit status |
| DB socket chmod warning | Original lab's non-root DB emitted this while initializing/recreating but remained Ready; verify actual socket dir permissions and write access |
| Requests don't reach several backends through port-forward | Expected: selected backing Pod; use in-cluster Service connections for distribution tests |

Useful read-only commands:

```bash
kubectl get events -n "$NS" --sort-by='.lastTimestamp'
kubectl describe pod db-0 -n "$NS"
kubectl get endpointslices -n "$NS" -o wide
sudo docker exec "$NODE" crictl images --no-trunc
```

## 13. Limitations and security model

This is a security engineering laboratory, not a production Kubernetes platform.

- Single kind node; one DB instance; no high availability or cross-node failover, no measured uninterrupted availability during replacement, no production ingress/TLS.
- Local-path storage is node-local. The original lab's standard StorageClass has Delete reclaim policy. Pod persistence is not independent backup recovery or resistance to PVC/node/cluster deletion.
- Namespace and ClusterIP are not network isolation policies. No enforceable network segmentation, cluster-wide PSS or RBAC assessment, network encryption or etcd encryption-at-rest validation was demonstrated.
- Secret mounts are restricted; the administrative kubeconfig and host credential files still require strong protection. The identity registry mounted with subPath is not dynamically refreshed by Secret updates. Rotate credentials through a deliberate application/database procedure.
- UID/GID 999 and inherited supplementary group 101 are lab-specific. PostgreSQL socket directory 3777 is writable within the Pod. Compose log-retention and PID-limit parity were not demonstrated.
- Workload images are verified local artifacts, not immutable remote references in the YAML. A locally retagged or rebuilt image needs identity validation and relevant scan/regression evidence. Manifest scans do not replace image/dependency vulnerability scans.

## 14. Safe retention and teardown

Preserve the original active lab. Stop only temporary foreground port forwards while studying. Kubernetes data persists across ordinary db-0 Pod recreation, not assured across deletion of the kind cluster. Before any destructive cleanup, verify the target cluster name/context, take an off-cluster logical backup and validate recovery as appropriate. Backups, kubeconfig, credentials and image archives are private artifacts; do not stage or commit them.

Only when the owner intentionally wishes to destroy a disposable replay cluster and its local data:

```bash
# DESTRUCTIVE: removes the named kind cluster and its local storage.
# First verify the selected cluster; do not target the main lab.
sudo kind get clusters
# Run explicitly only after backup and confirmation:
# sudo kind delete cluster --name containersentinel-repro
```

Never use broad pruning commands as a substitute for an inventory. An unused image from Docker's perspective may still be important for reproducing the release.

## References

- [kind documentation](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [kind image import known issues](https://kind.sigs.k8s.io/docs/user/known-issues/#unable-to-kind-load-docker-images)
- [Docker image save](https://docs.docker.com/reference/cli/docker/image/save/)
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Storage class binding mode](https://kubernetes.io/docs/concepts/storage/storage-classes/#volume-binding-mode)
- [Trivy KSV-0109](https://avd.aquasec.com/misconfig/avd-ksv-0109), [KSV-0020](https://avd.aquasec.com/misconfig/avd-ksv-0020), [KSV-0021](https://avd.aquasec.com/misconfig/avd-ksv-0021)

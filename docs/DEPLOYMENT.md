# ContainerSentinel — Deployment Guide

**Reference milestone:** v1.0.0 — Secure Software Delivery & Final Validation  
**Scope:** Authorized, isolated laboratory environments and synthetic data.

This guide describes the prepared Linux laboratory, a reproducible workload deployment, a controlled API-only upgrade and a recovery strategy. v1.0 was reproduced from a clean clone in a separate Compose project on the same prepared VM, and the final application image was validated and deployed in the canonical project. This is not a validated from-zero host provisioning procedure or production deployment guide.

## 1. Prerequisites

- Dedicated Ubuntu Server VM (tested allocation: 4 vCPUs, 8 GiB RAM, 80 GiB storage, not minimum requirements).
- Docker Engine, containerd and Compose; API UID/GID 10001, PostgreSQL UID/GID 999 in the reference images.
- Dedicated runtime and evidence filesystems, SSH access, configured host firewall and bounded host/Docker logging.
- Git, curl, OpenSSL, Python 3, jq and Trivy. The assessment used Trivy 0.77.0.
- Falco with modern eBPF, the project rules and JSON/journal output for runtime monitoring. The final sensor validation used Falco 0.45.2.

Reference host settings are in `infra/`. Review them against the actual VM interfaces, storage, SSH restrictions and networking before applying them. A Docker administrator is privileged on this host.

The reference topology uses a loopback-only API and an internal backend network with no published DB port. It retains private runtime credentials and evidence outside the source tree.

## 2. Environment configuration

### 2.1 Database credentials

Compose defaults to the following host files:

| Host file | Owner UID:GID | Mode | Access |
|---|---|---|---|
| `/etc/containersentinel/secrets/db_app_password` | 999:10001 | 0440 | API and DB |
| `/etc/containersentinel/secrets/db_admin_password` | 0:999 | 0440 | DB only |

The parent directory is root-owned mode 0700. These permissions are specific to the reference images and identities.

**Fresh empty lab only:** provision independent credentials without displaying their values. The disposable v1.0 integration/reproduction procedures validated independent credential provisioning with these workload identities; the canonical clean-host provisioning procedure below is not a separate from-zero VM test.

```bash
sudo bash -euo pipefail <<'BASH'
dir=/etc/containersentinel/secrets

for name in db_app_password db_admin_password; do
    if [[ -e "$dir/$name" || -L "$dir/$name" ]]; then
        printf 'Refusing to overwrite existing secret: %s\n' "$name" >&2
        exit 1
    fi
done

umask 077
install -d -o root -g root -m 0700 "$dir"
set -o noclobber
openssl rand -hex 32 > "$dir/db_app_password"
openssl rand -hex 32 > "$dir/db_admin_password"
chown 999:10001 "$dir/db_app_password"
chown 0:999 "$dir/db_admin_password"
chmod 0440 "$dir/db_app_password" "$dir/db_admin_password"
BASH
```

Verify metadata, not secret contents:

```bash
sudo stat -c '%n | UID=%u GID=%g | mode=%a' \
    /etc/containersentinel/secrets \
    /etc/containersentinel/secrets/db_app_password \
    /etc/containersentinel/secrets/db_admin_password
```

**Existing volume:** retain the existing verified database credentials. Generating replacement files does not rotate passwords in an initialized database. Do not delete the volume or rerun initialization to fix authentication. If a fresh provisioning attempt fails partway, review the incomplete state before retrying.

### 2.2 API identity registry

Run identity provisioning as the lab user, only for a fresh identity set:

```bash
python3 scripts/auth/provision-identity.py

sudo install -d -o root -g 10001 -m 0750 /etc/containersentinel/auth

sudo test ! -e /etc/containersentinel/auth/identities.json &&
sudo test ! -L /etc/containersentinel/auth/identities.json &&
sudo install -o root -g 10001 -m 0440 \
    "$HOME/.config/containersentinel/auth-v050/identities.json" \
    /etc/containersentinel/auth/identities.json
```

```bash
sudo stat -c '%n | UID=%u GID=%g | mode=%a' \
    /etc/containersentinel/auth/identities.json
stat -c '%n | UID=%u GID=%g | mode=%a' \
    "$HOME/.config/containersentinel/auth-v050/client-tokens.json"
```

The four identities are Admin, two Contributors and Viewer. The read-only server registry contains token hashes and authorization attributes; the separate plaintext client token file is private, outside Git and mode 0600. The path retains the historical auth-v050 name. Preserve existing identities when upgrading. Token expiration, revocation and automatic rotation are not implemented.

### 2.3 Persistent deployment configuration

The Compose model supports selecting the API image, API host port and external registry/secret files through `CS_API_IMAGE`, `CS_API_PORT`, `CS_IDENTITY_FILE`, `CS_DB_APP_SECRET` and `CS_DB_ADMIN_SECRET`.

**Fresh canonical lab:** use explicit settings because the Compose image fallback retains its historical v0.5 name. Do not overwrite an existing deployment environment file. Do not use the fresh-lab procedure if the canonical project or named data volume already exists.

```bash
ENV_FILE="$HOME/.config/containersentinel/deployment-v100.env"
(
    set -euo pipefail
    umask 077
    mkdir -p "$(dirname "$ENV_FILE")"
    set -o noclobber
    printf '%s\n' \
        'CS_API_IMAGE=containersentinel-api:v1.0.0' \
        'CS_API_PORT=8000' > "$ENV_FILE"
    chmod 0600 "$ENV_FILE"
)
```

From the repository root, define a scoped command used throughout this guide:

```bash
COMPOSE=(
    sudo env
    -u CS_API_IMAGE -u CS_API_PORT
    -u CS_IDENTITY_FILE -u CS_DB_APP_SECRET -u CS_DB_ADMIN_SECRET
    docker compose --project-name containersentinel
    --env-file "$ENV_FILE" -f "$PWD/compose.yaml"
)
```

This explicitly binds the canonical project to its deployment settings. It does not expose secrets. The canonical volume is `containersentinel_pgdata`; the API binds 127.0.0.1:8000 and the DB remains internal. Preserve the environment file after deployment. Plain Compose invocations can resolve a different image or project; use the scoped command consistently.

For a separate reproduction, select a distinct project, image, free loopback port, volume and independently provisioned credential/identity paths outside the source tree. Never reuse the canonical project's data volume or real credentials. The v1.0 reproduction used this mechanism on the same prepared VM.

## 3. Fresh application deployment and security gates

### 3.1 Validate source and configuration

After reviewing the host and provisioning files, run from the repository root. Stop on a failure; do not treat scanner execution errors as successful assessments.

```bash
(
    set -euo pipefail
    "${COMPOSE[@]}" config --quiet
    "${COMPOSE[@]}" config --format json |
        python3 scripts/security/check-compose-policy.py

    SOURCE_CASE=$(mktemp -d)
    bash scripts/security/scan-source.sh "$SOURCE_CASE/reports"
)
```

Keep the source scan reports private; preserve relevant evidence with restricted permissions. Source scanning covers the checked-out material, not the entire Git history. The policy regression intentionally modifies only a model and must reject an invalid privileged configuration; never deploy a privileged container to test the policy.

### 3.2 Build or select and assess the exact images

On a fresh, prepared lab, build the locked API and pull the pinned database artifact (alternatively select an already-built artifact verified by identity):

```bash
(
    set -euo pipefail

    "${COMPOSE[@]}" pull db
    "${COMPOSE[@]}" build --pull --no-cache api

    API_IMAGE=$("${COMPOSE[@]}" config --format json |
        python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["api"]["image"])')
    DB_IMAGE=$("${COMPOSE[@]}" config --format json |
        python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["db"]["image"])')

    sudo docker image inspect --format '{{.Id}}' "$API_IMAGE" "$DB_IMAGE"

    CASE=$(sudo mktemp -d "/srv/evidence/cs-assessment-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXXXX")
    sudo chmod 0700 "$CASE"

    sudo bash scripts/security/scan-images.sh "$CASE/image-scan" "$API_IMAGE" "$DB_IMAGE"

    sudo python3 scripts/security/check-vulnerability-gate.py \
        "$CASE/image-scan" config/security/vulnerability-exceptions.json \
        "$API_IMAGE" "$DB_IMAGE"
)
```

Record the assessed IDs and gate output. The policy blocks unapproved Critical and fixable High findings and fails closed on scanner/identity/report errors. Exceptions are exact-artifact/platform scoped and time-bounded; the 33-entry register from the final review expires on 2027-01-07 UTC (exclusive). Reassess expired approvals, changed artifacts and updated vulnerability intelligence; do not silently add or extend approvals to make a gate pass.

### 3.3 Start the pre-assessed images

Only after the required gates passed, and only against the intended new lab configuration:

```bash
"${COMPOSE[@]}" up -d --no-build --pull never --wait --wait-timeout 90
"${COMPOSE[@]}" ps

sudo docker inspect --format '{{.Name}} {{.Image}}' \
    containersentinel-api-1 containersentinel-db-1
```

Compare the running IDs with the assessed IDs. Both services should be healthy. Do not silently rebuild or pull a different image after assessment.

On a newly initialized volume, PostgreSQL's initialization wrapper provisions roles and schema. Existing volumes retain data/credentials: starting a container does not reapply initialization scripts or migrations. The hardened schema and grants are represented in `config/postgres/schema.sql`; historical migration scripts are under `config/postgres/migrations/`.

## 4. Upgrade, backup and rollback

### 4.1 Pre-upgrade checkpoint

For an existing lab, plan the upgrade before changing source or running workloads:

1. Confirm the original project, running container/image IDs, named volume, mounts and network topology. Preserve the exact previous source/configuration and runtime image under a dedicated local rollback tag.
2. Record existing DB owner/ACLs and report count.
3. Create a root-only backup directory on the dedicated storage, create a logical custom archive and globals export, verify archive readability and record SHA-256 checksums. Keep backup, credentials and evidence out of Git.
4. For a v0.4-or-earlier schema, review and apply only required migrations to the backed-up target, in order and stopping on error. Do not reapply already-applied migrations. The v0.5-to-v1.0 rollout did not require schema migration or credential replacement.

The following example records a canonical logical DB checkpoint. It is deliberately scoped to the canonical DB and original application image, not a general cluster backup. Review before running and retain the previous source snapshot separately.

```bash
BACKUP=$(sudo mktemp -d "/srv/container-data/backups/cs-pre-upgrade-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXXXX")
sudo chmod 0700 "$BACKUP"

sudo bash -s -- "$BACKUP" <<'BASH'
set -euo pipefail
umask 077
cd "$1"
API=containersentinel-api-1
DB=containersentinel-db-1

for C in "$API" "$DB"; do
    test "$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' "$C")" = containersentinel
    test "$(docker inspect --format '{{.State.Health.Status}}' "$C")" = healthy
done

docker inspect --format '{{.Name}} {{.Image}} {{json .Mounts}}' "$API" "$DB" > runtime-metadata.txt

db_admin() {
    docker exec --user 999:999 "$DB" sh -ec '
        export PGPASSWORD="$(cat /run/secrets/db_admin_password)"
        exec "$@"
    ' sh "$@"
}

db_admin psql -X -w -h 127.0.0.1 -U sentinel_admin -d sentinel -Atc \
    'SELECT count(*) FROM reporting.reports;' > reports-before.txt
db_admin psql -X -w -h 127.0.0.1 -U sentinel_admin -d sentinel -c \
    "SELECT datname, pg_get_userbyid(datdba), datacl FROM pg_database WHERE datname='sentinel';" > database-acl.txt

db_admin pg_dump -w -h 127.0.0.1 -U sentinel_admin -d sentinel -Fc > sentinel.dump
db_admin pg_dumpall -w -h 127.0.0.1 -U sentinel_admin --globals-only --no-role-passwords > globals.sql
docker exec -i "$DB" pg_restore --list < sentinel.dump > archive-toc.txt
docker exec -i "$DB" pg_restore --file=/dev/null < sentinel.dump

db_admin psql -X -w -h 127.0.0.1 -U sentinel_admin -d sentinel -Atc \
    'SELECT count(*) FROM reporting.reports;' > reports-after.txt
cmp reports-before.txt reports-after.txt

OLD_ID=$(docker inspect --format '{{.Image}}' "$API")
ROLLBACK_IMAGE="containersentinel-api:rollback-$(basename "$1" | tr '[:upper:]' '[:lower:]')"
docker tag "$OLD_ID" "$ROLLBACK_IMAGE"
printf '%s\n' "$ROLLBACK_IMAGE" > rollback-image-tag.txt
docker image inspect --format '{{.Id}}' "$ROLLBACK_IMAGE" > rollback-image-id.txt
test "$(cat rollback-image-id.txt)" = "$OLD_ID"

sha256sum runtime-metadata.txt reports-before.txt reports-after.txt database-acl.txt \
    sentinel.dump globals.sql archive-toc.txt rollback-image-tag.txt rollback-image-id.txt > SHA256SUMS
sha256sum -c SHA256SUMS
BASH
```

Keep the previous source revision and deployment settings with the private checkpoint. The v1.0 pre-upgrade exercise also preserved the v0.5 source snapshot and verified 10/10 manifest entries. Archive decoding and unchanged count are not a full restore test; the local rollback image tag is not an off-host image archive. Existing credential files remain required.

### 4.2 Promote the verified API artifact

Before changing the active configuration, build/test and scan the intended new artifact independently. Record its image ID, verified source revision and gate output. Tag the **same** assessed image with the intended release image name; never overwrite an existing conflicting image tag without investigation.

Stage a separate environment file with the new API image and the original verified port/credentials, compare the resolved Compose model and mounts to the live deployment, and run the policy. Verify the intended DB image and volume match the existing database. Use this staged configuration for the controlled rollout. For the v0.5-to-v1.0 upgrade, the API alone was replaced:

```bash
# COMPOSE must select the staged, assessed API image and the original canonical project.
"${COMPOSE[@]}" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 api
"${COMPOSE[@]}" ps
```

Check the actual running API image ID, unchanged DB container ID, database report count, expected version, readiness, mounted credentials, identity and runtime monitoring baseline. Persist the staged environment file only after acceptance. The validated v1.0 rollout preserved the original DB container and 45 reports, without removing volumes, rebuilding the assessed artifact, or reinitializing the database.

If any check fails, stop, preserve logs and investigate. Do not recreate the database to fix an API deployment.

### 4.3 Rollback and isolated recovery

If an API-only upgrade fails, select the saved rollback image by its recorded ID and the previous known-good Compose specification and environment. Validate scope, mounts, port and image identity before recreating only the API with the same `--no-deps --no-build --pull never` options. Verify health, data and sensor state after rollback. Do not overwrite the live database to undo an application-only change. A compatible previous source/configuration, local image and original credentials must be retained.

For database recovery, verify the backup manifest and restore into an **independent authorized project/volume and separately named database**, not over live data. For an archive restored into a precreated database, restore schema/data and reconcile database-level ACLs against a separately initialized hardened baseline. Restore roles and credentials deliberately; the globals export excludes passwords. For the tested recovery name `sentinel_recovery`, the following narrowly reconciled database privileges in the isolated recovery target:

```sql
BEGIN;
DO $$
BEGIN
    IF current_database() <> 'sentinel_recovery' THEN
        RAISE EXCEPTION 'Incorrect recovery target';
    END IF;
END
$$;
GRANT CONNECT ON DATABASE sentinel_recovery TO sentinel_app;
REVOKE CONNECT, TEMPORARY ON DATABASE sentinel_recovery FROM PUBLIC;
REVOKE TEMPORARY ON DATABASE sentinel_recovery FROM sentinel_app;
COMMIT;
```

Review actual ownership, schema/table grants, and compare `pg_database.datacl` and effective CONNECT/CREATE/TEMPORARY privileges to the hardened baseline. Run the input and privilege suites on the recovered database as `sentinel_app`, with the intended target explicitly selected. Verify complete report data fingerprints and restart persistence before declaring recovery validated. A NULL database ACL may confer default PUBLIC privileges, not absence of access.

In v1.0 the isolated restore recovered 45 matching report records, and after ACL reconciliation all 21 database checks passed. The later fresh pre-upgrade backup was checked for integrity and readability, not restored again. Host-loss/PITR and end-to-end API exercise against the separately restored database were not demonstrated.

## 5. Application access

From the lab VM:

```bash
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8000/ready
```

Expected: HTTP 200, healthy application version 1.0.0 and database connected.

For an approved workstation, configure its SSH alias for the lab and use a local tunnel:

```bash
ssh -N -L 127.0.0.1:8000:127.0.0.1:8000 -o ExitOnForwardFailure=yes sentinel
```

Swagger is available at `http://127.0.0.1:8000/docs` through this authorized tunnel. Report endpoints require the appropriate bearer token; use the private client token file without printing or committing its contents.

## 6. Validation

### 6.1 Independent functional and security regression

The local integration runner provisions temporary credentials, builds and starts a separately named project, tests the API and database, then cleans up only its disposable resources. It requires a free permitted host port (do not use the live port 8000 or an occupied reproduction port).

```bash
# Choose an unused permitted port, not a live or existing reproduction port.
CS_CI_PORT=18001 bash scripts/ci/run-integration.sh
```

Retain the successful integration log and reported image tag/ID; the runner is not the image vulnerability gate. Assess the retained artifact separately before promotion. The hosted workflow also runs source/configuration and image gates.

For manual regression of an explicitly selected isolated deployment, set its HOME to its private provisioned client-token location (as used when the identities were created), and `CS_TEST_REPORTS_URL` to the intended report endpoint. API suites may create persistent synthetic test data; do not repeat them indiscriminately on the canonical dataset. The legacy `scripts/validate.sh` assumes the canonical project and localhost 8000; it is not a portable harness for alternative deployments. Explicitly validate the selected Compose model, execution UID/GID, health, readiness, host services, storage and evidence mount protections.

DB tests use rollback-scoped fixtures. In the intended isolated project use both SQL suites as the restricted role:

```bash
(
    set -euo pipefail
    for test_file in tests/database/*.sql; do
        "${COMPOSE[@]}" exec -T --user 999:999 db sh -ec '
            export PGPASSWORD="$(cat /run/secrets/db_app_password)"
            exec psql -X -w -h 127.0.0.1 -U sentinel_app -d sentinel -v ON_ERROR_STOP=1
        ' < "$test_file"
    done
)
```

Stop and investigate a failure rather than treating a partially executed loop as success. For the recovered DB, explicitly select its recovery database name. SQL uses stdin intentionally; disable interactive input and bound execution for non-input exec probes.

### 6.2 Runtime monitoring and DFIR

Application startup does not install Falco. Review `config/falco/` and configure the host sensor, modern eBPF, project-specific rules and JSON journal output. The canonical rule scope matches project `containersentinel`. Determine the actual DB backend address; reconcile the CS-R006 expected destination before validating/installing the rules. Validate with the base and local Falco rule files before deployment. Keep the preceding rules for rollback.

Do not relax the read-only root filesystem just to generate a successful-write alert. CS-R005 detects successful write access, while the live hardening test demonstrates prevention; a denied-attempt detector is not implemented. Runtime tests deliberately generate authorized synthetic events.

```bash
systemctl is-active falco-modern-bpf.service
curl -fsS http://127.0.0.1:8765/healthz
```

The existing runtime regression harness assumes the canonical project and its baseline; simple matching on rule names is not enough when multiple containers exist. Establish a journal cursor and compare each alert against the exact target container ID. v1.0 verified five expected alerts and a prevention case against the RC, followed by a targeted identity/CS-R001 check against the final image.

For authorized investigator-initiated collection:

```bash
python3 -B scripts/forensics/acquire.py --help
# After verifying the actual target container:
sudo python3 -B scripts/forensics/acquire.py --container containersentinel-api-1 --tail 200
```

Keep the generated case in restricted evidence storage, inspect reported collection failures and independently run `sha256sum -c SHA256SUMS` in the returned case directory. Do not commit raw evidence; see the [incident response playbook](playbooks/unexpected-container-execution.md).

## 7. Operational commands and precautions

Use the scoped Compose command and persistent environment file to ensure consistent deployment settings.

| Command | Purpose |
|---|---|
| `"${COMPOSE[@]}" ps` | Inspect services |
| `"${COMPOSE[@]}" logs --tail 50 api` | Review application logs privately |
| `"${COMPOSE[@]}" logs --tail 50 db` | Review database logs privately |
| `"${COMPOSE[@]}" stop` / `start` | Controlled halt/start of existing containers |
| `"${COMPOSE[@]}" down` | Remove intended service containers/networks; do not use as a normal upgrade step |

Never run `down -v` against a retained database. Preserve evidence before removing/recreating containers. Review network/SSH policy before changes, revalidate effective security settings after changes, and keep rollback, raw logs, tokens and credentials outside Git. Reference Docker rotation is bounded at 10m × 5 service logs; journal retention is separate and neither provides independent forensic archival.

## 8. Deployment limitations

v1.0 established prepared-lab clean-clone workload reproduction, independent credential and DB initialization, isolated logical recovery (including DB ACL correction), restart persistence, gate-controlled artifact promotion, final 1.0.0 health/readiness and scoped detection/DFIR validation. It did not establish from-zero host automation, off-host recovery, production-grade identity lifecycle, signed build attestation, universal Falco project/network portability or comprehensive event coverage.

See [security posture](security/security-posture.md) and [threat model and residual risks](security/threat-model.md). This guide is the documented reference procedure; validate prerequisites and commands for your intended isolated host rather than treating it as a guarantee of a successful deployment.

#!/usr/bin/env python3

import json
import re
import sys

errors = []


def require(condition, message):
    if not condition:
        errors.append(message)


try:
    config = json.load(sys.stdin)
    services = config["services"]

    require(set(services) == {"api", "db"},
            "Unexpected workload services")

    limits = {
        "api": (1.0, 512 * 1024**2, 64),
        "db": (2.0, 1024**3, 128),
    }

    for name, (cpu, memory, pids) in limits.items():
        service = services[name]

        require(service.get("read_only") is True,
                f"{name}: read-only root filesystem required")

        require(not service.get("privileged", False),
                f"{name}: privileged mode prohibited")

        require("ALL" in service.get("cap_drop", []),
                f"{name}: cap_drop ALL required")

        require(
            any(option in ("no-new-privileges=true",
                           "no-new-privileges:true")
                for option in service.get("security_opt", [])),
            f"{name}: no-new-privileges required",
        )

        require(0 < float(service.get("cpus", 0)) <= cpu,
                f"{name}: invalid CPU limit")

        require(0 < int(service.get("mem_limit", 0)) <= memory,
                f"{name}: invalid memory limit")

        require(0 < int(service.get("pids_limit", 0)) <= pids,
                f"{name}: invalid PID limit")

        for namespace in ("network_mode", "pid", "ipc"):
            require(service.get(namespace) != "host",
                    f"{name}: host {namespace} prohibited")

    api = services["api"]
    db = services["db"]

    require(not api.get("cap_add"),
            "api: added capabilities prohibited")

    require(
        set(db.get("cap_add", [])) ==
        {"CHOWN", "DAC_OVERRIDE", "FOWNER", "SETGID", "SETUID"},
        "db: unexpected capability configuration",
    )

    ports = api.get("ports", [])

    require(
        len(ports) == 1
        and ports[0].get("host_ip") == "127.0.0.1"
        and ports[0].get("target") == 8000,
        "api: loopback-only port publishing required",
    )

    require(not db.get("ports"),
            "db: published host ports prohibited")

    require(
        set(api.get("networks", {})) == {"frontend", "backend"},
        "api: unexpected network membership",
    )

    require(
        set(db.get("networks", {})) == {"backend"},
        "db: unexpected network membership",
    )

    require(config["networks"]["backend"].get("internal") is True,
            "backend: internal network required")

    require(
        re.search(r"@sha256:[0-9a-f]{64}$", db.get("image", "")),
        "db: immutable image reference required",
    )

    require(
        any(volume.get("target") == "/app/identities.json"
            and volume.get("read_only") is True
            for volume in api.get("volumes", [])),
        "api: read-only identity registry required",
    )

except (KeyError, TypeError, ValueError) as exc:
    print(f"[ERROR] Invalid Compose configuration: {exc}")
    sys.exit(2)

for error in errors:
    print(f"[BLOCK] {error}")

if errors:
    sys.exit(1)

print("[PASS] Compose security policy satisfied")

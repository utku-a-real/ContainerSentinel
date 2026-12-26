import argparse
import json
import re
import time

from pathlib import Path
from evidence import EvidenceSession


STATE_TEMPLATE = (
    '{"id":{{json .Id}},'
    '"name":{{json .Name}},'
    '"image":{{json .Image}},'
    '"pid":{{.State.Pid}},'
    '"running":{{.State.Running}},'
    '"started":{{json .State.StartedAt}}}'
)


def process_start(pid):
    data = Path(f"/proc/{pid}/stat").read_text()
    return data.rsplit(")", 1)[1].split()[19]


def main():
    parser = argparse.ArgumentParser(
        description="ContainerSentinel forensic acquisition"
    )

    parser.add_argument("--container", required=True)
    parser.add_argument("--tail", type=int, default=200)

    args = parser.parse_args()

    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*",
                        args.container):
        parser.error("Invalid container identifier")

    if not 1 <= args.tail <= 5000:
        parser.error("Tail must be between 1 and 5000")

    session = EvidenceSession("container-acquisition")
    failures = []
    cutoff = int(time.time())

    def capture(name, command):
        rc, path = session.capture(name, command)

        if rc != 0:
            failures.append(name)

        return rc, path

    def inspect_state(name, target):
        rc, path = capture(name, [
            "docker", "container", "inspect",
            "--format", STATE_TEMPLATE, target
        ])

        if rc != 0:
            raise RuntimeError("Container identification failed")

        return json.loads(path.read_text())

    try:
        state = inspect_state("initial-state", args.container)

        cid = state["id"]
        pid = state["pid"]

        session.record(
            "target_identified",
            container=cid,
            pid=pid,
            cutoff_epoch=cutoff
        )

        # Host context
        capture("host-time", ["date", "-u", "--iso-8601=seconds"])
        capture("host-network", ["ip", "address"])
        capture("host-sockets", ["ss", "-tupna"])

        # Container metadata and persistent artifacts
        rc, mounts_path = capture("container-mounts", [
            "docker", "inspect", "--format", "{{json .Mounts}}", cid
        ])

        capture("container-diff", ["docker", "diff", cid])

        capture("application-logs", [
            "docker", "logs", "--timestamps",
            "--until", str(cutoff), cid
        ])

        capture("application-logs-tail", [
            "docker", "logs", "--timestamps",
            "--tail", str(args.tail), cid
        ])

        # Host runtime journals
        for unit in ("falco-modern-bpf", "docker", "containerd"):
            capture(f"journal-{unit}", [
                "journalctl", "-u", f"{unit}.service",
                "--since", f"@{cutoff - 86400}",
                "--until", f"@{cutoff}",
                "--no-pager", "-o", "export"
            ])

        # Metadata of mounted storage
        if rc == 0:
            mounts = json.loads(mounts_path.read_text())

            for index, mount in enumerate(mounts):
                source = mount.get("Source")

                if source and mount["Type"] in ("bind", "volume"):
                    capture(f"mount-{index}-stat", [
                        "stat", "--", source
                    ])

        # Live acquisition
        current = inspect_state("pre-live-state", cid)

        if not current["running"] or pid <= 0 or current != state:
            failures.append("live-acquisition-unavailable")

            session.record(
                "live_acquisition_skipped",
                reason="Container stopped or identity changed"
            )

        else:
            start_time = process_start(pid)
            proc = f"/proc/{pid}"

            live_commands = {
                "process-tree": [
                    "docker", "top", cid,
                    "-eo", "pid,ppid,uid,gid,comm"
                ],
                "process-status": ["cat", f"{proc}/status"],
                "process-maps": ["cat", f"{proc}/maps"],
                "file-descriptors": ["ls", "-l", f"{proc}/fd"],
                "namespaces": ["ls", "-l", f"{proc}/ns"],
                "mountinfo": ["cat", f"{proc}/mountinfo"],
                "container-sockets": [
                    "nsenter", "--target", str(pid),
                    "--net", "--", "ss", "-tupna"
                ],
                "container-unix-sockets": [
                    "nsenter", "--target", str(pid),
                    "--net", "--", "ss", "-xap"
                ]
            }

            for name, command in live_commands.items():
                if process_start(pid) != start_time:
                    failures.append("process-identity-changed")
                    break

                capture(name, command)

        final = inspect_state("final-state", cid)

        if final != state:
            failures.append("container-state-changed")

        capture("final-workload-health", ["docker", "ps"])

    except Exception as exc:
        failures.append("collector-exception")
        session.record("collector_error", error=str(exc))

    finally:
        session.record(
            "acquisition_summary",
            failures=failures,
            outcome="partial" if failures else "completed",
            limitations=[
                "Live acquisition is not an atomic snapshot",
                "Application log completeness is not guaranteed",
                "Tail acquisition has a different time boundary",
                "No memory checkpoint or physical disk image acquired"
            ]
        )

        session.seal()

        print("Evidence directory:", session.base)
        print("Outcome:", "PARTIAL" if failures else "COMPLETED")
        print("Reported failures:", failures)

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

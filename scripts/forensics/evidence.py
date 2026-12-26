import hashlib
import json
import os
import re
import socket
import subprocess
import tempfile

from datetime import datetime, timezone
from pathlib import Path

def utc_now():
    return datetime.now(timezone.utc).isoformat()

class EvidenceSession:
    def __init__(self, name="acquisition"):
        if os.geteuid() != 0:
            raise PermissionError("Root privileges required")

        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
            raise ValueError("Invalid session name")

        root = Path("/srv/evidence")

        if not os.path.ismount(root):
            raise RuntimeError("Evidence volume is not mounted")

        os.umask(0o077)

        parent = root / "cases"
        parent.mkdir(mode=0o700, exist_ok=True)

        self.base = Path(tempfile.mkdtemp(
            prefix=f"{name}-",
            dir=parent
        ))

        self.raw = self.base / "raw"
        self.metadata = self.base / "metadata"

        self.raw.mkdir()
        self.metadata.mkdir()

        self.record(
            "session_started",
            host=socket.gethostname(),
            collector=os.environ.get("SUDO_USER", "root")
        )

    def record(self, event, **details):
        entry = {
            "timestamp": utc_now(),
            "event": event,
            **details
        }

        with (self.metadata / "acquisition.jsonl").open("a") as f:
            f.write(json.dumps(entry) + "\n")

    def capture(self, name, argv, timeout=60):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
            raise ValueError("Invalid artifact name")

        stdout = self.raw / f"{name}.stdout"
        stderr = self.raw / f"{name}.stderr"

        started = utc_now()

        with stdout.open("xb") as out, stderr.open("xb") as err:
            try:
                result = subprocess.run(
                    argv,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=err,
                    timeout=timeout,
                    check=False
                )
                code = result.returncode

            except subprocess.TimeoutExpired:
                err.write(b"\nCollector: command timed out\n")
                code = 124

            except OSError as exc:
                err.write(str(exc).encode())
                code = 127

        self.record(
            "command_completed",
            artifact=name,
            command=argv,
            started=started,
            finished=utc_now(),
            exit_code=code,
            stdout_bytes=stdout.stat().st_size,
            stderr_bytes=stderr.stat().st_size
        )

        return code, stdout

    def seal(self):
        self.record("session_completed")

        files = sorted(
            p for directory in (self.raw, self.metadata)
            for p in directory.rglob("*")
            if p.is_file()
        )

        manifest = self.base / "SHA256SUMS"

        with manifest.open("x") as f:
            for path in files:
                with path.open("rb") as data:
                    digest = hashlib.file_digest(
                        data, "sha256"
                    ).hexdigest()

                f.write(
                    f"{digest}  {path.relative_to(self.base)}\n"
                )

        for path in files:
            path.chmod(0o400)

        manifest.chmod(0o400)

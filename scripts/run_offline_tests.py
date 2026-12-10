import os
import socket
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def self_test():
    with socket.socket() as server, socket.socket() as client:
        server.bind(("127.0.0.1", 0))
        server.listen()
        client.connect(server.getsockname())
        peer, _ = server.accept()
        peer.close()
    for event, args in (
        ("socket.getaddrinfo", ("guard.invalid", 443, 0, 0, 0)),
        ("socket.connect", (None, ("192.0.2.1", 443))),
    ):
        try:
            sys.audit(event, *args)
        except PermissionError:
            continue
        raise RuntimeError("Offline guard self-test failed")


def main():
    directory = Path(__file__).resolve().parent / "offline"
    with TemporaryDirectory() as temporary:
        log = Path(temporary) / "events"
        env = dict(os.environ)
        env.update(
            CAREERMATCH_DENIAL_LOG=str(log),
            PYTHONPATH=os.pathsep.join(filter(None, (str(directory), env.get("PYTHONPATH")))),
            HF_HUB_OFFLINE="1",
            TRANSFORMERS_OFFLINE="1",
            HF_HUB_DISABLE_TELEMETRY="1",
            MPLBACKEND="Agg",
        )
        subprocess.run(
            [sys.executable, "-m", "scripts.run_offline_tests", "--self-test"],
            env=env,
            check=True,
        )
        if log.read_text(encoding="ascii").splitlines() != ["socket.getaddrinfo", "socket.connect"]:
            raise RuntimeError("Missing offline guard evidence")
        log.write_text("", encoding="ascii")
        result = subprocess.run([sys.executable, "-m", "pytest", *sys.argv[1:]], env=env)
        denied = len(log.read_text(encoding="ascii").splitlines())
        print(f"External network attempts denied: {denied}", flush=True)
        return result.returncode or int(bool(denied))


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        raise SystemExit(main())

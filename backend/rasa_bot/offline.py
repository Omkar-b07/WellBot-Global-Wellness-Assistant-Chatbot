"""Private local launcher. Apply before importing any inference libraries."""
import logging
import os
from pathlib import Path
import runpy
import socket
import sys

LOCAL = {"127.0.0.1", "::1", "localhost", None, ""}


def guard(event, args):
    if event in {"socket.connect", "socket.sendto", "socket.sendmsg", "socket.bind"}:
        address = args[-1]
        if not isinstance(address, tuple):
            return
        host = address[0]
    elif event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"}:
        host = args[0]
    elif event == "socket.getnameinfo":
        host = args[0][0]
    else:
        return
    if isinstance(host, bytes):
        host = host.decode("ascii", "replace")
    if host not in LOCAL:
        raise PermissionError("WellBot allows loopback networking only")


def isolate():
    os.environ.update(RASA_TELEMETRY_ENABLED="false", SANIC_HOST="127.0.0.1",
                      HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      DO_NOT_TRACK="1", SENTRY_DSN="", NO_PROXY="*", no_proxy="*",
                      MPLBACKEND="Agg", TF_CPP_MIN_LOG_LEVEL="2")
    sys.addaudithook(guard)
    # Verify the policy on the same socket path used by the running process.
    with socket.socket() as probe:
        try:
            probe.connect(("192.0.2.1", 443))
        except PermissionError as exc:
            if "WellBot" not in str(exc):
                raise
        else:
            raise RuntimeError("Isolation failed")
    logging.disable(logging.CRITICAL)


if __name__ == "__main__":
    isolate()
    sys.path.insert(0, str(Path.cwd()))
    module = sys.argv.pop(1)
    if module not in ("rasa", "rasa_sdk", "app"):
        raise SystemExit("Expected rasa, rasa_sdk or app")
    if os.getenv("WELLBOT_TEST_OBSERVER"):
        from observer import start
        start(module)
    runpy.run_module(module, run_name="__main__", alter_sys=True)

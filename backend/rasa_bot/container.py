"""Local Compose entrypoint. Keep all model and tracker state inside the network."""
import hashlib
import logging
import os
from pathlib import Path
import runpy
import shutil
import sys
import time

MODEL = Path("/model/wellbot-v3.tar.gz")
DIGEST = "08c37a9c0ebefb2f0c99205ab607da57bd61ec8f1c92e72b6decf1eb938c3d10"


def measure_load():
    # Opt-in benchmark observer on the pinned Rasa version. Never record arguments.
    from rasa.core.agent import Agent
    original = Agent.load_model

    def timed(self, *args, **kwargs):
        start = time.monotonic()
        result = original(self, *args, **kwargs)
        Path("/tmp/model-seconds").write_text(str(time.monotonic() - start))
        return result

    Agent.load_model = timed


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    if sys.argv[1] == "actions":
        encoder = Path("/opt/optional/concepts-v1.json")
        if os.getenv("WELLBOT_SEMANTIC") == "1" and encoder.is_file():
            shutil.copyfile(encoder, "/app/models/concepts-v1.json")
        sys.argv = ["rasa_sdk", "--actions", "actions", "--port", "5055"]
        runpy.run_module("rasa_sdk", run_name="__main__")
    else:
        if hashlib.sha256(MODEL.read_bytes()).hexdigest() != DIGEST:
            raise SystemExit("Refusing model. Expected the verified WellBot V3 archive.")
        if os.getenv("WELLBOT_MEASURE_STARTUP") == "1":
            measure_load()
        sys.argv = ["rasa", "run", "--model", str(MODEL), "--credentials", "credentials.yml",
                    "--endpoints", "endpoints.docker.yml", "--interface", "0.0.0.0", "--port", "5005"]
        runpy.run_module("rasa", run_name="__main__")

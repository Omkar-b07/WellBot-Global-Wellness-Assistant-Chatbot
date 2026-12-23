"""Exercise source in a temporary fixture tree without reading private inputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    with TemporaryDirectory(prefix="wellbot-fixtures-") as tmp:
        target = Path(tmp)

        def copy(source, dest=None):
            path = target / (dest or source)
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / source, path)

        for sub, pattern in [
            ("backend/web_api", "*.py"),
            ("backend/web_api/migrations", "**/*.py"),
            ("backend/web_api/tests", "*.py"),
            ("backend/rasa_bot/actions", "*.py"),
            ("frontend/templates", "*.html"),
            ("frontend/static", "**/*.css"),
            ("frontend/static", "**/*.js"),
        ]:
            for source in (ROOT / sub).glob(pattern):
                copy(source.relative_to(ROOT))
        for file in (
            "backend/web_api/migrations/alembic.ini",
            "backend/web_api/migrations/script.py.mako",
            "backend/rasa_bot/domain.yml",
            "frontend/index.html",
            "frontend/node_modules/chart.js/dist/chart.umd.js",
            "frontend/node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
            "evaluation/dataset.py",
            "evaluation/validate.py",
        ):
            copy(file)
        copy("fixtures/catalog.csv", "backend/web_api/health_knowledge.csv")
        copy("fixtures/terms.json", "backend/rasa_bot/actions/aliases.json")
        copy("fixtures/en.yml", "backend/rasa_bot/data/nlu.yml")
        copy("fixtures/hi.yml", "backend/rasa_bot/data/hi/nlu.yml")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("WELLBOT_", "FLASK_"))
               and k not in {"PYTHONPATH", "DATABASE_URL", "SECRET_KEY", "JWT_SECRET_KEY"}}
        env.update(APP_ENV="development", WELLBOT_PREVIEW="0", WELLBOT_SEMANTIC="0")
        subprocess.run([sys.executable, "-m", "pytest", "-q", "--basetemp=pytest-scratch", "backend/web_api/tests"],
                       cwd=target, env=env, check=True)


if __name__ == "__main__":
    main()

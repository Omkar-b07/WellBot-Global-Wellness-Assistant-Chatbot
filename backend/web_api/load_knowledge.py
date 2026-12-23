"""Compatibility entry point. Prefer flask --app app seed-knowledge."""
if __name__ == "__main__":
    from flask.cli import ScriptInfo
    from app import app

    app.cli.main(args=["seed-knowledge"], prog_name="flask", obj=ScriptInfo(create_app=lambda: app))

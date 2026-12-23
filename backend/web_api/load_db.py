"""Compatibility entry point. Prefer flask --app app import-wellness."""
if __name__ == "__main__":
    from flask.cli import ScriptInfo
    from app import app

    app.cli.main(args=["import-wellness"], prog_name="flask", obj=ScriptInfo(create_app=lambda: app))

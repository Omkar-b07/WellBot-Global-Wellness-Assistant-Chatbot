import os
from pathlib import Path

from rasa_sdk import Action
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

from .dialogue import reply_language, system
from .routing import route
from .semantic import LocalIndex


class ActionQueryKnowledgeBase(Action):
    def __init__(self):
        default = Path(__file__).resolve().parents[2] / "web_api/project.db"
        path = os.getenv("WELLBOT_DB_PATH", str(default)).replace("\\", "/")
        url = os.getenv("WELLBOT_DATABASE_URL") or f"sqlite:///{path}"
        if not url.startswith("sqlite:///") or url[10:].startswith("//") or "\\" in url or "?" in url:
            raise ValueError("Expected a local SQLite database")
        self.db_engine = create_engine(url, hide_parameters=True)
        self.preview = (os.getenv("APP_ENV", "").lower() == "development"
                        and os.getenv("WELLBOT_PREVIEW") == "1")
        self.measure = self.preview and bool(os.getenv("WELLBOT_TEST_OBSERVER"))
        self.index = LocalIndex() if os.getenv("WELLBOT_SEMANTIC") == "1" else None

    def name(self):
        return "action_query_knowledge_base"

    def run(self, dispatcher, tracker, domain):
        message = tracker.latest_message
        try:
            with self.db_engine.connect() as conn:
                answer, metadata = route(conn, message, tracker.events, index=self.index,
                                         preview=self.preview, measure=self.measure)
        except SQLAlchemyError:
            language = reply_language(message)
            intent = (message.get("intent") or {}).get("name")
            answer, metadata = system("failure", language, intent)
        dispatcher.utter_message(text=answer, json_message={"wellbot": metadata})
        return []

"""Static replay only. No account, database, chat or analytics handlers."""
from pathlib import Path
from flask import Flask, jsonify, send_from_directory

DIST = Path(__file__).resolve().parents[1] / "frontend/dist/tour"
if not DIST.is_dir():
    DIST = Path(__file__).resolve().parent.parent.parent / "frontend/public/tour"
app = Flask(__name__, static_folder=None)


@app.after_request
def headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'none'; style-src 'self'; "
        "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
    return response


@app.get("/")
@app.get("/demo")
def sample():
    return send_from_directory(DIST, "index.html")


@app.get("/<any('index.html','tour.css','tour.js','traces.js','inter.woff2','fraunces.woff2',"
         "'noto-sans-devanagari.woff2','leaf.svg','valley.svg','NOTICES.txt','favicon.svg'):name>")
def asset(name):
    return send_from_directory(DIST, "leaf.svg" if name == "favicon.svg" else name)


@app.get("/health")
def health():
    return jsonify(status="ok")

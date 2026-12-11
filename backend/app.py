"""TrapLens web layer. Only handles HTTP: parse, validate, call, reply.
It never reads, stores or logs what users paste, and never opens links."""
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory

from config import MAX_UPLOAD_BYTES
from qr import QRReadError, decode_qr
from scoring import check_link, check_message, check_qr
from validation import ValidationError, validate_check_request, validate_qr_request

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES

    @app.after_request
    def safe_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"  # replies are never cached
        return resp

    @app.post("/api/check")
    def check():
        data = request.get_json(silent=True)  # bad JSON -> None -> 400 below
        try:
            input_type, content = validate_check_request(data)
            checker = check_message if input_type == "message" else check_link
            return jsonify(checker(content))
        except ValidationError as exc:
            return jsonify(error=str(exc)), 400

    @app.post("/api/check-qr")
    def check_qr_route():
        try:
            image, expecting_money = validate_qr_request(request.form, request.files)
            return jsonify(check_qr(decode_qr(image), expecting_money))
        except (ValidationError, QRReadError) as exc:
            return jsonify(error=str(exc)), 400

    @app.get("/")
    def index():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.get("/<path:name>")
    def static_files(name):
        if name.startswith("api/"):  # never serve files for API paths
            abort(404)
        return send_from_directory(FRONTEND_DIR, name)

    # Clean JSON errors, with fixed text: never echo user input back.
    @app.errorhandler(404)
    def not_found(_e):
        return jsonify(error="Not found."), 404

    @app.errorhandler(405)
    def bad_method(_e):
        return jsonify(error="Method not allowed."), 405

    @app.errorhandler(413)
    def too_big(_e):
        return jsonify(error="Upload too large (max 5 MB)."), 413

    @app.errorhandler(500)
    def server_error(_e):
        return jsonify(error="Something went wrong on our side."), 500

    return app


if __name__ == "__main__":
    # debug=False: the debugger page can leak request details.
    create_app().run(port=5000, debug=False)

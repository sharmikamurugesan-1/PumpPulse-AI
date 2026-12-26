"""Flask AI microservice application factory."""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from flask import Flask, jsonify

from .api.routes import api

load_dotenv()


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False
    app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("FLASK_MAX_CONTENT_LENGTH", 10 * 1024 * 1024))

    log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    app.register_blueprint(api, url_prefix="/api/v1")

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "not_found", "message": "Requested endpoint does not exist."}), 404

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return jsonify({"error": "method_not_allowed", "message": "HTTP method not allowed."}), 405

    @app.errorhandler(413)
    def payload_too_large(_err):
        return jsonify({"error": "payload_too_large", "message": "Request payload exceeds size limit."}), 413

    return app

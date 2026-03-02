import os
import logging
from flask import Flask, redirect, url_for, jsonify
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flasgger import Swagger
from config import get_config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_app():
    """Flask application factory."""
    app = Flask(__name__)
    config = get_config()

    app.secret_key = config.FLASK_SECRET_KEY

    # CORS
    CORS(app, supports_credentials=True, resources={
        r"/api/*": {"origins": "*"}
    })

    # Rate Limiting
    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=["200 per day", "50 per hour"]
    )

    # Swagger / OpenAPI
    swagger_config = {
        "headers": [],
        "specs": [
            {
                "endpoint": "apispec",
                "route": "/apispec.json",
                "rule_filter": lambda rule: True,
                "model_filter": lambda tag: True,
            }
        ],
        "static_url_path": "/flasgger_static",
        "swagger_ui": True,
        "specs_route": "/apidocs/"
    }
    swagger_template = {
        "info": {
            "title": "Task Manager API",
            "description": "Cloud-Based Task Assignment & Notification System",
            "version": "1.0.0"
        },
        "securityDefinitions": {
            "Bearer": {
                "type": "apiKey",
                "name": "Authorization",
                "in": "header",
                "description": "JWT Authorization header. Example: 'Bearer {token}'"
            }
        }
    }
    Swagger(app, config=swagger_config, template=swagger_template)

    # Register Blueprints
    from auth.routes import auth_bp
    from tasks.routes import tasks_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(tasks_bp)

    # ─── ROOT & HEALTH ──────────────────────────────────────────────

    @app.route('/')
    def index():
        """Redirect to login page."""
        return redirect(url_for('auth.login_page'))

    @app.route('/health')
    def health_check():
        """
        Health check endpoint.
        ---
        tags:
          - System
        responses:
          200:
            description: System is healthy
        """
        return jsonify({
            'status': 'healthy',
            'service': 'Task Manager API',
            'version': '1.0.0'
        }), 200

    # ─── ERROR HANDLERS ─────────────────────────────────────────────

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'error': 'Resource not found'}), 404

    @app.errorhandler(429)
    def rate_limit_exceeded(e):
        return jsonify({'error': 'Rate limit exceeded. Please try again later.'}), 429

    @app.errorhandler(500)
    def internal_error(e):
        logger.error(f"Internal server error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

    return app


if __name__ == '__main__':
    app = create_app()
    config = get_config()
    logger.info(f"Starting Task Manager on port {config.APP_PORT}")
    app.run(
        host='0.0.0.0',
        port=config.APP_PORT,
        debug=config.DEBUG if hasattr(config, 'DEBUG') else False
    )

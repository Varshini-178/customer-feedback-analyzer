"""Route groups (Flask blueprints)."""
from routes.analysis_routes import analysis_bp
from routes.export_routes import export_bp
from routes.main_routes import main_bp


def register_blueprints(app):
    app.register_blueprint(main_bp)
    app.register_blueprint(analysis_bp)
    app.register_blueprint(export_bp)

"""
app/__init__.py — Factory de Flask.

Sin SQLAlchemy: el esquema vive en PostgreSQL (DDL ya ejecutado).
El backend se conecta con psycopg2 y pymongo directamente.
"""
from flask import Flask, render_template
from dotenv import load_dotenv

load_dotenv()


def create_app():
    app = Flask(__name__)

    # ── Ruta principal — sirve el frontend ────────────────────
    @app.route("/")
    def index():
        return render_template("index.html")

    # ── Registrar blueprints ───────────────────────────────────
    from app.routes.casa_routes       import casa_bp
    from app.routes.personaje_routes  import personaje_bp
    from app.routes.prediccion_routes import prediccion_bp
    from app.routes.planeta_routes    import planeta_bp
    from app.routes.reporte_routes    import reporte_bp
    from app.routes.imperio_routes    import imperio_bp

    app.register_blueprint(casa_bp,       url_prefix="/api")
    app.register_blueprint(personaje_bp,  url_prefix="/api")
    app.register_blueprint(prediccion_bp, url_prefix="/api")
    app.register_blueprint(planeta_bp,    url_prefix="/api")
    app.register_blueprint(reporte_bp,    url_prefix="/api")
    app.register_blueprint(imperio_bp,    url_prefix="/api")

    return app

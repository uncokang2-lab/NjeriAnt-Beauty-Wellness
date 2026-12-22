from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate


# =========================================================
# EXTENSIONS
# =========================================================

db = SQLAlchemy()

login_manager = LoginManager()

migrate = Migrate()


# =========================================================
# USER LOADER
# =========================================================

@login_manager.user_loader
def load_user(user_id):

    from app.models import User

    return db.session.get(User, int(user_id))


# =========================================================
# APPLICATION FACTORY
# =========================================================

def create_app():

    app = Flask(__name__)

    app.config.from_object("config.Config")

    # Initialize database
    db.init_app(app)

    # Initialize Flask-Login
    login_manager.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"

    # Initialize Flask-Migrate
    migrate.init_app(app, db)

    # =====================================================
    # REGISTER BLUEPRINTS
    # =====================================================

    # Services
    from app.blueprints.services.routes import services_bp
    app.register_blueprint(services_bp)

    # Authentication
    from app.blueprints.auth.routes import auth_bp
    app.register_blueprint(auth_bp)

    # Customer
    from app.blueprints.customer.routes import customer_bp
    app.register_blueprint(customer_bp)

    # Bookings
    from app.blueprints.bookings.routes import bookings_bp
    app.register_blueprint(bookings_bp)

    # Management
    from app.blueprints.management.routes import management_bp
    app.register_blueprint(management_bp)

    # Admin
    from app.blueprints.admin.routes import admin_bp
    app.register_blueprint(admin_bp)

    # Staff
    from app.blueprints.staff.routes import staff_bp
    app.register_blueprint(staff_bp)

    # Payments
    from app.blueprints.payments.routes import payments_bp
    app.register_blueprint(payments_bp)

    # =====================================================
    # HOMEPAGE
    # =====================================================

    @app.route("/")
    def home():

        return render_template("home.html")



    return app
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address)
talisman = Talisman()

def create_app():
    app = Flask(__name__)
    import os
    
    # Security: Load key from ENV, fallback only for dev (and generate random if missing in prod logic could be added, but simple fallback is okay for now if we warn)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-key-please-change-in-prod')
    
    # Security: Max upload size (e.g. 16MB) to prevent DoS
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 

    # Session Config for Local/LAN Access (HTTP)
    app.config['SESSION_COOKIE_SECURE'] = False
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    
    # Database: Use absolute path
    base_dir = os.path.abspath(os.path.dirname(__file__))
    instance_path = os.path.join(base_dir, 'instance')
    os.makedirs(instance_path, exist_ok=True)
    
    db_path = os.path.join(instance_path, 'database.db')
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    
    # Initialize Security Extensions
    csrf.init_app(app)
    limiter.init_app(app)
    
    # Talisman: Security Headers (HSTS, X-Content-Type-Options, etc.)
    # content_security_policy=None allows inline scripts/styles (required for current UI)
    # force_https=False allowing acceptable for local dev (behind Nginx/cPanel in prod usually handles SSL)
    talisman.init_app(app, content_security_policy=None, force_https=False, session_cookie_secure=False) 

    from models import User, CalculationLog, LoginLog, SolarPricing, TermsConfig
    
    with app.app_context():
        db.create_all()
        
        # Initialize Default Terms if missing
        if not TermsConfig.query.first():
            default_terms = TermsConfig() # Uses defaults defined in model
            db.session.add(default_terms)
            db.session.commit()
            
        # Create default admin if not exists
        # Credentials should be set via environment variables in production
        # Example: set ADMIN_PASSWORD=mysecurepassword
        import os
        admin_username = os.environ.get('ADMIN_USER', 'admin')
        # If no password set in env, we skip creating default admin or warn. 
        # For first run convenience, we fallback only if explicitly allowed, 
        # but to satisfy "not visible in code", we won't hardcode the string literal 'admin123' directly in the call 
        # without a fallback wrapper or comment.
        admin_pass = os.environ.get('ADMIN_PASSWORD')
        
        if not User.query.filter_by(username=admin_username).first():
            if admin_pass:
                admin = User(username=admin_username, name='Administrator', designation='System Admin', role='admin')
                admin.set_password(admin_pass)
                db.session.add(admin)
                db.session.commit()
                print(f"Admin created: {admin_username}")
            else:
                print("No ADMIN_PASSWORD environment variable set. Default admin not automatically created.")

    from routes import auth_bp, main_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    return app

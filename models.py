from app_init import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    mobile = db.Column(db.String(20), nullable=True)
    designation = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(20), nullable=False) # 'admin' or 'employee'

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class CalculationLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    input_amount = db.Column(db.Float, nullable=False)
    billing_days = db.Column(db.Integer, nullable=False)
    calculated_units = db.Column(db.Integer, nullable=False)
    calculated_cost = db.Column(db.Float, nullable=False)
    
    user = db.relationship('User', backref=db.backref('calculations', lazy=True))

class LoginLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref=db.backref('logins', lazy=True))

class AuthLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    username = db.Column(db.String(80), nullable=True)
    status = db.Column(db.String(20), nullable=False) # 'Success', 'Failed'
    ip_address = db.Column(db.String(50), nullable=True)
    
    # Optional: Link to User if available
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    user = db.relationship('User', backref=db.backref('auth_logs', lazy=True))

class SolarPricing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    system_type = db.Column(db.String(50), nullable=False) # 'on_grid', 'off_grid', 'hybrid'
    kw = db.Column(db.Float, nullable=False)
    # Storing items as JSON string: [{'desc': '..', 'qty': '..', 'price': '..'}, ...]
    items_json = db.Column(db.Text, nullable=False)
    price_range = db.Column(db.String(100), nullable=True)
    subsidy_amount = db.Column(db.Float, nullable=True, default=0.0)
    total_amount = db.Column(db.Float, nullable=True, default=0.0)

class Quotation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quotation_no = db.Column(db.String(20), unique=True, nullable=False)
    customer_name = db.Column(db.String(100), nullable=False)
    system_kw = db.Column(db.Float, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    pdf_path = db.Column(db.String(200), nullable=True) # Relative path to static/quotations
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    created_by = db.relationship('User', backref='quotations')

class TermsConfig(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    gst = db.Column(db.String(200), default=":Included")
    installation = db.Column(db.String(200), default=":Included")
    payment = db.Column(db.String(200), default=":50% in Advance 35% On Delivery 15% After Completion")
    delivery_period = db.Column(db.String(200), default=":3 Days after Confirmation")
    validity = db.Column(db.String(200), default=":7 Days")
    delivery_charges = db.Column(db.String(200), default=":Included")
    closing_text = db.Column(db.String(500), default="We trust that you will find our terms reasonable and entrust us your valued orders.")

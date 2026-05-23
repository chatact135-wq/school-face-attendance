import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from dotenv import load_dotenv

load_dotenv()
db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'admin_login'


def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-change-me')
    db_url = os.getenv('DATABASE_URL', 'sqlite:///school_attendance.db')
    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = db_url
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads', 'teachers')
    app.config['FACE_THRESHOLD'] = float(os.getenv('FACE_CONFIDENCE_THRESHOLD', '70'))
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(os.path.join(app.root_path, '..', 'exports'), exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    from .routes import register_routes
    register_routes(app)
    with app.app_context():
        db.create_all()
    return app

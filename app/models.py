from datetime import datetime, date
from flask_login import UserMixin
from . import db, login_manager

class Admin(UserMixin):
    id = 1

@login_manager.user_loader
def load_user(user_id):
    return Admin() if str(user_id) == '1' else None

class Teacher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(160), unique=True, nullable=False)
    employee_id = db.Column(db.String(80), unique=True, nullable=True)
    subject = db.Column(db.String(120), nullable=True)
    image_filename = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teacher.id'), nullable=False)
    teacher = db.relationship('Teacher', backref='attendance_records')
    attendance_date = db.Column(db.Date, default=date.today, index=True)
    sign_in_time = db.Column(db.DateTime, nullable=True)
    sign_out_time = db.Column(db.DateTime, nullable=True)
    sign_in_confidence = db.Column(db.Float, nullable=True)
    sign_out_confidence = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(40), default='Open')
    notes = db.Column(db.String(255), nullable=True)

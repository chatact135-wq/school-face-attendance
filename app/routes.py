import os
from datetime import datetime, date, time
from io import BytesIO
import pandas as pd
from flask import render_template, request, redirect, url_for, flash, jsonify, send_file, current_app
from flask_login import login_user, logout_user, login_required
from werkzeug.security import check_password_hash, generate_password_hash
from . import db
from .models import Admin, Teacher, Attendance
from .face_engine import save_uploaded_teacher_image, recognize


def register_routes(app):
    @app.route('/')
    def index():
        return render_template('teacher_portal.html')

    @app.route('/admin/login', methods=['GET', 'POST'])
    def admin_login():
        if request.method == 'POST':
            username = request.form.get('username', '')
            password = request.form.get('password', '')
            env_user = os.getenv('ADMIN_USERNAME', 'admin')
            env_pass = os.getenv('ADMIN_PASSWORD', '1234')
            ok = username == env_user and (password == env_pass or check_password_hash(generate_password_hash(env_pass), password))
            if ok:
                login_user(Admin())
                return redirect(url_for('admin_dashboard'))
            flash('Invalid admin username or password.', 'danger')
        return render_template('admin_login.html')

    @app.route('/admin/logout')
    @login_required
    def admin_logout():
        logout_user()
        return redirect(url_for('admin_login'))

    @app.route('/admin')
    @login_required
    def admin_dashboard():
        teachers = Teacher.query.order_by(Teacher.full_name).all()
        today = date.today()
        total = len(teachers)
        signed_in = Attendance.query.filter_by(attendance_date=today).filter(Attendance.sign_in_time.isnot(None)).count()
        signed_out = Attendance.query.filter_by(attendance_date=today).filter(Attendance.sign_out_time.isnot(None)).count()
        open_records = Attendance.query.filter_by(attendance_date=today).filter(Attendance.sign_in_time.isnot(None), Attendance.sign_out_time.is_(None)).count()
        recent = Attendance.query.order_by(Attendance.id.desc()).limit(20).all()
        return render_template('admin_dashboard.html', teachers=teachers, total=total, signed_in=signed_in, signed_out=signed_out, open_records=open_records, recent=recent)

    @app.route('/admin/teacher/add', methods=['POST'])
    @login_required
    def add_teacher():
        full_name = request.form.get('full_name', '').strip()
        employee_id = request.form.get('employee_id', '').strip() or None
        subject = request.form.get('subject', '').strip() or None
        photo = request.files.get('photo')
        if not full_name or not photo:
            flash('Teacher name and photo are required.', 'danger')
            return redirect(url_for('admin_dashboard'))
        try:
            filename = save_uploaded_teacher_image(photo, current_app.config['UPLOAD_FOLDER'], full_name)
            teacher = Teacher(full_name=full_name, employee_id=employee_id, subject=subject, image_filename=filename)
            db.session.add(teacher)
            db.session.commit()
            flash(f'{full_name} was added successfully and face profile is ready.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(str(e), 'danger')
        return redirect(url_for('admin_dashboard'))

    @app.route('/admin/teacher/<int:teacher_id>/delete', methods=['POST'])
    @login_required
    def delete_teacher(teacher_id):
        teacher = Teacher.query.get_or_404(teacher_id)
        try:
            path = os.path.join(current_app.config['UPLOAD_FOLDER'], teacher.image_filename)
            if os.path.exists(path):
                os.remove(path)
            db.session.delete(teacher)
            db.session.commit()
            flash('Teacher deleted.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(str(e), 'danger')
        return redirect(url_for('admin_dashboard'))

    @app.route('/api/attendance', methods=['POST'])
    def api_attendance():
        payload = request.get_json(force=True)
        action = payload.get('action')
        image = payload.get('image')
        if action not in ['sign_in', 'sign_out'] or not image:
            return jsonify({'ok': False, 'message': 'Invalid request.'}), 400
        teachers = Teacher.query.order_by(Teacher.id).all()
        teacher_id, score, err = recognize(image, teachers, current_app.config['UPLOAD_FOLDER'])
        if err:
            return jsonify({'ok': False, 'message': err}), 422
        threshold = current_app.config['FACE_THRESHOLD']
        if score < threshold:
            return jsonify({'ok': False, 'message': f'Face did not match confidently enough. Score: {score:.1f}%'}), 403
        teacher = Teacher.query.get(teacher_id)
        today = date.today()
        record = Attendance.query.filter_by(teacher_id=teacher.id, attendance_date=today).first()
        now = datetime.now()
        if action == 'sign_in':
            if record and record.sign_in_time:
                return jsonify({'ok': False, 'message': f'{teacher.full_name} already signed in today at {record.sign_in_time.strftime("%H:%M")}.'}), 409
            record = record or Attendance(teacher_id=teacher.id, attendance_date=today)
            record.sign_in_time = now
            record.sign_in_confidence = score
            record.status = 'Signed In'
            db.session.add(record)
        else:
            if not record or not record.sign_in_time:
                return jsonify({'ok': False, 'message': f'{teacher.full_name} has not signed in today yet.'}), 409
            if record.sign_out_time:
                return jsonify({'ok': False, 'message': f'{teacher.full_name} already signed out today at {record.sign_out_time.strftime("%H:%M")}.'}), 409
            record.sign_out_time = now
            record.sign_out_confidence = score
            record.status = 'Completed'
        db.session.commit()
        return jsonify({'ok': True, 'teacher': teacher.full_name, 'score': round(score, 1), 'action': action.replace('_', ' ').title(), 'time': now.strftime('%I:%M %p')})

    @app.route('/admin/export')
    @login_required
    def export_excel():
        teacher_id = request.args.get('teacher_id')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        status_filter = request.args.get('status')
        q = Attendance.query.join(Teacher)
        if teacher_id:
            q = q.filter(Attendance.teacher_id == int(teacher_id))
        if start_date:
            q = q.filter(Attendance.attendance_date >= datetime.strptime(start_date, '%Y-%m-%d').date())
        if end_date:
            q = q.filter(Attendance.attendance_date <= datetime.strptime(end_date, '%Y-%m-%d').date())
        rows = q.order_by(Attendance.attendance_date.desc(), Teacher.full_name).all()
        data = []
        for r in rows:
            computed = 'Completed' if r.sign_in_time and r.sign_out_time else 'Not Signed Out' if r.sign_in_time else 'Not Signed In'
            if status_filter and status_filter != computed:
                continue
            data.append({
                'Date': r.attendance_date.strftime('%Y-%m-%d'), 'Teacher Name': r.teacher.full_name,
                'Employee ID': r.teacher.employee_id or '', 'Subject': r.teacher.subject or '',
                'Sign In': r.sign_in_time.strftime('%H:%M:%S') if r.sign_in_time else '',
                'Sign Out': r.sign_out_time.strftime('%H:%M:%S') if r.sign_out_time else '',
                'Status': computed, 'Sign In Face Score': r.sign_in_confidence or '',
                'Sign Out Face Score': r.sign_out_confidence or '', 'Notes': r.notes or ''})
        df = pd.DataFrame(data)
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Attendance')
            ws = writer.book['Attendance']
            ws.freeze_panes = 'A2'
            ws.auto_filter.ref = ws.dimensions
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            header_fill = PatternFill('solid', fgColor='1F4E79')
            header_font = Font(color='FFFFFF', bold=True)
            thin = Side(style='thin', color='D9E2F3')
            for cell in ws[1]:
                cell.fill = header_fill; cell.font = header_font; cell.alignment = Alignment(horizontal='center')
            for row in ws.iter_rows():
                for cell in row:
                    cell.border = Border(top=thin, left=thin, right=thin, bottom=thin)
            for col in ws.columns:
                width = min(max(len(str(c.value or '')) for c in col) + 3, 35)
                ws.column_dimensions[col[0].column_letter].width = width
        output.seek(0)
        return send_file(output, as_attachment=True, download_name=f'attendance_export_{date.today()}.xlsx', mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

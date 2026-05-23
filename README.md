# School Face Attendance System

Professional Python/Flask face-recognition attendance system for schools.

## Features
- Admin login.
- Upload each teacher's face image and save it under the teacher profile.
- Teacher sign-in and sign-out from browser camera.
- Face verification using OpenCV LBPH recognizer.
- Daily duplicate prevention.
- Admin dashboard with attendance statistics.
- Advanced Excel export filters: teacher, date range, completed, not signed in, not signed out.
- Render.com deployment ready.

## Local Setup
```bash
python -m venv venv
venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy .env.example .env
python run.py
```
Open: http://127.0.0.1:5000

Default admin:
- Username: `admin`
- Password: `1234`

Change these in `.env` or Render environment variables.

## Render Deployment
1. Upload this folder to a GitHub repository.
2. On Render, create **New Web Service**.
3. Connect the GitHub repo.
4. Build command:
```bash
pip install -r requirements.txt
```
5. Start command:
```bash
gunicorn run:app
```
6. Add environment variables:
   - `SECRET_KEY`: any strong random string
   - `ADMIN_USERNAME`: your admin username
   - `ADMIN_PASSWORD`: your admin password
   - `FACE_CONFIDENCE_THRESHOLD`: start with `70`

## Important Notes
- Browser camera works only on HTTPS or localhost. Render provides HTTPS automatically.
- For best recognition, upload clear front-facing photos with good lighting.
- Free Render storage may reset uploaded images/database after redeploy or sleep. For production, connect persistent storage or use PostgreSQL and cloud file storage.
- Face recognition is sensitive; get school approval and consent before using real staff data.

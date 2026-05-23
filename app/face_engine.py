import base64, os, re, uuid
import cv2
import numpy as np
from PIL import Image

CASCADE = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

def safe_name(name: str) -> str:
    cleaned = re.sub(r'[^A-Za-z0-9_-]+', '_', name.strip()).strip('_')
    return cleaned or f'teacher_{uuid.uuid4().hex[:8]}'

def decode_data_url(data_url: str) -> np.ndarray:
    if ',' in data_url:
        data_url = data_url.split(',', 1)[1]
    img_bytes = base64.b64decode(data_url)
    arr = np.frombuffer(img_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError('Camera image could not be decoded.')
    return img

def extract_face_bgr(img_bgr: np.ndarray, size=(220, 220)):
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    faces = CASCADE.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5, minSize=(80, 80))
    if len(faces) == 0:
        return None, 'No clear face was detected. Please face the camera directly with good lighting.'
    faces = sorted(faces, key=lambda r: r[2] * r[3], reverse=True)
    x, y, w, h = faces[0]
    margin = int(0.18 * max(w, h))
    x1, y1 = max(x - margin, 0), max(y - margin, 0)
    x2, y2 = min(x + w + margin, gray.shape[1]), min(y + h + margin, gray.shape[0])
    face = gray[y1:y2, x1:x2]
    face = cv2.equalizeHist(face)
    face = cv2.resize(face, size)
    return face, None

def save_uploaded_teacher_image(file_storage, upload_folder: str, teacher_name: str):
    filename = f"{safe_name(teacher_name)}_{uuid.uuid4().hex[:8]}.jpg"
    path = os.path.join(upload_folder, filename)
    img = Image.open(file_storage.stream).convert('RGB')
    img.thumbnail((1200, 1200))
    img.save(path, 'JPEG', quality=92)
    bgr = cv2.imread(path)
    face, err = extract_face_bgr(bgr)
    if err:
        os.remove(path)
        raise ValueError(err)
    return filename

def train_model(teachers, upload_folder: str):
    faces, labels, id_map = [], [], {}
    label = 0
    for teacher in teachers:
        path = os.path.join(upload_folder, teacher.image_filename)
        if not os.path.exists(path):
            continue
        img = cv2.imread(path)
        face, err = extract_face_bgr(img)
        if err:
            continue
        faces.append(face)
        labels.append(label)
        id_map[label] = teacher.id
        label += 1
    if not faces:
        return None, {}
    recognizer = cv2.face.LBPHFaceRecognizer_create(radius=2, neighbors=12, grid_x=8, grid_y=8)
    recognizer.train(faces, np.array(labels))
    return recognizer, id_map

def recognize(data_url: str, teachers, upload_folder: str):
    img = decode_data_url(data_url)
    face, err = extract_face_bgr(img)
    if err:
        return None, None, err
    recognizer, id_map = train_model(teachers, upload_folder)
    if recognizer is None:
        return None, None, 'No trained teacher faces are available. Ask admin to upload teacher images first.'
    label, distance = recognizer.predict(face)
    teacher_id = id_map.get(label)
    confidence_score = max(0, min(100, 100 - float(distance)))
    return teacher_id, confidence_score, None

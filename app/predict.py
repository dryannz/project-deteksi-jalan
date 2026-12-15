import cv2
import os
import time
import threading
from datetime import datetime
from ultralytics import YOLO
from app.utils import (
    generate_filename,
    draw_boxes,
    get_damage_summary,
    get_severity_level,
    get_penanganan,
    cleanup_old_files
)

# ── Model ─────────────────────────────────────────────────────

model = YOLO('models/runs/fine-tuning/finetune_obb_v4/weights/best.pt')

# ── Konstanta ─────────────────────────────────────────────────

RESULT_FOLDER  = 'static/results'
UPLOAD_FOLDER  = 'static/uploads'
HISTORY_FOLDER = 'static/history'
os.makedirs(RESULT_FOLDER, exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(HISTORY_FOLDER, exist_ok=True)

COLORS = {
    'pothole': (0, 0, 255),
    'crack':   (0, 255, 255),
}

# Jeda minimum antar auto-capture (detik), agar tidak spam simpan setiap frame
AUTO_CAPTURE_COOLDOWN = 3.0

# ── Fungsi Deteksi Foto ───────────────────────────────────────

def run_inference(image_path):
    results = model(image_path, conf=0.5)
    result  = results[0]

    detections = []

    if result.obb is not None:
        for box in result.obb:
            cls_id = int(box.cls[0])
            label  = model.names[cls_id]
            conf   = round(float(box.conf[0]) * 100, 1)

            # Ambil koordinat xyxy dari OBB
            xyxy = box.xyxy[0].tolist()
            x1, y1, x2, y2 = [round(v) for v in xyxy]

            detections.append({
                'class':      label,
                'confidence': conf,
                'bbox':       [x1, y1, x2, y2]
            })

    # Gambar bounding box ke gambar hasil
    filename    = generate_filename(os.path.basename(image_path))
    result_path = os.path.join(RESULT_FOLDER, filename)
    annotated   = draw_boxes(image_path, detections)
    cv2.imwrite(result_path, annotated)

    # Bersihkan file lama
    cleanup_old_files(RESULT_FOLDER)
    cleanup_old_files(UPLOAD_FOLDER)

    summary    = get_damage_summary(detections)
    severity   = get_severity_level(detections)
    penanganan = get_penanganan(detections)

    return detections, result_path, summary, severity, penanganan


# ── Fungsi Kamera Live ────────────────────────────────────────

camera_active     = False
latest_counts     = {'pothole': 0, 'crack': 0}
lock              = threading.Lock()
last_capture_time = 0


def generate_frames():
    global camera_active, latest_counts, last_capture_time
    cap = cv2.VideoCapture(0)
    camera_active = True

    while camera_active:
        ret, frame = cap.read()
        if not ret:
            break

        results        = model(frame, conf=0.5)
        annotated_frame = results[0].plot()

        counts = {'pothole': 0, 'crack': 0}
        detections = []
        if results[0].obb is not None:
            for box in results[0].obb:
                cls_id = int(box.cls[0])
                label  = model.names[cls_id]
                if label in counts:
                    counts[label] += 1

                conf = round(float(box.conf[0]) * 100, 1)
                xyxy = box.xyxy[0].tolist()
                x1, y1, x2, y2 = [round(v) for v in xyxy]
                detections.append({
                    'class':      label,
                    'confidence': conf,
                    'bbox':       [x1, y1, x2, y2]
                })

        with lock:
            latest_counts = counts.copy()

        y = 30
        for label, count in counts.items():
            color = COLORS.get(label, (255, 255, 255))
            cv2.putText(annotated_frame, f"{label}: {count}",
                        (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
            y += 30

        # ── Auto-capture saat ada deteksi (dengan cooldown) ──
        if detections:
            now = time.time()
            if now - last_capture_time >= AUTO_CAPTURE_COOLDOWN:
                last_capture_time = now
                save_capture(annotated_frame, detections)

        _, buffer    = cv2.imencode('.jpg', annotated_frame)
        frame_bytes  = buffer.tobytes()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

    cap.release()


def save_capture(annotated_frame, detections):
    """Simpan frame hasil deteksi otomatis ke folder history."""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')[:-3]
    filename  = f"capture_{timestamp}.jpg"
    filepath  = os.path.join(HISTORY_FOLDER, filename)

    cv2.imwrite(filepath, annotated_frame)
    cleanup_old_files(HISTORY_FOLDER, max_files=100)

    summary  = get_damage_summary(detections)
    severity = get_severity_level(detections)

    return {
        'filename':  filename,
        'path':      filepath,
        'timestamp': datetime.now().isoformat(),
        'detections': detections,
        'summary':   summary,
        'severity':  severity
    }


def stop_camera():
    global camera_active
    camera_active = False


def get_latest_counts():
    with lock:
        return latest_counts.copy()


def get_history():
    """Ambil daftar file history capture, terbaru lebih dulu."""
    files = [
        f for f in os.listdir(HISTORY_FOLDER)
        if os.path.isfile(os.path.join(HISTORY_FOLDER, f))
    ]
    files.sort(key=lambda f: os.path.getmtime(os.path.join(HISTORY_FOLDER, f)), reverse=True)
    return [
        {
            'filename': f,
            'url': f'/static/history/{f}',
            'timestamp': datetime.fromtimestamp(
                os.path.getmtime(os.path.join(HISTORY_FOLDER, f))
            ).strftime('%Y-%m-%d %H:%M:%S')
        }
        for f in files
    ]


def clear_history():
    """Hapus semua file capture di folder history."""
    deleted = 0
    for f in os.listdir(HISTORY_FOLDER):
        fpath = os.path.join(HISTORY_FOLDER, f)
        if os.path.isfile(fpath):
            os.remove(fpath)
            deleted += 1
    return deleted
from flask import Flask, request, jsonify, render_template, Response
from app.predict import run_inference, generate_frames, stop_camera, get_latest_counts, get_history, clear_history
from flask_cors import CORS
import os

app = Flask(__name__, 
            template_folder='../templates',
            static_folder='../static')
CORS(app)

UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/predict', methods=['POST'])
def predict():
    if 'image' not in request.files:
        return jsonify({'error': 'Tidak ada file yang diupload'}), 400
    
    file = request.files['image']
    nama_jalan = request.form.get('nama_jalan', '')
    kota = request.form.get('kota', '')
    provinsi = request.form.get('provinsi', '')
    keterangan = request.form.get('keterangan', '')
    
    if file.filename == '':
        return jsonify({'error': 'File kosong'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Format file tidak didukung'}), 400
    
    filepath = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(filepath)
    
    detections, result_path, summary, severity, penanganan = run_inference(filepath)
    
    return jsonify({
        'detections': detections,
        'result_image': result_path,
        'total': len(detections),
        'summary': summary,
        'severity': severity,
        'penanganan': penanganan,
        'lokasi': {
            'nama_jalan': nama_jalan,
            'kota': kota,
            'provinsi': provinsi,
            'keterangan': keterangan
        }
    })

# ── Route Kamera Live ──────────────────────────────────────────

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/counts')
def counts():
    return jsonify(get_latest_counts())

@app.route('/stop_camera')
def stop():
    stop_camera()
    return jsonify({'status': 'stopped'})

@app.route('/history')
def history():
    return jsonify(get_history())

@app.route('/history/clear', methods=['POST'])
def history_clear():
    deleted = clear_history()
    return jsonify({'status': 'cleared', 'deleted': deleted})

# ──────────────────────────────────────────────────────────────

if __name__ == '__main__':
    app.run(debug=True)
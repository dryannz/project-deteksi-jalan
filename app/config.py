import os

import yaml

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MODEL_ARGS_PATH = os.path.join(BASE_DIR, 'models', 'runs', 'fine-tuning',
                               'finetune_obb_v4', 'args.yaml')


def _imgsz_pelatihan():
    """Ukuran input yang dipakai saat model dilatih, dibaca dari args.yaml."""
    with open(MODEL_ARGS_PATH, encoding='utf-8') as f:
        return int(yaml.safe_load(f)['imgsz'])


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'ganti-di-produksi-deteksi-jalan-tol')
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'mysql+pymysql://root:@localhost:3306/deteksi_jalan?charset=utf8mb4',
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True, 'pool_recycle': 280}

    MAX_CONTENT_LENGTH = 1024 * 1024 * 1024  # 1 GB per unggahan

    # Video asli disimpan di luar static/ agar tidak bisa diunduh publik.
    VIDEO_DIR = os.path.join(BASE_DIR, 'storage', 'videos')
    # Foto beranotasi disimpan di static/ agar bisa ditampilkan di halaman.
    LAPORAN_DIR = os.path.join(BASE_DIR, 'static', 'laporan')

    # Parameter pemrosesan video
    FRAME_INTERVAL_DETIK = 1.0   # ambil 1 frame tiap sekian detik
    DEDUP_DETIK = 2              # maksimal 1 foto per rentang sekian detik
    EXT_VIDEO = {'mp4'}
    EXT_FOTO = {'jpg', 'jpeg', 'png'}
    CONF_THRESHOLD = float(os.environ.get('CONF_THRESHOLD', 0.4))
    IMGSZ = _imgsz_pelatihan()   # harus sama dengan imgsz saat pelatihan
    # Deteksi video diabaikan bila titik tengahnya berada di:
    ABAIKAN_ATAS = 0.40          # 40% bagian atas frame (langit)
    ABAIKAN_BAWAH = 0.10         # 10% bagian bawah frame (kap mobil)

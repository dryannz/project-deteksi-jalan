"""Ekstraksi frame dari video patroli, deteksi dengan YOLO11-OBB, dan penyimpanan laporan."""
import os
import threading
import traceback

import cv2
import numpy as np

from app.models import (db, VideoRekaman, LaporanKerusakan, RiwayatStatus,
                        STATUS_TERDETEKSI)

# Model dimuat sekali oleh app/predict.py; dipakai ulang di sini.
from app.predict import model

# Model tidak dijamin aman dipanggil dari banyak thread sekaligus.
_infer_lock = threading.Lock()

WARNA = {'pothole': (0, 0, 255), 'crack': (0, 165, 255)}


def gambar_obb(frame, polys, clss, confs):
    """Gambar kotak OBB (4 titik sudut, hasil results[0].obb.xyxyxyxy) di salinan frame."""
    out = frame.copy()
    for poly, c, cf in zip(polys, clss, confs):
        label = model.names[int(c)]
        warna = WARNA.get(label, (255, 255, 255))
        pts = np.round(poly).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(out, [pts], True, warna, 2)
        teks = f'{label} {cf * 100:.0f}%'
        x, y = int(pts[:, 0, 0].min()), int(pts[:, 0, 1].min())
        (w, h), _ = cv2.getTextSize(teks, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
        y0 = max(y, h + 8)
        cv2.rectangle(out, (x, y0 - h - 8), (x + w + 8, y0), warna, -1)
        cv2.putText(out, teks, (x + 4, y0 - 4), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def proses_foto(app, video):
    """Deteksi satu foto secara langsung (cepat, tidak perlu thread latar)."""
    try:
        frame = cv2.imread(video.path_file)
        if frame is None:
            raise RuntimeError('Foto tidak bisa dibaca (file rusak atau bukan jpg/png).')
        folder = os.path.join(app.config['LAPORAN_DIR'], f'video_{video.id}')
        os.makedirs(folder, exist_ok=True)
        _simpan_jika_rusak(app.config, video, frame, 0, folder, nama_foto='foto.jpg',
                           filter_posisi=False)  # foto bukan tangkapan dashcam
        video.status_proses = 'Selesai'
    except Exception as e:
        traceback.print_exc()
        db.session.rollback()
        video = db.session.get(VideoRekaman, video.id)
        video.status_proses = 'Gagal'
        video.pesan_error = f'{type(e).__name__}: {e}'[:1000]
    db.session.commit()
    return video


def pastikan_pratinjau(cfg, video, lebar=480):
    """Thumbnail unggahan: foto itu sendiri, atau frame pertama video. Dibuat sekali lalu disimpan."""
    folder = os.path.join(cfg['LAPORAN_DIR'], f'video_{video.id}')
    tujuan = os.path.join(folder, 'pratinjau.jpg')
    if os.path.exists(tujuan):
        return tujuan
    if video.is_foto:
        gambar = cv2.imread(video.path_file)
    else:
        cap = cv2.VideoCapture(video.path_file)
        ok, gambar = cap.read()
        cap.release()
        gambar = gambar if ok else None
    if gambar is None:
        return None
    h, w = gambar.shape[:2]
    if w > lebar:
        gambar = cv2.resize(gambar, (lebar, round(h * lebar / w)), interpolation=cv2.INTER_AREA)
    os.makedirs(folder, exist_ok=True)
    cv2.imwrite(tujuan, gambar, [cv2.IMWRITE_JPEG_QUALITY, 82])
    return tujuan


def jalankan_di_latar(app, video_id):
    t = threading.Thread(target=_proses_video, args=(app, video_id), daemon=True)
    t.start()
    return t


def _proses_video(app, video_id):
    with app.app_context():
        video = db.session.get(VideoRekaman, video_id)
        try:
            _proses(app, video)
            video.status_proses = 'Selesai'
        except Exception as e:  # tampilkan penyebab di halaman, jangan diam-diam
            traceback.print_exc()
            db.session.rollback()
            video = db.session.get(VideoRekaman, video_id)
            video.status_proses = 'Gagal'
            video.pesan_error = f'{type(e).__name__}: {e}'[:1000]
        db.session.commit()


def _proses(app, video):
    cfg = app.config
    cap = cv2.VideoCapture(video.path_file)
    if not cap.isOpened():
        raise RuntimeError('Video tidak bisa dibuka (format/codec tidak didukung).')

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps != fps or fps < 1:
        fps = 30.0
    total = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    if total and total > 0:
        video.durasi_detik = round(total / fps, 1)
        db.session.commit()

    step = max(1, round(fps * cfg['FRAME_INTERVAL_DETIK']))
    folder = os.path.join(cfg['LAPORAN_DIR'], f'video_{video.id}')
    os.makedirs(folder, exist_ok=True)

    terakhir_simpan = None
    idx = 0
    while cap.grab():
        if idx % step == 0:
            detik = int(idx / fps)
            # Cek jeda sebelum inferensi: frame dalam rentang jeda tidak perlu diproses.
            if terakhir_simpan is None or detik - terakhir_simpan >= cfg['DEDUP_DETIK']:
                ok, frame = cap.retrieve()
                if ok and _simpan_jika_rusak(cfg, video, frame, detik, folder):
                    terakhir_simpan = detik
        idx += 1
    cap.release()


def _simpan_jika_rusak(cfg, video, frame, detik, folder, nama_foto=None, filter_posisi=True):
    """Deteksi satu frame. Bila ada kerusakan: satu foto beranotasi, satu laporan per objek."""
    with _infer_lock:
        hasil = model.predict(frame, imgsz=cfg['IMGSZ'], conf=cfg['CONF_THRESHOLD'],
                              verbose=False)[0]
    obb = hasil.obb
    if obb is None or len(obb) == 0:
        return False

    confs = obb.conf.cpu().numpy()
    clss = obb.cls.cpu().numpy().astype(int)
    polys = obb.xyxyxyxy.cpu().numpy()
    if filter_posisi:
        cy = obb.xywhr.cpu().numpy()[:, 1]   # titik tengah (y) tiap kotak
        tinggi = frame.shape[0]
        layak = (cy >= cfg['ABAIKAN_ATAS'] * tinggi) & (cy <= (1 - cfg['ABAIKAN_BAWAH']) * tinggi)
        confs, clss, polys = confs[layak], clss[layak], polys[layak]
    if len(confs) == 0:
        return False

    urut = np.argsort(-confs)                 # objek paling yakin lebih dulu
    confs, clss, polys = confs[urut], clss[urut], polys[urut]

    nama_foto = nama_foto or f'detik_{detik:05d}.jpg'
    cv2.imwrite(os.path.join(folder, nama_foto), gambar_obb(frame, polys, clss, confs))

    for conf, cls in zip(confs, clss):
        laporan = LaporanKerusakan(
            video_id=video.id,
            ruas=video.ruas,
            tanggal_patroli=video.tanggal_patroli,
            kelas=model.names[int(cls)],
            confidence=round(float(conf) * 100, 1),
            jumlah_objek=len(confs),
            detik_video=detik,
            foto_path=f'laporan/video_{video.id}/{nama_foto}',
            status=STATUS_TERDETEKSI,
        )
        db.session.add(laporan)
        db.session.flush()
        db.session.add(RiwayatStatus(
            laporan_id=laporan.id, status_lama=None, status_baru=STATUS_TERDETEKSI,
            user_id=video.user_id, keterangan=f'Terdeteksi otomatis pada detik ke-{detik}'))
    video.jumlah_laporan = (video.jumlah_laporan or 0) + len(confs)
    db.session.commit()
    return True

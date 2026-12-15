# Deteksi Jalan Rusak

Deteksi kerusakan jalan (retak / `crack` dan lubang / `pothole`) dari foto jalan (kamera dashcam/kendaraan) menggunakan YOLO11 OBB (oriented bounding box), dengan antarmuka web berbasis Flask.

## Dataset

- Dataset Original: https://www.kaggle.com/datasets/notfondy/dataset-original | Foto kerusakan jalan (pothole dan crack) yang diambil sendiri
- hasil training v3 (Kaggle): https://www.kaggle.com/datasets/notfondy/output-dataset
- Sumber data publik: RDD2022, dari Arya, D., Maeda, H., Ghosh, S. K., Toshniwal, D., & Sekimoto, Y. (2022). RDD2022: A multi-national image dataset for automatic road damage detection. arXiv:2209.08538.
- Kelas: `crack`, `pothole` (lihat [data.yaml](data.yaml))
- Folder `data/` tidak ikut di repo (ukuran besar). Unduh dataset lalu letakkan di `data/labeled/` dengan struktur `images/{train,val,test}` dan `labels/{train,val,test}`.
- Output dataset (Kaggle): dataset gabungan RDD2022 + foto sendiri (folder output) dan hasil training v3

## Model

- Bobot terlatih: [models/runs/fine-tuning/finetune_obb_v4/weights/best.pt](models/runs/fine-tuning/finetune_obb_v4/weights/best.pt)
- Task: `obb`, arsitektur dasar **YOLO11m-OBB** (`yolo11m-obb.yaml`), library [Ultralytics](https://github.com/ultralytics/ultralytics)
- Fine-tuning dilakukan di Kaggle, berlanjut dari bobot `finetune_obb_v3` yang disimpan di dataset Kaggle [notfondy/output-dataset](https://www.kaggle.com/datasets/notfondy/output-dataset)
- Konfigurasi dan hasil pelatihan (args, results.csv, kurva) ada di `models/runs/fine-tuning/finetune_obb_v4/`
- Checkpoint `epoch*.pt` dan `last.pt` tidak disertakan di repo

## Menjalankan

```powershell
pip install ultralytics flask
python run.py
```

## Sistem Informasi Deteksi Kerusakan Jalan Tol

Aplikasi Flask dengan login 4 peran (petugas patroli, admin/verifikasi, petugas pemeliharaan, manajer operasional).
Alur: unggah video dashcam (.mp4) → ekstraksi 1 frame/detik → deteksi YOLO11m-OBB → laporan berstatus *Terdeteksi* → *Diverifikasi* → *Dalam Penanganan* → *Selesai*. Admin dapat menolak deteksi yang keliru (*Ditolak*, dengan alasan wajib). Setiap perubahan status tercatat di tabel `riwayat_status`.

- Database: MySQL/MariaDB XAMPP bernama `deteksi_jalan` (root, tanpa password). Tabel dibuat otomatis lewat `db.create_all()` saat aplikasi start; ubah koneksi lewat variabel lingkungan `DATABASE_URL`.
- Akun contoh dibuat otomatis, daftarnya di `app/seed.py`.
- Parameter video (interval frame, jeda antar foto, ambang confidence) ada di `app/config.py`.
- Jalankan: `pip install ultralytics flask flask-cors flask-sqlalchemy pymysql opencv-python`, nyalakan MySQL di XAMPP, lalu `python run.py` dan buka `http://localhost:5000`.

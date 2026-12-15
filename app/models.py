from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

ROLE_PATROLI = 'patroli'
ROLE_ADMIN = 'admin'
ROLE_PEMELIHARAAN = 'pemeliharaan'
ROLE_MANAJER = 'manajer'

ROLE_LABEL = {
    ROLE_PATROLI: 'Petugas Patroli',
    ROLE_ADMIN: 'Admin / Petugas Verifikasi',
    ROLE_PEMELIHARAAN: 'Petugas Pemeliharaan',
    ROLE_MANAJER: 'Manajer Operasional',
}

STATUS_TERDETEKSI = 'Terdeteksi'
STATUS_DITOLAK = 'Ditolak'
STATUS_DIVERIFIKASI = 'Diverifikasi'
STATUS_DITANGANI = 'Dalam Penanganan'
STATUS_SELESAI = 'Selesai'
SEMUA_STATUS = [STATUS_TERDETEKSI, STATUS_DITOLAK, STATUS_DIVERIFIKASI, STATUS_DITANGANI, STATUS_SELESAI]


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def role_label(self):
        return ROLE_LABEL.get(self.role, self.role)


class VideoRekaman(db.Model):
    __tablename__ = 'video_rekaman'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    ruas = db.Column(db.String(100), nullable=False)
    tanggal_patroli = db.Column(db.Date, nullable=False)
    nama_file = db.Column(db.String(255), nullable=False)
    path_file = db.Column(db.String(500), nullable=False)
    durasi_detik = db.Column(db.Float)
    status_proses = db.Column(db.String(20), default='Diproses', nullable=False)  # Diproses/Selesai/Gagal
    pesan_error = db.Column(db.Text)
    jumlah_laporan = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)

    petugas = db.relationship('User')

    @property
    def is_foto(self):
        # Unggahan foto memakai tabel yang sama dengan video (satu baris per berkas).
        return not self.nama_file.lower().endswith('.mp4')

    laporan = db.relationship('LaporanKerusakan', back_populates='video',
                              order_by='LaporanKerusakan.detik_video')


class LaporanKerusakan(db.Model):
    __tablename__ = 'laporan_kerusakan'

    id = db.Column(db.Integer, primary_key=True)
    video_id = db.Column(db.Integer, db.ForeignKey('video_rekaman.id'), nullable=False)
    ruas = db.Column(db.String(100), nullable=False)       # disalin dari video agar mudah difilter
    tanggal_patroli = db.Column(db.Date, nullable=False)
    kelas = db.Column(db.String(20), nullable=False)       # pothole / crack
    confidence = db.Column(db.Float, nullable=False)       # persen, 0-100
    jumlah_objek = db.Column(db.Integer, default=1, nullable=False)
    detik_video = db.Column(db.Integer, nullable=False)
    foto_path = db.Column(db.String(300), nullable=False)  # relatif terhadap static/
    status = db.Column(db.String(20), default=STATUS_TERDETEKSI, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)

    video = db.relationship('VideoRekaman', back_populates='laporan')
    penugasan = db.relationship('Penugasan', back_populates='laporan', uselist=False)
    riwayat = db.relationship('RiwayatStatus', back_populates='laporan',
                              order_by='RiwayatStatus.waktu, RiwayatStatus.id')

    @property
    def posisi(self):
        if self.video.is_foto:
            return 'foto'
        return f'menit {self.detik_video // 60}:{self.detik_video % 60:02d}'

    @property
    def label_kelas(self):
        return {'pothole': 'Lubang', 'crack': 'Retak'}.get(self.kelas, self.kelas)


class Penugasan(db.Model):
    __tablename__ = 'penugasan'

    id = db.Column(db.Integer, primary_key=True)
    laporan_id = db.Column(db.Integer, db.ForeignKey('laporan_kerusakan.id'),
                           unique=True, nullable=False)
    admin_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    petugas_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    catatan = db.Column(db.Text)
    status = db.Column(db.String(20), default=STATUS_DITANGANI, nullable=False)
    catatan_selesai = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    selesai_at = db.Column(db.DateTime)

    laporan = db.relationship('LaporanKerusakan', back_populates='penugasan')
    admin = db.relationship('User', foreign_keys=[admin_id])
    petugas = db.relationship('User', foreign_keys=[petugas_id])


class RiwayatStatus(db.Model):
    __tablename__ = 'riwayat_status'

    id = db.Column(db.Integer, primary_key=True)
    laporan_id = db.Column(db.Integer, db.ForeignKey('laporan_kerusakan.id'),
                           nullable=False, index=True)
    status_lama = db.Column(db.String(20))
    status_baru = db.Column(db.String(20), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    keterangan = db.Column(db.String(300))
    waktu = db.Column(db.DateTime, default=datetime.now, nullable=False)

    laporan = db.relationship('LaporanKerusakan', back_populates='riwayat')
    user = db.relationship('User')


def ubah_status(laporan, status_baru, user_id, keterangan=None):
    """Satu-satunya jalan mengubah status laporan, supaya riwayat selalu tercatat.
    Pemanggil yang menjalankan commit."""
    db.session.add(RiwayatStatus(
        laporan=laporan,
        status_lama=laporan.status,
        status_baru=status_baru,
        user_id=user_id,
        keterangan=keterangan,
    ))
    laporan.status = status_baru

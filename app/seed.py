from app.models import db, User, VideoRekaman, ROLE_PATROLI, ROLE_ADMIN, ROLE_PEMELIHARAAN, ROLE_MANAJER

# Akun contoh untuk pengembangan. Ganti passwordnya sebelum dipakai sungguhan.
AKUN_CONTOH = [
    ('Budi Patroli',     'patroli',      'patroli123',      ROLE_PATROLI),
    ('Sinta Verifikator', 'admin',       'admin123',        ROLE_ADMIN),
    ('Agus Pemeliharaan', 'pemeliharaan', 'pemeliharaan123', ROLE_PEMELIHARAAN),
    ('Dewi Pemeliharaan', 'pemeliharaan2', 'pemeliharaan123', ROLE_PEMELIHARAAN),
    ('Rina Manajer',     'manajer',      'manajer123',      ROLE_MANAJER),
]


def seed_akun():
    for nama, username, password, role in AKUN_CONTOH:
        if not User.query.filter_by(username=username).first():
            u = User(nama=nama, username=username, role=role)
            u.set_password(password)
            db.session.add(u)
    db.session.commit()


def tandai_video_menggantung():
    """Video yang masih 'Diproses' saat server mati tidak akan selesai sendiri."""
    n = VideoRekaman.query.filter_by(status_proses='Diproses').update(
        {'status_proses': 'Gagal', 'pesan_error': 'Pemrosesan terputus karena server dimatikan.'})
    db.session.commit()
    return n

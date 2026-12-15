import os
import uuid
from math import ceil
from types import SimpleNamespace
from datetime import datetime, date

from flask import (Blueprint, render_template, request, redirect, url_for,
                   session, flash, abort, current_app, send_file, jsonify)
from sqlalchemy import func
from werkzeug.utils import secure_filename

from app.auth import (current_user, login_required, role_required,
                      check_csrf, csrf_token)
from app.models import (db, User, VideoRekaman, LaporanKerusakan, Penugasan,
                        RiwayatStatus, ubah_status, SEMUA_STATUS,
                        STATUS_TERDETEKSI, STATUS_DITOLAK, STATUS_DIVERIFIKASI,
                        STATUS_DITANGANI, STATUS_SELESAI, ROLE_PATROLI, ROLE_ADMIN,
                        ROLE_PEMELIHARAAN, ROLE_MANAJER)
from app import pipeline

web = Blueprint('web', __name__)

ALASAN_TOLAK = ['Bukan kerusakan', 'Duplikat laporan lain', 'Gambar tidak jelas', 'Lainnya']

HOME_BY_ROLE = {
    ROLE_PATROLI: 'web.patroli',
    ROLE_ADMIN: 'web.admin_daftar',
    ROLE_PEMELIHARAAN: 'web.pemeliharaan',
    ROLE_MANAJER: 'web.manajer',
}


@web.before_request
def _csrf():
    check_csrf()


PER_HALAMAN = 10


def halaman(query, per_halaman=PER_HALAMAN):
    """Potong query menjadi satu halaman. Nomor halaman dari ?hal=, dibatasi ke rentang yang ada."""
    total = query.count()
    jumlah = max(1, ceil(total / per_halaman))
    nomor = min(max(request.args.get('hal', 1, type=int), 1), jumlah)
    item = query.limit(per_halaman).offset((nomor - 1) * per_halaman).all()
    return SimpleNamespace(item=item, nomor=nomor, jumlah=jumlah, total=total,
                           dari=(nomor - 1) * per_halaman + 1 if total else 0,
                           sampai=(nomor - 1) * per_halaman + len(item))


@web.app_template_global()
def url_hal(nomor):
    """URL halaman ini untuk nomor halaman tertentu, dengan filter lain tetap terbawa."""
    args = request.args.to_dict()
    args.pop('hal', None)
    if nomor > 1:
        args['hal'] = nomor
    return url_for(request.endpoint, **(request.view_args or {}), **args)


@web.app_context_processor
def _inject():
    return {'csrf_token': csrf_token, 'user': current_user(),
            'SEMUA_STATUS': SEMUA_STATUS}


# ── Login ─────────────────────────────────────────────────────

@web.route('/')
def home():
    u = current_user()
    if not u:
        return redirect(url_for('web.login'))
    return redirect(url_for(HOME_BY_ROLE[u.role]))


@web.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u = User.query.filter_by(username=request.form.get('username', '').strip()).first()
        if u and u.check_password(request.form.get('password', '')):
            session.clear()
            session['user_id'] = u.id
            nxt = request.args.get('next', '')
            if nxt.startswith('/') and not nxt.startswith('//'):
                return redirect(nxt)
            return redirect(url_for(HOME_BY_ROLE[u.role]))
        flash('Username atau password salah.', 'error')
    return render_template('login.html')


@web.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('web.login'))


# ── Petugas patroli ───────────────────────────────────────────

@web.route('/patroli')
@role_required(ROLE_PATROLI)
def patroli():
    hal = halaman(VideoRekaman.query.filter_by(user_id=current_user().id)
                  .order_by(VideoRekaman.created_at.desc(), VideoRekaman.id.desc()))
    return render_template('patroli.html', videos=hal.item, hal=hal, hari_ini=date.today().isoformat())


def _json_unggahan(video):
    return {
        'video_id': video.id,
        'status': video.status_proses,            # Diproses / Selesai / Gagal
        'jumlah_laporan': video.jumlah_laporan or 0,
        'pesan_error': video.pesan_error,
        'url': url_for('web.patroli_video', video_id=video.id),
    }


@web.route('/patroli/upload', methods=['POST'])
@role_required(ROLE_PATROLI)
def patroli_upload():
    # Halaman unggah mengirim lewat XHR dan membaca JSON; tanpa JavaScript tetap berupa form biasa.
    xhr = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    def gagal(pesan):
        if xhr:
            return jsonify(error=pesan), 400
        flash(pesan, 'error')
        return redirect(url_for('web.patroli'))

    file = request.files.get('berkas')
    ruas = request.form.get('ruas', '').strip()
    tanggal = request.form.get('tanggal_patroli', '')
    try:
        tgl = datetime.strptime(tanggal, '%Y-%m-%d').date()
    except ValueError:
        tgl = None
    ext = os.path.splitext(file.filename)[1].lower().lstrip('.') if file and file.filename else ''
    cfg = current_app.config

    if not file or not file.filename:
        return gagal('Pilih file video atau foto terlebih dahulu.')
    if ext not in cfg['EXT_VIDEO'] | cfg['EXT_FOTO']:
        return gagal('Format file harus .mp4 (video) atau .jpg / .png (foto).')
    if not ruas:
        return gagal('Ruas wajib diisi.')
    if not tgl:
        return gagal('Tanggal patroli tidak valid.')

    os.makedirs(cfg['VIDEO_DIR'], exist_ok=True)
    asli = secure_filename(file.filename) or f'berkas.{ext}'
    path = os.path.join(cfg['VIDEO_DIR'], f'{uuid.uuid4().hex}_{asli}')
    file.save(path)
    video = VideoRekaman(user_id=current_user().id, ruas=ruas, tanggal_patroli=tgl,
                         nama_file=asli, path_file=path, status_proses='Diproses')
    db.session.add(video)
    db.session.commit()
    if ext in cfg['EXT_FOTO']:
        video = pipeline.proses_foto(current_app._get_current_object(), video)
        if video.status_proses == 'Selesai' and not xhr:
            flash('Foto berisi kerusakan, laporan dibuat.' if video.jumlah_laporan
                  else 'Foto diproses. Tidak ada kerusakan terdeteksi.', 'ok')
    else:
        pipeline.jalankan_di_latar(current_app._get_current_object(), video.id)
        if not xhr:
            flash('Video diunggah dan sedang diproses.', 'ok')
    if xhr:
        return jsonify(_json_unggahan(video))
    return redirect(url_for('web.patroli_video', video_id=video.id))


@web.route('/patroli/video/<int:video_id>/status')
@role_required(ROLE_PATROLI)
def patroli_status(video_id):
    video = db.get_or_404(VideoRekaman, video_id)
    if video.user_id != current_user().id:
        abort(403)
    return jsonify(_json_unggahan(video))


@web.route('/patroli/video/<int:video_id>')
@role_required(ROLE_PATROLI)
def patroli_video(video_id):
    video = db.get_or_404(VideoRekaman, video_id)
    if video.user_id != current_user().id:
        abort(403)
    return render_template('patroli_video.html', video=video)


@web.route('/patroli/video/<int:video_id>/pratinjau')
@role_required(ROLE_PATROLI)
def patroli_pratinjau(video_id):
    video = db.get_or_404(VideoRekaman, video_id)
    if video.user_id != current_user().id:
        abort(403)
    path = pipeline.pastikan_pratinjau(current_app.config, video)
    if not path:
        abort(404)
    return send_file(path, mimetype='image/jpeg', max_age=3600)


# ── Detail laporan (semua peran, dengan batas akses) ──────────

@web.route('/laporan/<int:laporan_id>')
@login_required
def laporan_detail(laporan_id):
    lap = db.get_or_404(LaporanKerusakan, laporan_id)
    u = current_user()
    if u.role == ROLE_PATROLI and lap.video.user_id != u.id:
        abort(403)
    if u.role == ROLE_PEMELIHARAAN and not (lap.penugasan and lap.penugasan.petugas_id == u.id):
        abort(403)
    petugas = []
    if u.role == ROLE_ADMIN and lap.status == STATUS_DIVERIFIKASI:
        petugas = User.query.filter_by(role=ROLE_PEMELIHARAAN).order_by(User.nama).all()
    return render_template('laporan_detail.html', lap=lap, petugas=petugas, alasan_tolak=ALASAN_TOLAK)


# ── Admin / verifikasi ────────────────────────────────────────

@web.route('/admin')
@role_required(ROLE_ADMIN)
def admin_daftar():
    status = request.args.get('status', STATUS_TERDETEKSI)
    q = LaporanKerusakan.query
    if status in SEMUA_STATUS:
        q = q.filter_by(status=status)
    hal = halaman(q.order_by(LaporanKerusakan.created_at.desc(), LaporanKerusakan.id.desc()))
    return render_template('admin.html', laporan=hal.item, hal=hal, status=status)


@web.route('/admin/laporan/<int:laporan_id>/verifikasi', methods=['POST'])
@role_required(ROLE_ADMIN)
def admin_verifikasi(laporan_id):
    lap = db.get_or_404(LaporanKerusakan, laporan_id)
    if lap.status != STATUS_TERDETEKSI:
        flash(f'Laporan sudah berstatus {lap.status}.', 'error')
    else:
        ubah_status(lap, STATUS_DIVERIFIKASI, current_user().id,
                    request.form.get('keterangan', '').strip()[:300] or 'Diverifikasi oleh admin')
        db.session.commit()
        flash('Laporan diverifikasi.', 'ok')
    return redirect(url_for('web.laporan_detail', laporan_id=lap.id))


@web.route('/admin/laporan/<int:laporan_id>/tolak', methods=['POST'])
@role_required(ROLE_ADMIN)
def admin_tolak(laporan_id):
    """Tolak deteksi yang keliru. Hanya dari status Terdeteksi, dengan alasan wajib."""
    lap = db.get_or_404(LaporanKerusakan, laporan_id)
    kembali = redirect(url_for('web.laporan_detail', laporan_id=lap.id))
    if lap.status != STATUS_TERDETEKSI:
        flash(f'Laporan sudah berstatus {lap.status}.', 'error')
        return kembali
    alasan = request.form.get('alasan', '')
    if alasan not in ALASAN_TOLAK:
        flash('Pilih alasan penolakan.', 'error')
        return kembali
    keterangan = alasan
    if alasan == 'Lainnya':
        rinci = request.form.get('alasan_lain', '').strip()[:250]
        if not rinci:
            flash('Isi alasan pada kolom teks bila memilih Lainnya.', 'error')
            return kembali
        keterangan = f'Lainnya: {rinci}'
    ubah_status(lap, STATUS_DITOLAK, current_user().id, keterangan)
    db.session.commit()
    flash('Laporan ditolak.', 'ok')
    return kembali


@web.route('/admin/laporan/<int:laporan_id>/tugaskan', methods=['POST'])
@role_required(ROLE_ADMIN)
def admin_tugaskan(laporan_id):
    lap = db.get_or_404(LaporanKerusakan, laporan_id)
    petugas = db.session.get(User, request.form.get('petugas_id', type=int) or 0)
    if lap.status != STATUS_DIVERIFIKASI:
        flash('Hanya laporan berstatus Diverifikasi yang bisa ditugaskan.', 'error')
    elif not petugas or petugas.role != ROLE_PEMELIHARAAN:
        flash('Pilih petugas pemeliharaan.', 'error')
    else:
        catatan = request.form.get('catatan', '').strip()
        db.session.add(Penugasan(laporan=lap, admin_id=current_user().id,
                                 petugas_id=petugas.id, catatan=catatan or None))
        ubah_status(lap, STATUS_DITANGANI, current_user().id,
                    f'Ditugaskan ke {petugas.nama}')
        db.session.commit()
        flash(f'Penugasan dibuat untuk {petugas.nama}.', 'ok')
    return redirect(url_for('web.laporan_detail', laporan_id=lap.id))


# ── Petugas pemeliharaan ──────────────────────────────────────

@web.route('/pemeliharaan')
@role_required(ROLE_PEMELIHARAAN)
def pemeliharaan():
    """Satu route, dua tab lewat ?tab=selesai. Tanpa parameter: tab 'Perlu dikerjakan'."""
    tab = 'selesai' if request.args.get('tab') == 'selesai' else 'kerjakan'
    milik = Penugasan.query.filter_by(petugas_id=current_user().id)
    jumlah = {
        'kerjakan': milik.filter_by(status=STATUS_DITANGANI).count(),
        'selesai': milik.filter_by(status=STATUS_SELESAI).count(),
    }
    if tab == 'selesai':
        hal = halaman(milik.filter_by(status=STATUS_SELESAI)
                      .order_by(Penugasan.selesai_at.desc(), Penugasan.id.desc()))
    else:
        hal = halaman(milik.filter_by(status=STATUS_DITANGANI)
                      .order_by(Penugasan.created_at.desc(), Penugasan.id.desc()))
    return render_template('pemeliharaan.html', tugas=hal.item, hal=hal, tab=tab, jumlah=jumlah)


def _penugasan_milik_saya(penugasan_id):
    """Penugasan yang diminta, atau 404 bila tidak ada, 403 bila milik petugas lain."""
    t = db.get_or_404(Penugasan, penugasan_id)
    if t.petugas_id != current_user().id:
        abort(403)
    return t


@web.route('/pemeliharaan/<int:penugasan_id>')
@role_required(ROLE_PEMELIHARAAN)
def pemeliharaan_detail(penugasan_id):
    t = _penugasan_milik_saya(penugasan_id)
    return render_template('pemeliharaan_detail.html', t=t, lap=t.laporan)


@web.route('/pemeliharaan/<int:penugasan_id>/selesai', methods=['POST'])
@role_required(ROLE_PEMELIHARAAN)
def pemeliharaan_selesai(penugasan_id):
    t = _penugasan_milik_saya(penugasan_id)
    if t.status == STATUS_SELESAI:
        flash('Penugasan ini sudah selesai.', 'error')
        return redirect(url_for('web.pemeliharaan', tab='selesai'))
    else:
        catatan = request.form.get('catatan_selesai', '').strip()
        t.status = STATUS_SELESAI
        t.selesai_at = datetime.now()
        t.catatan_selesai = catatan or None
        ubah_status(t.laporan, STATUS_SELESAI, current_user().id,
                    (catatan or 'Perbaikan selesai')[:300])
        db.session.commit()
        flash('Penugasan ditandai selesai.', 'ok')
    return redirect(url_for('web.pemeliharaan'))


# ── Manajer operasional ───────────────────────────────────────

@web.route('/manajer')
@role_required(ROLE_MANAJER)
def manajer():
    def hitung(kolom):
        rows = db.session.query(kolom, func.count(LaporanKerusakan.id)).group_by(kolom).all()
        return rows

    per_status = dict(hitung(LaporanKerusakan.status))
    per_status = [(s, per_status.get(s, 0)) for s in SEMUA_STATUS]
    jml = dict(per_status)
    diterima = jml[STATUS_DIVERIFIKASI] + jml[STATUS_DITANGANI] + jml[STATUS_SELESAI]
    diputuskan = diterima + jml[STATUS_DITOLAK]
    ketepatan = f'{diterima / diputuskan * 100:.0f}%' if diputuskan else '-'
    nama_kelas = {'pothole': 'Lubang (pothole)', 'crack': 'Retak (crack)'}
    per_kelas = sorted(((nama_kelas.get(k, k), n) for k, n in hitung(LaporanKerusakan.kelas)),
                       key=lambda r: -r[1])
    per_ruas = sorted(hitung(LaporanKerusakan.ruas), key=lambda r: -r[1])

    f_status = request.args.get('status', '')
    f_ruas = request.args.get('ruas', '')
    f_kelas = request.args.get('kelas', '')
    q = LaporanKerusakan.query
    if f_status in SEMUA_STATUS:
        q = q.filter_by(status=f_status)
    if f_ruas:
        q = q.filter_by(ruas=f_ruas)
    if f_kelas:
        q = q.filter_by(kelas=f_kelas)
    hal = halaman(q.order_by(LaporanKerusakan.created_at.desc(), LaporanKerusakan.id.desc()))

    return render_template('manajer.html', total=sum(n for _, n in per_status),
                           per_status=per_status, ketepatan=ketepatan, diterima=diterima, diputuskan=diputuskan,
                           per_kelas=per_kelas, per_ruas=per_ruas,
                           laporan=hal.item, hal=hal, f_status=f_status, f_ruas=f_ruas, f_kelas=f_kelas,
                           daftar_ruas=[r for r, _ in per_ruas])

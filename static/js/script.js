const fileInput = document.getElementById('fileInput');
const imgPreview = document.getElementById('imgPreview');
const btnDetect = document.getElementById('btnDetect');
const uploadZone = document.getElementById('uploadZone');

fileInput.addEventListener('change', function (e) {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function (e) {
        document.getElementById('imgPreview').src = e.target.result;
        document.getElementById('previewWrapper').style.display = 'block'; // ← tampilkan wrapper
        uploadZone.style.display = 'none';
        btnDetect.disabled = false;
    };
    reader.readAsDataURL(file);
    resetResult();
});

uploadZone.addEventListener('dragover', function (e) {
    e.preventDefault();
    uploadZone.classList.add('dragover');
});
uploadZone.addEventListener('dragleave', function () {
    uploadZone.classList.remove('dragover');
});
uploadZone.addEventListener('drop', function (e) {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith('image/')) {
        const dt = new DataTransfer();
        dt.items.add(file);
        fileInput.files = dt.files;
        fileInput.dispatchEvent(new Event('change'));
    }
});

function resetResult() {
    document.getElementById('resultPlaceholder').style.display = 'flex';
    document.getElementById('resultContent').style.display = 'none';
}

function resetUpload() {
    fileInput.value = '';
    document.getElementById('imgPreview').src = '';
    document.getElementById('previewWrapper').style.display = 'none'; // ← sembunyikan wrapper
    uploadZone.style.display = 'block';
    btnDetect.disabled = true;
    resetResult();
}

function showToast(msg) {
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.classList.add('show');
    setTimeout(() => t.classList.remove('show'), 2500);
}

function getDotClass(cls) {
    if (cls === 'pothole') return 'dot-pothole';
    if (cls === 'crack') return 'dot-crack';
    return 'dot-default';
}

function getPrioClass(prioritas) {
    if (prioritas === 'Tinggi') return 'prio-tinggi';
    if (prioritas === 'Sedang') return 'prio-sedang';
    return 'prio-rendah';
}

setInterval(() => {
    fetch('/counts')
        .then(res => res.json())
        .then(data => {
            const el1 = document.getElementById('livePothole');
            const el2 = document.getElementById('liveCrack');
            if (el1) el1.textContent = data.pothole ?? 0;
            if (el2) el2.textContent = data.crack ?? 0;
        })
        .catch(() => {});
}, 1000);

function stopCamera() {
    fetch('/stop_camera').then(() => {
        const feed = document.getElementById('cameraFeed');
        if (feed) feed.src = '';
    });
}

// ── Tab Navigation ───────────────────────────────────────────

function showTab(tab, el) {
    // Sembunyikan semua tab
    document.getElementById('tabPrediksi').style.display = 'none';
    document.getElementById('tabKamera').style.display   = 'none';

    // Hilangkan active dari semua nav-item
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));

    // Tampilkan tab yang dipilih
    if (tab === 'prediksi') {
        document.getElementById('tabPrediksi').style.display = 'contents';
    } else {
        document.getElementById('tabKamera').style.display = 'contents';
    }

    el.classList.add('active');
}


// ── Kamera Live ──────────────────────────────────────────────

let countInterval  = null;
let historyInterval = null;
let sessionStart   = null;
let totalSession   = 0;
let sessionPothole = 0;
let sessionCrack   = 0;

function startCamera() {
    const feed        = document.getElementById('cameraFeed');
    const placeholder = document.getElementById('camPlaceholder');
    const btnStart    = document.getElementById('btnStartCam');
    const btnStop     = document.getElementById('btnStopCam');
    const dot         = document.getElementById('camDot');
    const statusText  = document.getElementById('camStatusText');

    // Tampilkan stream
    feed.src = '/video_feed';
    feed.style.display = 'block';
    placeholder.style.display = 'none';

    // Update status
    dot.style.background = '#22c55e';
    dot.style.boxShadow  = '0 0 6px #22c55e';
    statusText.textContent = 'Kamera aktif';

    // Tombol
    btnStart.disabled    = true;
    btnStart.style.opacity = '0.4';
    btnStop.disabled     = false;
    btnStop.style.opacity  = '1';

    // Catat waktu mulai
    sessionStart = new Date();
    document.getElementById('infoSesiWaktu').innerHTML = `
        <div class="info-row">
            <span class="info-key">Mulai</span>
            <span class="info-val">${sessionStart.toLocaleTimeString('id-ID')}</span>
        </div>`;

    // Polling counter
    countInterval = setInterval(() => {
        fetch('/counts')
            .then(res => res.json())
            .then(data => {
                const p = data.pothole ?? 0;
                const c = data.crack   ?? 0;

                document.getElementById('livePothole').textContent = p;
                document.getElementById('liveCrack').textContent   = c;

                // Tambah ke log jika ada deteksi baru
                const total = p + c;
                if (total > 0 && total !== (sessionPothole + sessionCrack)) {
                    addLog(p, c);
                }

                // Update total session
                if (p > sessionPothole || c > sessionCrack) {
                    totalSession   += (p - sessionPothole) + (c - sessionCrack);
                    sessionPothole  = p;
                    sessionCrack    = c;
                    document.getElementById('liveTotalSession').textContent = totalSession;
                }
            })
            .catch(() => {});
    }, 1000);

    // Polling history capture otomatis
    historyInterval = setInterval(loadHistory, 2000);
    loadHistory();
}

function stopCamera() {
    fetch('/stop_camera').then(() => {
        const feed        = document.getElementById('cameraFeed');
        const placeholder = document.getElementById('camPlaceholder');
        const btnStart    = document.getElementById('btnStartCam');
        const btnStop     = document.getElementById('btnStopCam');
        const dot         = document.getElementById('camDot');
        const statusText  = document.getElementById('camStatusText');

        feed.src = '';
        feed.style.display = 'none';
        placeholder.style.display = 'flex';
        placeholder.style.flexDirection = 'column';
        placeholder.style.alignItems = 'center';

        dot.style.background = '#6b7280';
        dot.style.boxShadow  = 'none';
        statusText.textContent = 'Kamera dihentikan';

        btnStart.disabled    = false;
        btnStart.style.opacity = '1';
        btnStop.disabled     = true;
        btnStop.style.opacity  = '0.4';

        clearInterval(countInterval);
        clearInterval(historyInterval);

        // Rekapitulasi sesi
        const now  = new Date();
        const durS = Math.floor((now - sessionStart) / 1000);
        const mnt  = Math.floor(durS / 60);
        const dtk  = durS % 60;
        document.getElementById('infoSesiWaktu').innerHTML += `
            <div class="info-row">
                <span class="info-key">Selesai</span>
                <span class="info-val">${now.toLocaleTimeString('id-ID')}</span>
            </div>
            <div class="info-row">
                <span class="info-key">Durasi</span>
                <span class="info-val">${mnt}m ${dtk}s</span>
            </div>`;

        document.getElementById('infoRekapitulasi').innerHTML = `
            <div class="info-row"><span class="info-key">Pothole</span><span class="info-val" style="color:#ef4444;font-weight:700">${sessionPothole}</span></div>
            <div class="info-row"><span class="info-key">Crack</span><span class="info-val" style="color:#eab308;font-weight:700">${sessionCrack}</span></div>
            <div class="info-row"><span class="info-key">Total</span><span class="info-val" style="font-weight:700">${totalSession}</span></div>`;
    });
}

function addLog(p, c) {
    const log = document.getElementById('liveLog');
    const now  = new Date().toLocaleTimeString('id-ID');
    const empty = log.querySelector('.empty-info');
    if (empty) empty.remove();

    const entry = document.createElement('div');
    entry.style.cssText = 'padding:3px 0; border-bottom:1px solid var(--border);';
    entry.innerHTML = `<span style="color:var(--text3)">${now}</span> — 
        <span style="color:#ef4444">pothole: ${p}</span> · 
        <span style="color:#eab308">crack: ${c}</span>`;
    log.prepend(entry);

    // Batasi log maksimal 50 entry
    const entries = log.querySelectorAll('div');
    if (entries.length > 50) entries[entries.length - 1].remove();
}

function clearLog() {
    document.getElementById('liveLog').innerHTML =
        '<div class="empty-info">Log dibersihkan</div>';
}

// ── History Capture Otomatis ─────────────────────────────────

function loadHistory() {
    fetch('/history')
        .then(res => res.json())
        .then(data => {
            const container = document.getElementById('captureHistory');
            if (!container) return;

            if (!data || data.length === 0) {
                container.innerHTML = '<div class="empty-info">Belum ada capture otomatis</div>';
                return;
            }

            container.innerHTML = '';
            data.forEach(item => {
                container.innerHTML += `
                    <div class="history-item" style="margin-bottom:10px;">
                        <img src="${item.url}?t=${Date.now()}"
                             style="width:100%;border-radius:8px;display:block;margin-bottom:4px;" />
                        <div style="font-size:11px;color:var(--text3);text-align:center">${item.timestamp}</div>
                    </div>`;
            });
        })
        .catch(() => {});
}

function clearHistory() {
    fetch('/history/clear', { method: 'POST' })
        .then(res => res.json())
        .then(() => {
            const container = document.getElementById('captureHistory');
            if (container) {
                container.innerHTML = '<div class="empty-info">Belum ada capture otomatis</div>';
            }
            showToast('History capture dibersihkan');
        })
        .catch(() => showToast('Gagal membersihkan history'));
}

// ─────────────────────────────────────────────────────────────

async function detectImage() {
    const file = fileInput.files[0];
    if (!file) return;
    const namaJalan = document.getElementById('namaJalan').value.trim();
    const kota = document.getElementById('kota').value.trim();
    const provinsi = document.getElementById('provinsi').value.trim();
    const keterangan = document.getElementById('keterangan').value.trim();

    btnDetect.disabled = true;
    document.getElementById('loadingSpin').style.display = 'block';
    document.getElementById('btnIcon').style.display = 'none';
    document.getElementById('btnText').textContent = 'Memproses...';

    const formData = new FormData();
    formData.append('image', file);
    formData.append('nama_jalan', namaJalan);
    formData.append('kota', kota);
    formData.append('provinsi', provinsi);
    formData.append('keterangan', keterangan);

    try {
        const response = await fetch('/predict', {
            method: 'POST',
            body: formData
        });
        const data = await response.json();
        if (data.error) {
            showToast('Error: ' + data.error);
            return;
        }

        document.getElementById('resultPlaceholder').style.display = 'none';
        document.getElementById('resultContent').style.display = 'block';
        document.getElementById('resultImg').src = '/' + data.result_image + '?t=' + Date.now();
        document.getElementById('statTotal').textContent = data.total;

        const jenis = new Set(data.detections.map(d => d.class)).size;
        document.getElementById('statJenis').textContent = jenis;

        const sev = data.severity;
        const badge = document.getElementById('severityBadge');
        badge.className = 'severity-badge';
        const sevClass = {
            'Baik': 'sev-baik',
            'Ringan': 'sev-ringan',
            'Sedang': 'sev-sedang',
            'Parah': 'sev-parah'
        };
        badge.classList.add(sevClass[sev.level] || 'sev-ringan');
        document.getElementById('severityText').textContent = 'Tingkat: ' + sev.level + ' — ' + sev
            .description;

        // Detail deteksi
        const list = document.getElementById('detectionList');
        list.innerHTML = '';
        if (data.total === 0) {
            list.innerHTML =
                '<div style="text-align:center;color:var(--text3);font-size:13px;padding:14px 0">Tidak ada kerusakan terdeteksi</div>';
        } else {
            data.detections.forEach((d, i) => {
                list.innerHTML += `
            <div class="detection-item">
              <div class="det-left">
                <div class="det-dot ${getDotClass(d.class)}"></div>
                <span class="det-class">${i+1}. ${d.class}</span>
              </div>
              <span class="det-conf">${d.confidence}%</span>
            </div>`;
            });
        }

        // Penanganan
        const pList = document.getElementById('penangananList');
        pList.innerHTML = '';
        if (!data.penanganan || data.penanganan.length === 0) {
            pList.innerHTML =
                '<div style="text-align:center;color:var(--text3);font-size:13px;padding:14px 0">Tidak ada rekomendasi penanganan</div>';
        } else {
            data.penanganan.forEach(p => {
                const prioClass = getPrioClass(p.prioritas);
                pList.innerHTML += `
            <div class="penanganan-item">
              <div class="penanganan-header">
                <div class="penanganan-kelas">
                  <div class="det-dot ${getDotClass(p.kelas)}"></div>
                  ${p.kelas}
                </div>
                <span class="prioritas-badge ${prioClass}">Prioritas ${p.prioritas}</span>
              </div>
              <div class="penanganan-body">
                <div class="penanganan-metode">${p.metode}</div>
                <div class="penanganan-desc">${p.deskripsi}</div>
              </div>
            </div>`;
            });
        }

        // Info lokasi
        const now = new Date();
        const tgl = now.toLocaleDateString('id-ID', {
            day: '2-digit',
            month: 'long',
            year: 'numeric'
        });
        const jam = now.toLocaleTimeString('id-ID', {
            hour: '2-digit',
            minute: '2-digit'
        });

        document.getElementById('infoLokasi').innerHTML =
            `
        <div class="info-row"><span class="info-key">Nama Jalan</span><span class="info-val">${namaJalan || '-'}</span></div>
        <div class="info-row"><span class="info-key">Kota</span><span class="info-val">${kota || '-'}</span></div>
        <div class="info-row"><span class="info-key">Provinsi</span><span class="info-val">${provinsi || '-'}</span></div>`;

        document.getElementById('infoWaktu').innerHTML = `
        <div class="info-row"><span class="info-key">Tanggal</span><span class="info-val">${tgl}</span></div>
        <div class="info-row"><span class="info-key">Jam</span><span class="info-val">${jam}</span></div>`;

        document.getElementById('infoKeterangan').innerHTML = keterangan ?
            `<div style="font-size:12px;color:var(--text);line-height:1.6">${keterangan}</div>` :
            `<div class="empty-info">Tidak ada keterangan</div>`;

        showToast('Deteksi selesai — ' + data.total + ' kerusakan ditemukan');

    } catch (err) {
        showToast('Terjadi kesalahan: ' + err.message);
    } finally {
        btnDetect.disabled = false;
        document.getElementById('loadingSpin').style.display = 'none';
        document.getElementById('btnIcon').style.display = 'block';
        document.getElementById('btnText').textContent = 'Deteksi Kerusakan';
    }
}
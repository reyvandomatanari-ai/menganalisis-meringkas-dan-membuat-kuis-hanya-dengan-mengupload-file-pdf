const dropZone = document.getElementById('drop-zone');
const pdfInput = document.getElementById('pdf-input');
const fileLabel = document.getElementById('file-label');
const btnProses = document.getElementById('btn-proses');
let selectedFile = null;
let skor = 0;
let currentData = null;

const ekstensiValid = ['.pdf', '.docx', '.pptx', '.txt', '.md'];

dropZone.addEventListener('click', () => pdfInput.click());

dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('dragover');
});

dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('dragover');
});

dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    if (e.dataTransfer.files.length > 0) {
        const file = e.dataTransfer.files[0];
        const nama = file.name.toLowerCase();
        if (ekstensiValid.some(ext => nama.endsWith(ext))) {
            selectedFile = file;
            fileLabel.textContent = `✅ File terpilih: ${selectedFile.name}`;
            btnProses.disabled = false;
        } else {
            alert('Harap unggah file berformat PDF, DOCX, PPTX, TXT, atau MD.');
        }
    }
});

pdfInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        selectedFile = e.target.files[0];
        fileLabel.textContent = `✅ File terpilih: ${selectedFile.name}`;
        btnProses.disabled = false;
    }
});

btnProses.addEventListener('click', async () => {
    if (!selectedFile) return;

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('jumlah_soal', document.getElementById('jumlah-soal').value);

    document.getElementById('loading').classList.remove('hidden');
    document.getElementById('hasil-section').classList.add('hidden');
    btnProses.disabled = true;

    try {
        const res = await fetch('/api/analyze', { method: 'POST', body: formData });
        const data = await res.json();

        if (!res.ok) throw new Error(data.detail || 'Gagal memproses dokumen');

        currentData = data;
        tampilkanHasil(data);
    } catch (err) {
        alert('Error: ' + err.message);
    } finally {
        document.getElementById('loading').classList.add('hidden');
        btnProses.disabled = false;
    }
});

function tampilkanHasil(data) {
    document.getElementById('doc-title').textContent = data.judul_dokumen || 'Hasil Analisis';
    
    const listRingkasan = document.getElementById('list-ringkasan');
    listRingkasan.innerHTML = '';
    data.ringkasan.forEach(poin => {
        const li = document.createElement('li');
        li.textContent = poin;
        listRingkasan.appendChild(li);
    });

    skor = 0;
    document.getElementById('skor-nilai').textContent = skor;
    document.getElementById('skor-total').textContent = data.kuis.length;
    
    const containerKuis = document.getElementById('container-kuis');
    containerKuis.innerHTML = '';

    data.kuis.forEach((item, index) => {
        const div = document.createElement('div');
        div.className = 'soal-item';
        div.innerHTML = `<h4>${index + 1}. ${item.pertanyaan}</h4>`;

        const penjelasanDiv = document.createElement('div');
        penjelasanDiv.className = 'penjelasan hidden';
        penjelasanDiv.innerHTML = `💡 <strong>Pembahasan:</strong> ${item.penjelasan}`;

        item.pilihan.forEach(opsi => {
            const btn = document.createElement('button');
            btn.className = 'opsi-btn';
            btn.textContent = opsi;
            btn.onclick = () => {
                const semuaBtn = div.querySelectorAll('.opsi-btn');
                semuaBtn.forEach(b => b.disabled = true);

                if (opsi === item.jawaban_benar) {
                    btn.classList.add('benar');
                    skor++;
                    document.getElementById('skor-nilai').textContent = skor;
                } else {
                    btn.classList.add('salah');
                    semuaBtn.forEach(b => {
                        if (b.textContent === item.jawaban_benar) b.classList.add('benar');
                    });
                }
                penjelasanDiv.classList.remove('hidden');
            };
            div.appendChild(btn);
        });

        div.appendChild(penjelasanDiv);
        containerKuis.appendChild(div);
    });

    document.getElementById('hasil-section').classList.remove('hidden');
}

function bukaTab(event, namaTab) {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    
    event.currentTarget.classList.add('active');
    document.getElementById('tab-' + namaTab).classList.add('active');
}

async function prosesUnduhPDF(tipe, namaFile, btnId) {
    if (!currentData) return;
    const btn = document.getElementById(btnId);
    const teksAsli = btn.textContent;
    btn.disabled = true;
    btn.textContent = '⏳ Menyiapkan PDF...';

    try {
        const res = await fetch('/api/download-pdf', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                tipe: tipe,
                judul: currentData.judul_dokumen || 'Dokumen',
                ringkasan: currentData.ringkasan || [],
                kuis: currentData.kuis || []
            })
        });
        if (!res.ok) throw new Error('Gagal membuat file PDF dari server');
        
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = namaFile;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    } catch (err) {
        alert('Error unduh PDF: ' + err.message);
    } finally {
        btn.disabled = false;
        btn.textContent = teksAsli;
    }
}

function downloadRingkasanPDF() {
    prosesUnduhPDF('ringkasan', 'Ringkasan_DocuMind.pdf', 'btn-dl-ringkasan');
}

function downloadKuisPDF() {
    prosesUnduhPDF('kuis', 'Kuis_DocuMind.pdf', 'btn-dl-kuis');
}

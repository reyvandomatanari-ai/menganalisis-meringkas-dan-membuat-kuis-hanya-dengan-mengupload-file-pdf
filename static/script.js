const dropZone = document.getElementById('drop-zone');
const pdfInput = document.getElementById('pdf-input');
const fileLabel = document.getElementById('file-label');
const btnProses = document.getElementById('btn-proses');
let selectedFile = null;
let skor = 0;
let currentData = null;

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
        if (file.type === 'application/pdf') {
            selectedFile = file;
            fileLabel.textContent = `✅ File terpilih: ${selectedFile.name}`;
            btnProses.disabled = false;
        } else {
            alert('Harap unggah file berformat PDF.');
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

        if (!res.ok) throw new Error(data.detail || 'Gagal memproses PDF');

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

function tulisTeksKePDF(doc, teks, x, y, maxWidth, lineHeight) {
    const baris = doc.splitTextToSize(teks, maxWidth);
    baris.forEach(line => {
        if (y > 280) {
            doc.addPage();
            y = 20;
        }
        doc.text(line, x, y);
        y += lineHeight;
    });
    return y;
}

function downloadRingkasanPDF() {
    if (!currentData) return;
    const { jsPDF } = window.jspdf;
    const doc = new jsPDF();
    
    let y = 20;
    doc.setFont("helvetica", "bold");
    doc.setFontSize(16);
    y = tulisTeksKePDF(doc, "RINGKASAN MATERI: " + (currentData.judul_dokumen || "Dokumen"), 15, y, 180, 8);
    y += 5;

    doc.setFont("helvetica", "normal");
    doc.setFontSize(11);
    currentData.ringkasan.forEach((poin) => {
        y = tulisTeksKePDF(doc, "- " + poin, 15, y, 180, 6);
        y += 3;
    });

    doc.save("Ringkasan_DocuMind.pdf");
}

function downloadKuisPDF() {
    if (!currentData) return;
    const { jsPDF } = window.jspdf;
    const doc = new jsPDF();
    
    let y = 20;
    doc.setFont("helvetica", "bold");
    doc.setFontSize(16);
    y = tulisTeksKePDF(doc, "LATIHAN KUIS: " + (currentData.judul_dokumen || "Dokumen"), 15, y, 180, 8);
    y += 5;

    doc.setFontSize(11);
    currentData.kuis.forEach((item, index) => {
        doc.setFont("helvetica", "bold");
        y = tulisTeksKePDF(doc, `${index + 1}. ${item.pertanyaan}`, 15, y, 180, 6);
        
        doc.setFont("helvetica", "normal");
        item.pilihan.forEach(opsi => {
            y = tulisTeksKePDF(doc, `   ${opsi}`, 18, y, 175, 6);
        });
        y += 4;
    });

    doc.addPage();
    y = 20;
    doc.setFont("helvetica", "bold");
    doc.setFontSize(14);
    doc.text("KUNCI JAWABAN & PEMBAHASAN", 15, y);
    y += 10;

    doc.setFontSize(11);
    currentData.kuis.forEach((item, index) => {
        doc.setFont("helvetica", "bold");
        y = tulisTeksKePDF(doc, `${index + 1}. Jawaban: ${item.jawaban_benar}`, 15, y, 180, 6);
        doc.setFont("helvetica", "normal");
        y = tulisTeksKePDF(doc, `   Pembahasan: ${item.penjelasan}`, 15, y, 180, 6);
        y += 4;
    });

    doc.save("Kuis_DocuMind.pdf");
}

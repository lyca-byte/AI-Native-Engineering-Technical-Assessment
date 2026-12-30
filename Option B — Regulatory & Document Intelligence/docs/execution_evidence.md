# Execution Evidence
## Compliance Obligation Intelligence (COI)

**Assessment:** AI Solution Engineer Assessment 2027  
**Selected Project:** Option B — Regulatory & Document Intelligence  
**Evidence Date:** December 31, 2026  
**Environment:** Local development

---

## 1. Environment and Configuration

The project was developed and tested using:

| Component | Configuration |
|---|---|
| Operating System | Windows |
| Python | 3.10.0 |
| Virtual Environment | Project-local `.venv` |
| Test Framework | pytest 9.1.1 |
| Backend | FastAPI and Uvicorn |
| Database | SQLite |
| ORM | SQLAlchemy 2.0.59 |
| Validation | Pydantic 2.14.4 |
| LLM Integration | Google Gen AI SDK 2.33.0 |
| Gemini Model | `gemini-3.5-flash-lite` |
| Frontend | HTML, CSS, Vanilla JavaScript |

The Gemini API key is stored in `.env`, which is excluded from version control. `.env.example` provides the required configuration variable names without containing a real API key.

### Local Application Addresses

- Backend: `http://127.0.0.1:8000`
- API documentation: `http://127.0.0.1:8000/docs`
- Frontend: `http://127.0.0.1:5500`

---

## 2. Document Ingestion Evidence

Five synthetic Markdown documents were loaded from `data/documents/`.

| Document ID | Access Level | Extracted Obligations |
|---|---|---:|
| ADV-001 | Internal | 3 |
| POL-001 | Public | 3 |
| POL-002 | Public | 4 |
| REG-001 | Internal | 5 |
| REG-002 | Restricted | 6 |
| **Total** | | **21** |

### Dataset Validation

The following checks were executed:

| Validation | Result |
|---|---|
| Five documents loaded | PASS |
| Unique document IDs | PASS |
| Valid access levels | PASS |
| 28 numbered sections extracted | PASS |
| Source offsets validated | PASS |
| Adversarial content preserved | PASS |
| Source text preserved | PASS |

The document loader was tested with valid and invalid input, including missing metadata and documents without numbered sections.

The loader test suite passed all eight tests.

### Ingestion Script

Command:

```powershell
python -m scripts.ingest_documents
```

Recorded output:

```text
Ingested: ADV-001 | Access: internal | Obligations: 3
Ingested: POL-001 | Access: public | Obligations: 3
Ingested: POL-002 | Access: public | Obligations: 4
Ingested: REG-001 | Access: internal | Obligations: 5
Ingested: REG-002 | Access: restricted | Obligations: 6

Ingestion completed.
Documents processed: 5
Obligations extracted: 21
```

---

## 3. Database Persistence Evidence

SQLAlchemy models were created for `documents` and `obligations`.

The database was inspected after ingestion.

| Database Check | Recorded Result |
|---|---|
| Documents table | Present |
| Obligations table | Present |
| Persisted documents | 5 |
| Persisted obligations | 21 |
| Internal documents | 2 |
| Public documents | 2 |
| Restricted documents | 1 |

Persistence tests covered:
- Creating a document with its obligations.
- Re-ingesting a document and replacing existing obligations without duplicates.
- Rejecting obligations associated with a different document.
- Rolling back a transaction when commit fails.

**Test result:** 4/4 persistence tests passed.

---

## 4. Role-Based Access Control Evidence

Three demonstration roles were tested.

| Role | Accessible Documents | Accessible Obligations |
|---|---:|---:|
| Viewer | 2 | 7 |
| Analyst | 4 | 15 |
| Compliance Officer | 5 | 21 |

### Access Validation

Observed behavior:

- Viewer could access public documents only.
- Analyst could access public and internal documents.
- Compliance Officer could access public, internal, and restricted documents.
- Restricted document REG-002 was not returned to Viewer or Analyst.
- An inaccessible document ID and a nonexistent document ID produced equivalent empty-obligation behavior.

The same access behavior was checked through the backend services, registry API, and frontend role selector.

### Registry API

Endpoint:

```http
GET /api/v1/registry?role=viewer
```

The registry API was tested with all three roles.

Additional filter tests verified:
- Filtering by document ID.
- Filtering by obligation type.
- Preserving role-accessible totals when filters are applied.
- Returning no obligations when a role cannot access the requested document.

Recorded API and service test results:

- Registry service: 8/8 passed.
- Registry API: 5/5 passed.

---

## 5. Grounded Question Answering Evidence

The QA endpoint was tested through FastAPI and the frontend.

Endpoint:

```http
POST /api/v1/qa
```

Example request:

```json
{
  "role": "viewer",
  "question": "What must employees include in their monthly compliance activity report?"
}
```

### Gemini Connection Test

Command:

```powershell
python -m scripts.test_gemini_connection
```

Recorded output:

```text
Gemini API response:
Gemini connection successful.
GEMINI CONNECTION: SUCCESS
```

This confirms that the configured Gemini API integration successfully generated a response.

### Grounded QA Integration Test

Command:

```powershell
python -m scripts.test_grounded_qa
```

The direct service integration test successfully returned an answer and source references for the monthly compliance report question.

The response referenced POL-001, including Section 1.2, which describes the required report contents.

The script reported:

```text
GROUNDED Q&A: SUCCESS
```

This script confirms that source references were returned. It is not an independent factual verification of every generated answer claim.

### Role-Aware Question Testing

| Scenario | Expected Behavior | Observed Result |
|---|---|---|
| Viewer asks about public reporting requirements | Answer from public evidence | Answer returned with public sources |
| Viewer asks about internal training | Insufficient evidence | Insufficient evidence returned |
| Analyst asks about internal training | Answer from internal evidence | Answer returned with REG-001 |
| Compliance Officer asks about incident reporting | Answer from restricted evidence | Answer returned with REG-002 |
| Compliance Officer asks for unsupported salary increase percentage | No fabricated percentage | Insufficient evidence returned |

The tests confirmed that lower-access roles did not receive restricted document references in their retrieved context.

---

## 6. Frontend Functional Evidence

The frontend was tested in a browser while the backend was running locally.

### Registry Tests

| Test | Expected Result | Result |
|---|---|---|
| Select Viewer | 2 documents and 7 obligations | PASS |
| Select Analyst | 4 documents and 15 obligations | PASS |
| Select Compliance Officer | 5 documents and 21 obligations | PASS |
| Filter Analyst by REG-001 | 5 matching obligations | PASS |
| Filter Compliance Officer by Prohibition | 1 matching obligation | PASS |
| Filter Compliance Officer by REG-002 Requirement | 6 matching obligations | PASS |

### Q&A Tests

The following scenarios were exercised:

- Public monthly report question.
- Viewer asking about internal training.
- Analyst asking about internal training.
- Compliance Officer asking about incident reporting.
- Unsupported salary increase question.

The frontend displayed answers and associated source references. The insufficient-evidence scenario did not display a fabricated salary percentage.

### Markdown Rendering

Gemini responses initially displayed some raw Markdown syntax in the interface.

A lightweight formatting implementation was added using DOM APIs rather than introducing an external frontend dependency.

The revised display was checked in the browser and confirmed to render safely without the previously observed raw Markdown artifacts.

---

## 7. Failure Handling and Recovery Evidence

### 7.1 Gemini Model Configuration

The initial model configuration using `gemini-2.5-flash` returned HTTP 404 because the model was unavailable for the account.

The configuration was changed to `gemini-3.5-flash-lite`.

A subsequent live Gemini connection test succeeded.

### 7.2 Malformed Gemini Responses

Gemini response validation was strengthened to reject:
- Missing response text.
- Empty response text.
- Non-string response text.

These failures raise a runtime error rather than being treated as valid answers.

The Gemini client test suite passed all six tests after this change.

### 7.3 Backend Unavailable

The FastAPI backend was stopped while the frontend remained open.

A question submission resulted in a `Failed to fetch` error, and the frontend displayed that source information was unavailable.

The backend was restarted and the health endpoint returned:

```json
{
  "status": "ok",
  "message": "Compliance Obligation Intelligence API is running."
}
```

The frontend was refreshed. The registry loaded again and a subsequent Q&A request returned an answer and source references.

This verified recovery after the backend became available again.

### 7.4 Pytest Compatibility Issue

The initial pytest 9.2.0 installation produced a startup error in the Python 3.10.0 environment:

```text
AttributeError: 'NodeId' object has no attribute '_str_cache'
```

The issue was reproduced and traced to a compatibility problem involving the Python 3.10.0 runtime and pytest's dataclass-slots behavior.

The project switched to pytest 9.1.1. The test suite then executed successfully.

---

## 8. Final Automated Test Results

The final regression run was executed using the Option B project-local virtual environment.

Command:

```powershell
python -m pytest -v --tb=short
```

Recorded environment:
- Python 3.10.0
- pytest 9.1.1

Final result:

```text
78 collected
78 passed
0 failed
2 warnings
```

The two warnings concerned:
- OpenTelemetry `_logs` deprecation.
- Starlette/httpx test client deprecation.

### Test Coverage Summary

The automated suite covers:

- Document loading and metadata validation.
- Section extraction and source offsets.
- Obligation extraction and schema validation.
- Document persistence and transaction rollback.
- Role access and unauthorized retrieval.
- Keyword-based retrieval.
- Gemini client validation and error handling.
- Grounded QA and insufficient evidence.
- QA API request and response behavior.
- Registry service and API behavior.

---

## 9. Known Limitations

The recorded evidence demonstrates the implemented prototype behavior, but does not establish production-grade compliance accuracy or security.

Known limitations include:

1. Only Markdown document ingestion is supported.
2. Rule-based extraction may miss complex or alternative obligation wording.
3. Confidence values are not calibrated.
4. Keyword retrieval can miss semantic matches or return weakly relevant sources.
5. Generated claims are not independently verified against every cited source.
6. The role selector is not authenticated and must not be treated as production authorization.
7. Prompt-injection resistance has not been comprehensively tested.
8. The current database and retrieval approach target a small dataset.
9. The prototype has not undergone production deployment or load testing.

---

## 10. Evidence Summary

The recorded implementation and tests demonstrate:

- Successful ingestion of five synthetic documents.
- Extraction and persistence of 21 obligations.
- Preservation of 28 numbered document sections and source offsets.
- Role-based access filtering for three demonstration roles.
- Successful live Gemini API integration.
- Grounded question answering with source references.
- Registry and Q&A frontend functionality.
- Handling of malformed model responses and backend unavailability.
- Successful recovery after backend restart.
- Final automated regression result of 78 passing tests.

These results support the completion of the COI assessment prototype within the tested local development environment.

---
<!-- 
**End of Execution Evidence — English Version**

---

# Bukti Eksekusi
## Compliance Obligation Intelligence (COI)

**Assessment:** AI Solution Engineer Assessment 2027  
**Proyek yang Dipilih:** Option B — Regulatory & Document Intelligence  
**Tanggal Bukti:** 31 Desember 2026  
**Environment:** Pengembangan lokal

---

## 1. Environment dan Konfigurasi

Proyek dikembangkan dan diuji menggunakan:

| Komponen | Konfigurasi |
|---|---|
| Sistem Operasi | Windows |
| Python | 3.10.0 |
| Virtual Environment | `.venv` lokal proyek |
| Test Framework | pytest 9.1.1 |
| Backend | FastAPI dan Uvicorn |
| Database | SQLite |
| ORM | SQLAlchemy 2.0.59 |
| Validasi | Pydantic 2.14.4 |
| Integrasi LLM | Google Gen AI SDK 2.33.0 |
| Model Gemini | `gemini-3.5-flash-lite` |
| Frontend | HTML, CSS, Vanilla JavaScript |

Gemini API key disimpan di `.env`, yang dikecualikan dari version control. File `.env.example` menyediakan nama variabel konfigurasi yang diperlukan tanpa memuat API key asli.

### Alamat Aplikasi Lokal

- Backend: `http://127.0.0.1:8000`
- Dokumentasi API: `http://127.0.0.1:8000/docs`
- Frontend: `http://127.0.0.1:5500`

---

## 2. Bukti Document Ingestion

Lima dokumen Markdown sintetis dimuat dari `data/documents/`.

| ID Dokumen | Tingkat Akses | Kewajiban yang Diekstrak |
|---|---|---:|
| ADV-001 | Internal | 3 |
| POL-001 | Public | 3 |
| POL-002 | Public | 4 |
| REG-001 | Internal | 5 |
| REG-002 | Restricted | 6 |
| **Total** | | **21** |

### Validasi Dataset

Pemeriksaan berikut telah dijalankan:

| Validasi | Hasil |
|---|---|
| Lima dokumen berhasil dimuat | PASS |
| ID dokumen unik | PASS |
| Tingkat akses valid | PASS |
| 28 bagian bernomor berhasil diekstrak | PASS |
| Source offset tervalidasi | PASS |
| Konten adversarial dipertahankan | PASS |
| Teks sumber dipertahankan | PASS |

Document loader diuji menggunakan input valid dan tidak valid, termasuk metadata yang hilang dan dokumen tanpa bagian bernomor.

Seluruh delapan pengujian document loader berhasil.

### Script Ingestion

Perintah:

```powershell
python -m scripts.ingest_documents
```

Output yang tercatat:

```text
Ingested: ADV-001 | Access: internal | Obligations: 3
Ingested: POL-001 | Access: public | Obligations: 3
Ingested: POL-002 | Access: public | Obligations: 4
Ingested: REG-001 | Access: internal | Obligations: 5
Ingested: REG-002 | Access: restricted | Obligations: 6

Ingestion completed.
Documents processed: 5
Obligations extracted: 21
```

---

## 3. Bukti Database Persistence

Model SQLAlchemy dibuat untuk tabel `documents` dan `obligations`.

Database diperiksa setelah proses ingestion.

| Pemeriksaan Database | Hasil yang Tercatat |
|---|---|
| Tabel documents | Tersedia |
| Tabel obligations | Tersedia |
| Dokumen tersimpan | 5 |
| Kewajiban tersimpan | 21 |
| Dokumen internal | 2 |
| Dokumen public | 2 |
| Dokumen restricted | 1 |

Pengujian persistence mencakup:
- Membuat dokumen beserta kewajibannya.
- Melakukan ingestion ulang dan mengganti kewajiban lama tanpa duplikasi.
- Menolak kewajiban yang terhubung dengan dokumen berbeda.
- Melakukan rollback transaksi ketika commit gagal.

**Hasil pengujian:** 4/4 persistence test berhasil.

---

## 4. Bukti Role-Based Access Control

Tiga peran demonstrasi telah diuji.

| Peran | Dokumen yang Dapat Diakses | Kewajiban yang Dapat Diakses |
|---|---:|---:|
| Viewer | 2 | 7 |
| Analyst | 4 | 15 |
| Compliance Officer | 5 | 21 |

### Validasi Akses

Perilaku yang diamati:

- Viewer hanya dapat mengakses dokumen public.
- Analyst dapat mengakses dokumen public dan internal.
- Compliance Officer dapat mengakses dokumen public, internal, dan restricted.
- Dokumen restricted REG-002 tidak dikembalikan kepada Viewer atau Analyst.
- ID dokumen yang tidak dapat diakses dan ID yang tidak ditemukan menghasilkan perilaku empty-obligation yang setara.

Perilaku akses yang sama diperiksa melalui backend service, registry API, dan frontend role selector.

### Registry API

Endpoint:

```http
GET /api/v1/registry?role=viewer
```

Registry API diuji menggunakan ketiga peran.

Pengujian filter tambahan memverifikasi:
- Filter berdasarkan ID dokumen.
- Filter berdasarkan jenis kewajiban.
- Total data yang dapat diakses berdasarkan peran tetap sama ketika filter diterapkan.
- Tidak mengembalikan kewajiban ketika peran tidak memiliki akses ke dokumen yang diminta.

Hasil pengujian API dan service yang tercatat:

- Registry service: 8/8 berhasil.
- Registry API: 5/5 berhasil.

---

## 5. Bukti Grounded Question Answering

Endpoint QA diuji melalui FastAPI dan frontend.

Endpoint:

```http
POST /api/v1/qa
```

Contoh request:

```json
{
  "role": "viewer",
  "question": "What must employees include in their monthly compliance activity report?"
}
```

### Pengujian Koneksi Gemini

Perintah:

```powershell
python -m scripts.test_gemini_connection
```

Output yang tercatat:

```text
Gemini API response:
Gemini connection successful.
GEMINI CONNECTION: SUCCESS
```

Hasil ini mengonfirmasi bahwa integrasi Gemini API yang dikonfigurasi berhasil menghasilkan respons.

### Pengujian Integrasi Grounded QA

Perintah:

```powershell
python -m scripts.test_grounded_qa
```

Pengujian integrasi service secara langsung berhasil mengembalikan jawaban dan referensi sumber untuk pertanyaan mengenai laporan compliance bulanan.

Respons merujuk pada POL-001, termasuk Section 1.2 yang menjelaskan isi laporan yang diwajibkan.

Script melaporkan:

```text
GROUNDED Q&A: SUCCESS
```

Script ini mengonfirmasi bahwa referensi sumber berhasil dikembalikan. Hasil tersebut bukan verifikasi faktual independen terhadap setiap klaim jawaban yang dihasilkan.

### Pengujian Pertanyaan Berdasarkan Role

| Skenario | Perilaku yang Diharapkan | Hasil yang Diamati |
|---|---|---|
| Viewer bertanya tentang persyaratan pelaporan public | Jawaban dari bukti public | Jawaban diberikan dengan sumber public |
| Viewer bertanya tentang pelatihan internal | Insufficient evidence | Insufficient evidence dikembalikan |
| Analyst bertanya tentang pelatihan internal | Jawaban dari bukti internal | Jawaban diberikan dengan REG-001 |
| Compliance Officer bertanya tentang pelaporan insiden | Jawaban dari bukti restricted | Jawaban diberikan dengan REG-002 |
| Compliance Officer bertanya tentang persentase kenaikan gaji tanpa bukti | Tidak membuat persentase | Insufficient evidence dikembalikan |

Pengujian mengonfirmasi bahwa peran dengan tingkat akses lebih rendah tidak menerima referensi dokumen restricted dalam konteks hasil retrieval.

---

## 6. Bukti Fungsional Frontend

Frontend diuji melalui browser ketika backend berjalan secara lokal.

### Pengujian Registry

| Pengujian | Hasil yang Diharapkan | Hasil |
|---|---|---|
| Memilih Viewer | 2 dokumen dan 7 kewajiban | PASS |
| Memilih Analyst | 4 dokumen dan 15 kewajiban | PASS |
| Memilih Compliance Officer | 5 dokumen dan 21 kewajiban | PASS |
| Filter Analyst berdasarkan REG-001 | 5 kewajiban yang cocok | PASS |
| Filter Compliance Officer berdasarkan Prohibition | 1 kewajiban yang cocok | PASS |
| Filter Compliance Officer berdasarkan REG-002 Requirement | 6 kewajiban yang cocok | PASS |

### Pengujian Q&A

Skenario berikut telah dicoba:

- Pertanyaan laporan bulanan public.
- Viewer bertanya tentang pelatihan internal.
- Analyst bertanya tentang pelatihan internal.
- Compliance Officer bertanya tentang pelaporan insiden.
- Pertanyaan mengenai kenaikan gaji yang tidak didukung bukti.

Frontend menampilkan jawaban beserta referensi sumber. Pada skenario insufficient evidence, sistem tidak menampilkan persentase kenaikan gaji yang dibuat-buat.

### Markdown Rendering

Respons Gemini awalnya menampilkan sebagian sintaks Markdown secara mentah di antarmuka.

Implementasi formatter ringan ditambahkan menggunakan DOM API tanpa menambahkan dependensi frontend eksternal.

Tampilan yang telah diperbaiki diperiksa melalui browser dan dikonfirmasi dapat menampilkan format dengan aman tanpa artefak Markdown mentah yang sebelumnya terlihat.

---

## 7. Bukti Penanganan Error dan Recovery

### 7.1 Konfigurasi Model Gemini

Konfigurasi awal menggunakan `gemini-2.5-flash` menghasilkan HTTP 404 karena model tersebut tidak tersedia untuk akun yang digunakan.

Konfigurasi diubah menjadi `gemini-3.5-flash-lite`.

Pengujian koneksi Gemini langsung setelah perubahan berhasil.

### 7.2 Respons Gemini yang Tidak Valid

Validasi respons Gemini diperkuat untuk menolak:
- Respons tanpa teks.
- Respons teks kosong.
- Respons teks dengan tipe data selain string.

Kondisi tersebut menghasilkan runtime error dan tidak diperlakukan sebagai jawaban yang valid.

Gemini client test suite berhasil menjalankan seluruh enam pengujian setelah perubahan.

### 7.3 Backend Tidak Tersedia

Backend FastAPI dihentikan sementara frontend tetap terbuka.

Pengiriman pertanyaan menghasilkan error `Failed to fetch`, dan frontend menampilkan informasi bahwa sumber tidak tersedia.

Backend kemudian dijalankan kembali dan health endpoint mengembalikan:

```json
{
  "status": "ok",
  "message": "Compliance Obligation Intelligence API is running."
}
```

Frontend di-refresh. Registry kembali dimuat dan permintaan Q&A berikutnya berhasil mengembalikan jawaban beserta referensi sumber.

Pengujian ini memverifikasi pemulihan setelah backend kembali tersedia.

### 7.4 Masalah Kompatibilitas Pytest

Instalasi awal pytest 9.2.0 menghasilkan error saat startup pada environment Python 3.10.0:

```text
AttributeError: 'NodeId' object has no attribute '_str_cache'
```

Masalah tersebut berhasil direproduksi dan ditelusuri ke isu kompatibilitas antara runtime Python 3.10.0 dan perilaku dataclass-slots pada pytest.

Proyek kemudian menggunakan pytest 9.1.1. Setelah perubahan, test suite dapat dijalankan dengan sukses.

---

## 8. Hasil Automated Test Akhir

Pengujian regresi terakhir dijalankan menggunakan virtual environment lokal milik proyek Option B.

Perintah:

```powershell
python -m pytest -v --tb=short
```

Environment yang tercatat:
- Python 3.10.0
- pytest 9.1.1

Hasil akhir:

```text
78 collected
78 passed
0 failed
2 warnings
```

Dua warning berkaitan dengan:
- Deprecation OpenTelemetry `_logs`.
- Deprecation test client Starlette/httpx.

### Ringkasan Cakupan Pengujian

Automated test mencakup:

- Document loading dan validasi metadata.
- Ekstraksi bagian dan source offset.
- Obligation extraction dan schema validation.
- Document persistence dan transaction rollback.
- Role access dan unauthorized retrieval.
- Keyword-based retrieval.
- Validasi dan error handling Gemini client.
- Grounded QA dan insufficient evidence.
- Perilaku request dan response QA API.
- Perilaku registry service dan API.

---

## 9. Keterbatasan yang Diketahui

Bukti yang tercatat menunjukkan perilaku prototipe yang telah diimplementasikan, tetapi tidak membuktikan akurasi compliance atau keamanan tingkat produksi.

Keterbatasan yang diketahui:

1. Ingestion hanya mendukung dokumen Markdown.
2. Ekstraksi berbasis aturan dapat melewatkan redaksi kewajiban yang kompleks atau berbeda.
3. Nilai confidence belum dikalibrasi.
4. Keyword retrieval dapat melewatkan kecocokan semantik atau mengembalikan sumber dengan relevansi rendah.
5. Klaim yang dihasilkan belum diverifikasi secara independen terhadap setiap sumber yang dikutip.
6. Role selector belum menggunakan autentikasi dan tidak boleh dianggap sebagai otorisasi produksi.
7. Ketahanan terhadap prompt injection belum diuji secara menyeluruh.
8. Pendekatan database dan retrieval saat ini ditujukan untuk dataset kecil.
9. Prototipe belum menjalani production deployment atau load testing.

---

## 10. Ringkasan Bukti

Implementasi dan pengujian yang tercatat menunjukkan:

- Lima dokumen sintetis berhasil di-ingest.
- Sebanyak 21 kewajiban berhasil diekstrak dan disimpan.
- Sebanyak 28 bagian dokumen dan source offset berhasil dipertahankan.
- Penyaringan akses berdasarkan tiga peran demonstrasi berhasil.
- Integrasi Gemini API langsung berhasil.
- Grounded question answering berhasil mengembalikan referensi sumber.
- Fungsionalitas registry dan Q&A frontend berhasil diuji.
- Penanganan respons model tidak valid dan backend tidak tersedia telah diuji.
- Pemulihan setelah backend dijalankan kembali berhasil.
- Hasil akhir automated regression adalah 78 pengujian berhasil.

Hasil tersebut mendukung penyelesaian prototipe assessment COI dalam environment pengembangan lokal yang telah diuji.

--- -->

<!-- **Akhir Bukti Eksekusi** -->
# RiskLens — Sistem Investigasi Risiko Fraud Digital Wallet

**Versi Dokumen:** 3.1  
**Tanggal awal:** 28 Desember 2026  
**Penyelarasan implementasi:** 30 Desember 2026  
**Jenis Pemrosesan:** Batch Processing (bukan Real-Time Streaming)

---

# 1. Gambaran Aplikasi
## 1.1 Deskripsi Aplikasi

RiskLens adalah aplikasi investigasi risiko fraud pada layanan digital wallet yang membantu fraud analyst mengidentifikasi, memprioritaskan, dan menganalisis aktivitas pelanggan yang mencurigakan.

Sistem menggunakan data aktivitas pelanggan, perangkat, login, dan transaksi untuk menghasilkan risk score, mendeteksi pola aktivitas tidak biasa, serta menyajikan daftar pelanggan yang perlu diperiksa lebih lanjut.

Sistem menggunakan pendekatan batch processing. Artinya, data dikumpulkan dan diproses dalam satu rangkaian proses, bukan diproses secara langsung ketika setiap transaksi terjadi.

Dataset dibuat secara sintetis menggunakan Python dan disimpan dalam format CSV. Pandas digunakan untuk membaca, membersihkan, memvalidasi, menggabungkan, dan menganalisis data.

## 1.2 Permasalahan

Aktivitas mencurigakan pada layanan digital wallet dapat muncul dalam berbagai bentuk, seperti:

- Peningkatan frekuensi transaksi secara tiba-tiba.
- Transaksi dengan nominal yang tidak biasa.
- Percobaan login gagal secara berulang.
- Penggunaan perangkat baru.
- Beberapa akun menggunakan perangkat yang sama.
- Perubahan lokasi login dalam waktu yang berdekatan.
- Pola aktivitas yang berbeda dari kebiasaan pelanggan.

Pemeriksaan secara manual terhadap seluruh aktivitas pelanggan dapat menyulitkan analyst, terutama ketika jumlah pelanggan dan transaksi cukup banyak.

RiskLens bertujuan membantu proses tersebut dengan mengolah data historis dan menghasilkan prioritas investigasi berdasarkan indikator risiko yang dapat dijelaskan.

## 1.3 Tujuan

1. Membuat dataset sintetis yang merepresentasikan aktivitas digital wallet selama dua bulan.
2. Mengidentifikasi dan menangani masalah kualitas data.
3. Menghasilkan fitur berdasarkan riwayat aktivitas pelanggan.
4. Mengembangkan metode penilaian risiko berbasis aturan.
5. Menggunakan metode anomaly detection sebagai pendekatan alternatif.
6. Membandingkan hasil kedua metode.
7. Menyediakan dashboard untuk membantu analyst melakukan investigasi.
8. Menyimpan hasil investigasi agar dapat ditinjau kembali.

---

# 2. Ruang Lingkup

## 2.1 Fitur Utama

Sistem mencakup:

1. Pembuatan dataset sintetis.
2. Validasi dan pembersihan data.
3. Integrasi empat tabel aktivitas yang saling berhubungan.
4. Pemrosesan dan analisis data historis.
5. Feature engineering.
6. Rule-based risk scoring.
7. Anomaly detection menggunakan Isolation Forest.
8. Perbandingan metode deteksi.
9. Investigation queue.
10. Customer investigation detail.
11. Pencatatan hasil investigasi.
12. Dashboard dan API.

## 2.2 Di Luar Ruang Lingkup

Sistem tidak mencakup:

- Integrasi dengan layanan digital wallet sungguhan.
- Penggunaan data pribadi pelanggan sungguhan.
- Pemblokiran transaksi secara otomatis.
- Pemrosesan transaksi secara real-time.
- Integrasi dengan Kafka atau infrastruktur event streaming.
- Penentuan fraud secara otomatis tanpa pemeriksaan analyst.

Hasil sistem merupakan indikasi risiko dan bukan keputusan final bahwa pelanggan melakukan fraud.

---

# 3. Persyaratan Dataset Sintetis

Bagian ini merupakan persyaratan utama yang wajib dipenuhi dalam pengembangan RiskLens.

## 3.1 Ketentuan Umum

Dataset harus dibuat secara sintetis menggunakan Python.

Pembuatan dataset tidak memerlukan SQL atau database. Seluruh data dibuat menggunakan Python, Faker, Pandas, dan NumPy, kemudian disimpan sebagai file CSV.

Dataset harus memiliki karakteristik berikut:

| Persyaratan | Ketentuan |
|---|---|
| Jumlah tabel utama | Tepat empat tabel |
| Relasi | Empat tabel saling berhubungan |
| Jumlah pelanggan | Beberapa ratus pelanggan |
| Periode aktivitas | Dua bulan |
| Data duplikat | Wajib tersedia |
| Identifier tidak konsisten | Wajib tersedia |
| Identifier kosong | Wajib tersedia |
| Format timestamp | Minimal dua format |
| Shared devices | Skenario normal dan mencurigakan |
| legacy_blocked | Bukan ground truth |
| Reviewed outcomes | File tambahan terpisah |
| Tanggal review | Seluruhnya setelah periode aktivitas |

## 3.2 Periode Aktivitas

Untuk dataset awal, periode aktivitas ditetapkan sebagai berikut:

| Parameter | Nilai |
|---|---|
| Tanggal mulai | 1 September 2026 |
| Tanggal akhir | 31 Oktober 2026 |
| Zona waktu utama | Asia/Jakarta (UTC+7) |
| Durasi | Dua bulan kalender |

Semua aktivitas login dan transaksi harus berada dalam periode tersebut.

Periode aktivitas menggunakan batas waktu:

- Mulai: 1 September 2026 pukul 00.00 WIB.
- Selesai: sebelum 1 November 2026 pukul 00.00 WIB.

Generator harus menggunakan parameter konfigurasi agar periode tersebut dapat diubah tanpa mengubah keseluruhan logika program.

## 3.3 Jumlah Dataset

Target awal jumlah data:

| Dataset | Target |
|---|---:|
| Customer Profiles | 300 pelanggan |
| Devices | 40–60 perangkat |
| Login Events | 1.500–3.000 aktivitas |
| Transactions | 2.000–5.000 transaksi |
| Reviewed Outcomes | 30–60 hasil review |

Jumlah tersebut merupakan target awal untuk kebutuhan demonstrasi dan pengujian.

## 3.4 Empat Tabel Utama

Dataset aktivitas utama terdiri dari empat file CSV. Struktur kolom aktual yang digunakan dalam implementasi adalah sebagai berikut.

### A. customer_profiles.csv

Menyimpan profil sintetis pelanggan.

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `customer_id` | String | Identifier unik pelanggan |
| `full_name` | String | Nama sintetis pelanggan |
| `email` | String | Email sintetis |
| `phone_number` | String | Nomor telepon sintetis |
| `registration_date` | Timestamp | Waktu registrasi pelanggan |
| `account_status` | String | Status akun: Active, Inactive, atau Suspended |
| `legacy_blocked` | Boolean | Flag pemblokiran historis, bukan ground truth fraud |

### B. devices.csv

Menyimpan informasi perangkat yang digunakan pelanggan.

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `device_id` | String | Identifier unik perangkat |
| `device_type` | String | Jenis perangkat |
| `operating_system` | String | Sistem operasi perangkat |
| `browser` | String | Browser yang digunakan |
| `first_seen_at` | Timestamp | Waktu pertama perangkat tercatat |

Implementasi menggunakan kolom `browser`, bukan `device_fingerprint`.

### C. login_events.csv

Menyimpan aktivitas login pelanggan.

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `event_id` | String | Identifier unik aktivitas login |
| `customer_id` | String | Referensi pelanggan |
| `device_id` | String | Referensi perangkat |
| `event_timestamp` | Timestamp | Waktu aktivitas login |
| `ip_address` | String | Alamat IP sintetis |
| `location` | String | Lokasi sintetis |
| `login_status` | String | Status login |

Implementasi menggunakan `event_id` dan `event_timestamp`. Kolom `failure_reason` tidak tersedia pada dataset aktual.

### D. transactions.csv

Menyimpan riwayat transaksi digital wallet.

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `transaction_id` | String | Identifier unik transaksi |
| `customer_id` | String | Referensi pelanggan |
| `device_id` | String | Referensi perangkat |
| `transaction_timestamp` | Timestamp | Waktu transaksi |
| `amount` | Numeric | Nominal transaksi |
| `transaction_type` | String | Jenis transaksi |
| `transaction_status` | String | Status transaksi |
| `merchant_id` | String | Identifier merchant sintetis |

Implementasi menggunakan `merchant_id`, bukan `recipient_id`.

Keempat file tersebut merupakan tabel aktivitas utama. `reviewed_outcomes.csv` merupakan file tambahan yang digunakan khusus untuk evaluasi.

## 3.5 Hubungan Antar Tabel

Keempat tabel utama harus memiliki hubungan yang jelas.

Hubungan utama:

- `customer_profiles.customer_id` menjadi referensi untuk `login_events.customer_id`.
- `customer_profiles.customer_id` menjadi referensi untuk `transactions.customer_id`.
- `devices.device_id` menjadi referensi untuk `login_events.device_id`.
- `devices.device_id` menjadi referensi untuk `transactions.device_id`.

Hubungan tersebut memungkinkan sistem mengidentifikasi:

1. Siapa pelanggan yang melakukan aktivitas login.
2. Perangkat apa yang digunakan pelanggan.
3. Aktivitas login yang dilakukan pelanggan.
4. Transaksi yang dilakukan pelanggan.
5. Perangkat yang digunakan oleh beberapa pelanggan.

Relasi pelanggan dan perangkat bersifat many-to-many. Artinya, satu pelanggan dapat menggunakan beberapa perangkat dan satu perangkat dapat digunakan oleh beberapa pelanggan.

Hubungan pelanggan dengan perangkat dapat ditelusuri melalui tabel login_events dan transactions. Tidak diperlukan tabel utama tambahan untuk hubungan tersebut.

## 3.6 Realistic Data Imperfections

Dataset mentah mempertahankan beberapa masalah kualitas data yang sengaja dibuat untuk menguji validation, normalization, duplicate handling, referential integrity, dan quarantine.

### A. Duplicate Records

- Satu duplicate row ditambahkan pada `login_events.csv`.
- Satu duplicate row ditambahkan pada `transactions.csv`.
- Duplicate exact dikenali dan dilewati; duplicate tidak dihitung sebagai record baru.
- Duplicate identifier dengan konten berbeda harus dikarantina sebagai konflik.

### B. Missing Identifiers

- Satu `event_id` pada login event dibuat kosong.
- Satu `transaction_id` pada transaksi dibuat kosong.
- Identifier yang hilang tidak diberi identifier acak pengganti; record dikarantina.

### C. Inconsistently Formatted Identifiers

Satu `customer_id` pada login events dan satu pada transactions dibuat lowercase dengan leading whitespace. Normalisasi melakukan trim dan uppercase agar referensi kembali cocok dengan customer yang benar.

Normalisasi tidak boleh mengubah identifier yang berbeda menjadi satu entitas secara keliru.

### D. Timestamp Formats and Invalid Timestamps

Dataset menggunakan timestamp UTC dengan suffix `Z` dan timestamp WIB dengan offset `+07:00`. Selain itu, satu login timestamp dan satu transaction timestamp berisi `invalid_timestamp` untuk menguji penolakan parsing.

Timestamp valid dinormalisasi ke UTC. Timestamp yang tidak dapat diparse dikarantina.

### E. Unknown References and Categories

Dataset mengandung referensi customer `CUST9999` dan device `DEV9999` yang tidak tersedia pada tabel referensi.

Dataset juga mengandung:
- `login_status = Unknown` pada satu login event.
- `transaction_status = Reversed` pada satu transaksi.

Kedua nilai status tersebut sengaja berada di luar kategori valid dan dikarantina; kategori valid tetap `Success`/`Failed` untuk login serta `Success`/`Failed`/`Pending` untuk transaksi.

### F. Invalid Transaction Amount

Satu transaksi memiliki amount `-50000`. Validasi mensyaratkan amount numerik dan lebih besar dari nol sehingga record tersebut dikarantina.

### G. Shared Devices

Terdapat perangkat yang digunakan bersama oleh customer dengan aktivitas normal maupun mencurigakan. Pada baseline terdapat 50 devices, 41 digunakan, 13 shared, dan 10 digunakan oleh minimal tiga customer.

Shared device tidak otomatis menunjukkan fraud. Rule shared-device memerlukan indikator perilaku tambahan.

### H. `legacy_blocked` Bukan Ground Truth

`legacy_blocked` merupakan flag historis. Nilainya tidak digunakan sebagai fraud label, feature model, atau satu-satunya dasar risk score.

## 3.7 Reviewed Outcomes

Selain empat tabel aktivitas utama, dataset memiliki satu file tambahan bernama `reviewed_outcomes.csv`. File ini berisi label evaluasi sintetis untuk sebagian pelanggan setelah periode aktivitas selesai.

Struktur aktual:

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `review_id` | String | Identifier unik hasil review |
| `customer_id` | String | Referensi pelanggan |
| `review_timestamp` | Timestamp | Waktu review |
| `outcome` | String | `confirmed_fraud`, `confirmed_legitimate`, atau `inconclusive` |
| `analyst_note` | String | Catatan sintetis terkait review |

Ketentuan:

- Periode aktivitas berakhir pada 31 Oktober 2026.
- Reviewed outcomes berada setelah periode aktivitas.
- Reviewed outcomes tidak digunakan sebagai fitur, input training, atau dasar perhitungan Rule-Based risk score.
- Outcome `inconclusive` dilaporkan terpisah dan tidak dipaksakan menjadi kelas fraud atau legitimate.
- Customer tanpa reviewed outcome tidak boleh otomatis dianggap legitimate.

### Penggunaan Reviewed Outcomes

Reviewed outcomes hanya digunakan untuk evaluasi Rule-Based dan Isolation Forest, termasuk classification metrics, false-positive analysis, dan false-negative analysis.

Data ini berbeda dari catatan investigasi yang dibuat analyst melalui dashboard.

## 3.8 Realisasi Dataset pada Implementasi

Generator menggunakan random seed `42` dan menghasilkan baseline berikut:

| Dataset | Raw Records |
|---|---:|
| `customer_profiles.csv` | 300 |
| `devices.csv` | 50 |
| `login_events.csv` | 2.001 |
| `transactions.csv` | 3.001 |
| `reviewed_outcomes.csv` | 45 |
| **Total** | **5.397** |

Rincian reviewed outcomes:

| Outcome | Jumlah |
|---|---:|
| `confirmed_fraud` | 20 |
| `confirmed_legitimate` | 21 |
| `inconclusive` | 4 |

Hasil validasi dan cleaning baseline:

| Dataset | Raw | Cleaned | Rejected | Exact Duplicate Skipped |
|---|---:|---:|---:|---:|
| `customer_profiles` | 300 | 300 | 0 | 0 |
| `devices` | 50 | 50 | 0 | 0 |
| `login_events` | 2.001 | 1.995 | 5 | 1 |
| `transactions` | 3.001 | 2.994 | 6 | 1 |
| `reviewed_outcomes` | 45 | 45 | 0 | 0 |
| **Total** | **5.397** | **5.384** | **11** | **2** |

Imperfect records meliputi missing source identifiers, identifier customer dengan lowercase/leading whitespace, duplicate rows, unknown customer/device references, invalid category, negative transaction amount, dan malformed timestamp. Invalid records dikarantina; exact duplicates dilewati.

Angka di atas merupakan baseline dataset yang disertakan dalam project archive. Jika generator dijalankan ulang atau dataset diubah, laporan kualitas data harus diperbarui berdasarkan hasil aktual.

# 4. Teknologi dan Pendekatan Implementasi

## 4.1 Technology Stack

| Komponen | Teknologi |
|---|---|
| Bahasa pemrograman | Python 3.10+ |
| Synthetic data generation | Python, Faker |
| Data manipulation | Pandas, NumPy |
| Dataset format | CSV |
| Application database | SQLite |
| Database interaction | SQLAlchemy ORM |
| Backend | FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Template engine | Jinja2 |
| Data validation | Pydantic |
| Machine learning | Scikit-learn |
| Testing | Pytest |

## 4.2 Prinsip Teknologi

1. Python menjadi bahasa utama pengembangan.
2. Faker digunakan untuk membuat data sintetis.
3. Pandas digunakan untuk pengolahan dan analisis dataset.
4. NumPy digunakan untuk mendukung operasi numerik dan pembuatan variasi data.
5. CSV digunakan sebagai format penyimpanan dataset mentah.
6. SQLite digunakan untuk penyimpanan permanen aplikasi.
7. SQLAlchemy ORM digunakan untuk berinteraksi dengan SQLite melalui Python tanpa harus menulis query SQL secara manual.
8. FastAPI digunakan untuk menyediakan backend dan API.
9. HTML, CSS, dan JavaScript digunakan untuk membangun antarmuka.
10. Scikit-learn digunakan untuk anomaly detection.
11. Seluruh aplikasi dapat dijalankan secara lokal.

## 4.3 Batch Processing

RiskLens menggunakan batch processing.

Alur pemrosesan:

1. Dataset sintetis dibuat terlebih dahulu.
2. Dataset disimpan dalam file CSV.
3. Sistem membaca seluruh file CSV.
4. Sistem melakukan validasi dan pembersihan data.
5. Data yang valid dimasukkan ke penyimpanan aplikasi.
6. Sistem menghitung fitur pelanggan berdasarkan aktivitas historis.
7. Sistem menjalankan risk scoring dan anomaly detection.
8. Hasilnya ditampilkan dalam investigation queue.

Sistem tidak diwajibkan menerima atau memproses transaksi secara langsung ketika transaksi terjadi.

Perhitungan ulang dilakukan ketika pipeline pemrosesan dijalankan kembali.

---

# 5. Data Processing dan Storage

## 5.1 Data Validation

Sistem harus melakukan pemeriksaan berikut:

- Keberadaan kolom wajib.
- Konsistensi tipe data.
- Identifier kosong.
- Identifier dengan format tidak konsisten.
- Record duplikat.
- Timestamp yang tidak valid.
- Timestamp di luar periode aktivitas.
- Nilai transaksi negatif atau tidak valid.
- Referensi pelanggan yang tidak ditemukan.
- Referensi perangkat yang tidak ditemukan.
- Kategori yang tidak sesuai dengan nilai yang diperbolehkan.

## 5.2 Data Cleaning

Proses pembersihan meliputi:

1. Mempertahankan source columns dan memvalidasi required columns.
2. Normalisasi identifier dengan trim dan uppercase.
3. Konversi timestamp ke UTC.
4. Validasi required fields, kategori, numeric amount, dan IPv4.
5. Identifikasi duplicate source IDs dan exact duplicate records.
6. Pemeriksaan referensi customer/device dan temporal consistency.
7. Pemisahan record valid, skipped duplicates, dan invalid records.
8. Penyimpanan cleaned CSV dan quarantine records beserta rejection reasons.

Data mentah harus tetap tersedia agar proses pembersihan dapat ditelusuri.

Record invalid yang tidak dapat diperbaiki harus disimpan dalam folder karantina beserta alasan kegagalannya.

## 5.3 Data Ingestion

Setelah proses validasi, data yang valid dapat dimasukkan ke penyimpanan aplikasi.

Sistem harus memastikan:

- Proses ingestion dapat dijalankan kembali.
- Data tidak terduplikasi secara tidak sengaja.
- Record yang ditolak dapat ditelusuri.
- Ringkasan proses ingestion dapat dihasilkan.
- Data yang sudah dinormalisasi tetap memiliki keterkaitan dengan sumber aslinya.

### 5.3.1 Idempotensi dan Rekonsiliasi Ingestion

Agar proses ingestion dapat dijalankan berulang tanpa double counting, implementasi wajib menggunakan identitas sumber yang stabil dan aturan insert/skip/conflict yang terdokumentasi.

Ketentuan minimum:

- Record dengan identifier sumber yang valid menggunakan identifier tersebut sebagai primary key dan kunci deduplikasi.
- Untuk record yang identifier sumbernya kosong, sistem tidak boleh membuat identifier acak baru setiap kali ingestion. Record tersebut harus masuk karantina kecuali tersedia aturan pemulihan yang deterministik dan dapat dibuktikan.
- Implementasi saat ini tidak membuat fingerprint pengganti untuk missing source identifier. Record tanpa identifier wajib dikarantina agar tidak diberi identitas buatan yang tidak dapat ditelusuri.
- Setiap batch ingestion harus memiliki ringkasan jumlah record dibaca, diterima, ditolak, diperbarui, dan dilewati sebagai duplikat.
- Jika primary key sudah ada dan seluruh nilai mapped sama, record dilewati sebagai duplicate. Jika primary key sama tetapi konten berbeda, incoming record dikarantina sebagai konflik; record lama tidak ditimpa.
- Menjalankan ingestion dua kali terhadap file dan konfigurasi yang sama harus menghasilkan jumlah record tersimpan yang sama seperti setelah proses pertama.
- Record yang telah tersimpan tidak boleh dihitung ulang sebagai record baru pada proses kedua.
- Implementasi saat ini tidak melakukan update/upsert untuk dataset ingestion; `records_updated` pada `ingestion_batches` dicatat `0`.

### 5.3.2 Karantina Record Invalid

Setiap record yang ditolak harus disimpan di `data/quarantine/` bersama metadata alasan penolakan. Minimal metadata mencakup nama file sumber, nomor baris atau source record identifier, waktu pemrosesan, dan satu atau lebih `rejection_reasons`.

Contoh kode alasan:

- `MISSING_REQUIRED_IDENTIFIER`
- `INVALID_TIMESTAMP`
- `UNKNOWN_CUSTOMER_REFERENCE`
- `UNKNOWN_DEVICE_REFERENCE`
- `INVALID_TRANSACTION_AMOUNT`
- `DUPLICATE_SOURCE_RECORD`
- `AMBIGUOUS_IDENTIFIER`

Record duplikat yang memang teridentifikasi sebagai duplikat dapat dicatat sebagai skipped/duplicate dalam laporan ingestion; record tersebut tidak boleh dihapus tanpa jejak. Record invalid tidak boleh dibuang secara diam-diam.

## 5.4 Persistent Storage

SQLite digunakan untuk menyimpan data aplikasi.

SQLAlchemy ORM digunakan untuk:

- Membuat model database.
- Membuat hubungan antar entitas.
- Menyimpan data pelanggan.
- Menyimpan perangkat.
- Menyimpan aktivitas login.
- Menyimpan transaksi.
- Menyimpan point-in-time feature snapshots pada `customer_features`.
- Menyimpan catatan investigasi analyst pada `investigation_reviews`.
- Menyimpan synthetic evaluation labels pada `reviewed_outcomes`.
- Menyimpan feature snapshots pada `customer_features`.
- Menyimpan catatan investigasi operasional pada `investigation_reviews`.
- Menyimpan reviewed outcomes sintetis evaluation-only pada `reviewed_outcomes`.
- Mengambil data untuk kebutuhan backend.

Developer tidak diwajibkan menulis query SQL secara manual.

---

# 6. Functional Requirements

## FR-01 — Synthetic Dataset Generation

Sistem harus dapat menghasilkan empat dataset utama dan satu file reviewed outcomes.

Persyaratan:

- Dataset memiliki beberapa ratus pelanggan.
- Aktivitas berlangsung selama dua bulan.
- Dataset memiliki hubungan antar entitas.
- Seluruh data dapat dibuat ulang menggunakan random seed.
- Seluruh realistic imperfections wajib tersedia.

## FR-02 — Data Validation

Sistem harus dapat membaca dataset CSV dan mengidentifikasi masalah kualitas data.

Hasil validasi harus mencakup:

- Jumlah seluruh record.
- Jumlah record valid.
- Jumlah record invalid.
- Jumlah duplikat.
- Jumlah missing values.
- Jenis kesalahan.
- Alasan record ditolak.

## FR-03 — Data Ingestion

Sistem harus dapat menyimpan data yang sudah divalidasi ke penyimpanan aplikasi.

Proses ingestion harus dapat dijalankan kembali tanpa menimbulkan duplikasi yang tidak diinginkan.

## FR-04 — Feature Engineering

Sistem harus menghitung indikator aktivitas pelanggan berdasarkan data historis yang tersedia pada waktu evaluasi tertentu (`as_of`). Sistem minimal harus menghasilkan lima fitur yang terdokumentasi. Untuk memastikan hasil dapat diuji dan dibandingkan, implementasi awal wajib mendukung fitur-fitur berikut:

| Feature | Definisi Minimum | Jendela Waktu |
|---|---|---|
| `transaction_count_7d` | Jumlah record transaksi valid milik pelanggan, tanpa membedakan `Success`, `Failed`, atau `Pending` | 7 hari sebelum `as_of` |
| `transaction_count_30d` | Jumlah record transaksi valid milik pelanggan, tanpa membedakan `Success`, `Failed`, atau `Pending` | 30 hari sebelum `as_of` |
| `average_transaction_amount_30d` | Rata-rata nominal positif dari record transaksi valid, tanpa membedakan status transaksi | 30 hari sebelum `as_of` |
| `max_transaction_amount_30d` | Nominal positif tertinggi dari record transaksi valid, tanpa membedakan status transaksi | 30 hari sebelum `as_of` |
| `failed_login_count_7d` | Jumlah login dengan status `Failed` | 7 hari sebelum `as_of` |
| `distinct_devices_30d` | Jumlah `device_id` unik yang digunakan pada login atau transaksi valid | 30 hari sebelum `as_of` |
| `new_device_count_7d` | Jumlah perangkat yang pertama kali terlihat untuk pelanggan dalam jendela 7 hari | 7 hari sebelum `as_of` |
| `distinct_ip_count_30d` | Jumlah alamat IP unik yang tercatat pada login valid | 30 hari sebelum `as_of` |

Aturan waktu dan perhitungan:

1. `as_of` harus berupa timestamp dengan zona waktu yang eksplisit dan dinormalisasi ke UTC untuk perhitungan internal.
2. Untuk jendela `N` hari, gunakan interval setengah terbuka `[as_of - N hari, as_of)`. Aktivitas yang timestamp-nya sama dengan atau setelah `as_of` tidak boleh masuk ke fitur.
3. Semua fitur harus dihitung per `customer_id` menggunakan record yang sudah melalui validasi dan normalisasi.
4. Untuk fitur jumlah transaksi, hitung record transaksi valid tanpa membedakan status `Success`, `Failed`, atau `Pending`. Untuk fitur nominal, gunakan nominal positif dari record transaksi valid tanpa membedakan status transaksi. Transaksi dengan nominal tidak valid atau tidak positif tidak boleh memengaruhi statistik nominal.
5. `failed_login_count_7d` hanya menghitung login dengan `login_status = Failed`; login sukses tidak dihitung sebagai kegagalan.
6. `distinct_devices_30d` menghitung perangkat unik dari aktivitas login dan transaksi valid. Identifier perangkat kosong atau tidak dapat dipastikan tidak dihitung sebagai perangkat baru.
7. `new_device_count_7d` dihitung berdasarkan perangkat yang pertama kali terlihat untuk pelanggan pada rentang waktu tersebut dibandingkan dengan riwayat sebelum awal jendela. Jika riwayat yang diperlukan tidak tersedia, tandai fitur sebagai tidak cukup data, bukan menganggap nilainya nol.
8. Jika tidak ada aktivitas yang memenuhi definisi fitur, nilai hitungan dapat bernilai `0`. Jika data yang diperlukan tidak tersedia atau ambigu, gunakan nilai tidak tersedia (`null`/status `insufficient_history`) dan dokumentasikan status tersebut. Jangan menyamakan data tidak tersedia dengan nilai nol.
9. Setiap hasil feature engineering harus menyimpan `customer_id`, `as_of`, definisi/periode fitur, dan versi feature pipeline agar hasil dapat direproduksi.
10. Penghitungan fitur untuk `as_of` yang sama dan input yang sama harus menghasilkan nilai yang sama.

Contoh fitur tambahan yang dapat digunakan setelah fitur minimum tersedia:

- Waktu sejak transaksi terakhir.
- Perubahan frekuensi transaksi dibandingkan periode sebelumnya.
- Jumlah percobaan login gagal dalam periode yang lebih pendek.
- Pola penggunaan perangkat bersama.

Feature engineering harus mempertimbangkan waktu evaluasi. Data yang terjadi setelah waktu evaluasi tidak boleh digunakan untuk menghitung fitur pada waktu tersebut. `reviewed_outcomes` tidak boleh menjadi sumber fitur aktivitas pelanggan.

## FR-05 — Rule-Based Risk Scoring

Sistem harus menghasilkan risk score dalam rentang 0–100. Skor merupakan prioritas investigasi berbasis aturan, bukan probabilitas fraud.

### A. Indikator dan Bobot Awal

Versi aturan awal adalah `rules_v1.0`. Skor dihitung dari lima indikator berikut:

| Indicator | Kondisi Awal | Bobot |
|---|---|---:|
| `TRANSACTION_SPIKE` | Jumlah transaksi valid pada 7 hari terakhir minimal 5 dan sekurang-kurangnya dua kali estimasi jumlah transaksi 7 hari berdasarkan rata-rata harian pada 30 hari baseline sebelumnya. Jendela baseline adalah `[as_of - 37 hari, as_of - 7 hari)`, sehingga tidak tumpang tindih dengan jendela 7 hari terakhir | 25 |
| `REPEATED_FAILED_LOGINS` | Terdapat minimal 3 login gagal dalam 24 jam sebelum `as_of` | 25 |
| `NEW_DEVICE_ACTIVITY` | Terdapat minimal satu perangkat baru dalam 7 hari sebelum `as_of` | 15 |
| `UNUSUAL_TRANSACTION_AMOUNT` | Terdapat minimal 3 transaksi valid dalam 30 hari dan nominal transaksi maksimum lebih dari 3 kali rata-rata nominal transaksi pelanggan pada jendela yang sama | 20 |
| `SUSPICIOUS_SHARED_DEVICE_PATTERN` | Perangkat yang digunakan pelanggan juga digunakan oleh minimal 3 pelanggan berbeda dalam 30 hari, serta pelanggan tersebut memiliki setidaknya satu indikator perilaku lain di atas | 15 |

Ambang batas dan bobot harus disimpan dalam konfigurasi yang terdokumentasi. Nilai di atas merupakan konfigurasi baseline awal dan dapat diubah melalui versi metode baru, bukan diubah diam-diam pada versi yang sama.

`SUSPICIOUS_SHARED_DEVICE_PATTERN` tidak boleh aktif hanya karena perangkat digunakan bersama. Syarat indikator perilaku lain wajib dipenuhi agar shared device tidak otomatis dianggap fraud.

### B. Rumus Skor

Setiap indikator bernilai `1` jika kondisinya terpenuhi dan `0` jika tidak terpenuhi:

`raw_score = 25*TRANSACTION_SPIKE + 25*REPEATED_FAILED_LOGINS + 15*NEW_DEVICE_ACTIVITY + 20*UNUSUAL_TRANSACTION_AMOUNT + 15*SUSPICIOUS_SHARED_DEVICE_PATTERN`

`risk_score = min(100, max(0, raw_score))`

Skor tidak dinormalisasi ulang ketika sebagian fitur tidak tersedia. Jika suatu indikator tidak dapat dievaluasi karena data tidak cukup, indikator tersebut tidak diberi poin dan hasil harus menyertakan status `insufficient_evidence` pada evidence terkait. Hal ini mencegah sistem mengarang nilai dari data yang tidak tersedia.

### C. Reason Codes dan Evidence

Setiap indikator yang aktif harus menghasilkan `reason_code` dan evidence pendukung. Minimal evidence memuat:

- Kode indikator.
- Nilai aktual yang diamati.
- Ambang batas yang digunakan.
- Jendela waktu pengamatan.
- `as_of` yang digunakan.
- Bobot poin yang ditambahkan.

Contoh reason codes: `TRANSACTION_SPIKE`, `REPEATED_FAILED_LOGINS`, `NEW_DEVICE_ACTIVITY`, `UNUSUAL_TRANSACTION_AMOUNT`, dan `SUSPICIOUS_SHARED_DEVICE_PATTERN`.

Jika tidak ada indikator aktif, sistem tetap harus mengembalikan skor dan daftar reason codes kosong. Informasi data yang tidak cukup harus ditampilkan terpisah dari indikator risiko aktif.

### D. Determinisme dan Versi Metode

Untuk input, `as_of`, konfigurasi, dan versi metode yang sama, hasil scoring harus selalu identik. Implementasi tidak boleh menggunakan random behavior pada rule-based scoring.

Setiap hasil scoring wajib memuat:

- `risk_score` (integer 0–100).
- `risk_category`.
- `reason_codes`.
- `evidence`.
- `method_version` (contoh: `rules_v1.0`).
- `as_of`.

Jika bobot, ambang batas, atau definisi indikator berubah, naikkan `method_version` dan dokumentasikan perubahan tersebut. Hasil scoring historis harus tetap dapat ditelusuri terhadap versi metode yang digunakan saat itu.

### E. Risk Categories

Gunakan kategori awal pada Bagian 7.2:

- 0–29: Low.
- 30–59: Medium.
- 60–79: High.
- 80–100: Critical.

Batas kategori dapat disesuaikan berdasarkan hasil pengujian dengan perubahan yang terdokumentasi.

## FR-06 — Anomaly Detection

Sistem menggunakan Isolation Forest sebagai metode alternatif untuk mengidentifikasi pola aktivitas yang tidak biasa.

Implementasi menggunakan tujuh fitur sebagai input model:

1. `transaction_count_7d`
2. `transaction_count_30d`
3. `average_transaction_amount_30d`
4. `max_transaction_amount_30d`
5. `failed_login_count_7d`
6. `distinct_devices_30d`
7. `distinct_ip_count_30d`

Fitur `new_device_count_7d` tetap dipertahankan dalam feature engineering dan Rule-Based scoring. Namun, fitur tersebut tidak digunakan sebagai input Isolation Forest pada baseline ini karena seluruh 300 snapshot memiliki status `insufficient_history` untuk fitur tersebut.

Pipeline model menggunakan median imputation dan missing indicator melalui `SimpleImputer`.

Scaling tidak digunakan karena Isolation Forest merupakan metode berbasis tree.

Konfigurasi baseline model:

| Parameter | Nilai |
|---|---|
| Model | Isolation Forest |
| `n_estimators` | 200 |
| `max_samples` | `auto` |
| `contamination` | `auto` |
| `random_state` | 42 |
| `n_jobs` | -1 |
| Model version | `iforest_v1.0` |

Model yang telah dilatih disimpan menggunakan joblib bersama konfigurasi model.

Proses scoring normal menggunakan model tersimpan dan tidak melakukan training ulang setiap kali API dipanggil.

Anomaly score dan prediksi anomaly tidak boleh dianggap sebagai probabilitas fraud.

## FR-07 — Method Comparison

Sistem harus membandingkan hasil:

- Rule-based risk scoring.
- Isolation Forest.

Perbandingan mencakup:

- Pelanggan dengan prioritas tertinggi.
- Perbedaan hasil pemeringkatan.
- Hasil terhadap reviewed outcomes jika memungkinkan.
- Kelebihan dan keterbatasan setiap metode.

## FR-08 — Investigation Queue

Sistem harus menampilkan daftar pelanggan yang perlu diperiksa.

Informasi minimal:

- Customer ID.
- Nama pelanggan.
- Risk score.
- Risk category.
- Anomaly ranking.
- Reason codes.
- Evidence pendukung untuk setiap reason code, termasuk nilai aktual, ambang batas, jendela waktu, dan `as_of`.
- Method version.
- Status investigasi.

Queue harus diurutkan secara deterministik berdasarkan prioritas metode yang sedang ditampilkan. Untuk rule-based queue, urutkan `risk_score` dari tertinggi ke terendah. Jika skor sama, urutkan `customer_id` secara ascending sebagai tie-breaker. API harus menyediakan cara untuk memilih metode ranking yang ditampilkan tanpa mencampuradukkan risk score dan anomaly score.

## FR-09 — Customer Investigation Detail

Analyst dapat melihat:

- Profil pelanggan.
- Riwayat login.
- Riwayat transaksi.
- Riwayat perangkat.
- Indikator risiko.
- Risk score.
- Anomaly score.
- Reason codes.
- Evidence yang menjelaskan nilai aktual, ambang batas, periode pengamatan, `as_of`, dan method version.
- Status data yang tidak cukup atau tidak tersedia.
- Hasil investigasi sebelumnya.

Jika `customer_id` tidak ditemukan, service/API harus mengembalikan respons not found (HTTP 404) dengan pesan yang jelas. Sistem tidak boleh mengembalikan detail pelanggan lain, respons kosong yang disalahartikan sebagai pelanggan valid, atau mengalami unhandled exception.

## FR-10 — Investigation Outcome

Analyst yang telah terautentikasi dapat mencatat hasil investigasi customer melalui dashboard/API.

Hasil investigasi disimpan pada tabel `investigation_reviews`, terpisah dari tabel `reviewed_outcomes`.

Pilihan outcome yang diterima:

- `confirmed_fraud`
- `confirmed_legitimate`
- `inconclusive`

Setiap catatan investigasi menyimpan informasi:

- `review_id`
- `customer_id`
- `outcome`
- `analyst_note`
- `review_timestamp`

Catatan analyst bersifat opsional dan memiliki batas maksimum 1.000 karakter setelah normalisasi whitespace.

Sistem dapat mengambil dan menampilkan kembali riwayat investigasi customer.

### Pemisahan Data Review

- `reviewed_outcomes` merupakan label sintetis yang sudah disediakan dan digunakan hanya untuk evaluasi metode.
- `investigation_reviews` merupakan catatan operasional yang dibuat analyst saat menggunakan aplikasi.
- Catatan investigasi dashboard tidak otomatis mengubah reviewed outcomes yang digunakan dalam eksperimen evaluasi.

---

# 7. Business Logic dan Ketentuan Analisis

## 7.1 Interpretasi Risiko

RiskLens tidak boleh menyamakan aktivitas tidak biasa dengan fraud.

Contohnya:

- Transaksi bernilai tinggi belum tentu fraud.
- Perangkat yang digunakan bersama belum tentu mencurigakan.
- Login gagal belum tentu menunjukkan pengambilalihan akun.
- Akun yang pernah diblokir belum tentu terbukti melakukan fraud.

Setiap indikator harus dinilai berdasarkan konteks aktivitas pelanggan.

## 7.2 Risk Categories

Kategori awal:

| Risk Score | Kategori |
|---|---|
| 0–29 | Low |
| 30–59 | Medium |
| 60–79 | High |
| 80–100 | Critical |

Batas kategori dapat disesuaikan berdasarkan hasil pengujian.

## 7.3 Temporal Consistency

Seluruh analisis harus memperhatikan urutan waktu.

Ketentuan:

- Aktivitas login dan transaksi hanya digunakan sesuai waktu evaluasi.
- Data hasil investigasi tidak boleh digunakan sebagai fitur sebelum review dilakukan.
- Timestamp harus dinormalisasi sebelum analisis.
- Perbandingan aktivitas harus menggunakan periode waktu yang konsisten.

Tujuannya adalah mencegah temporal leakage yang dapat membuat hasil evaluasi terlihat lebih baik daripada kondisi sebenarnya.

## 7.4 Evaluasi Model

Reviewed outcomes digunakan sebagai referensi evaluasi, bukan sebagai sumber kebenaran untuk seluruh aktivitas pelanggan.

Evaluasi dapat mencakup:

- Precision.
- Recall.
- Confusion matrix.
- False positive.
- False negative.
- Perbandingan hasil ranking.

Jika jumlah reviewed outcomes tidak mencukupi untuk menghasilkan metrik yang stabil, keterbatasan tersebut harus dijelaskan.

Ketentuan evaluasi dan interpretasi:

- `confirmed_fraud` dan `confirmed_legitimate` dapat digunakan untuk evaluasi biner sesuai definisi eksperimen.
- `inconclusive` harus dilaporkan terpisah dan tidak boleh diam-diam dipaksa menjadi kelas fraud atau legitimate.
- Laporkan jumlah sampel per kelas dan jumlah sampel yang dikecualikan sebelum menampilkan metrik.
- Jika label terlalu sedikit atau tidak seimbang, tampilkan jumlah kasus dan keterbatasan; jangan menyimpulkan performa umum dari metrik yang tidak stabil.
- Risk score 0–100 adalah skor prioritas investigasi yang ditentukan oleh aturan, bukan probabilitas bahwa pelanggan melakukan fraud.
- Anomaly score Isolation Forest menunjukkan tingkat ketidaknormalan relatif terhadap data yang digunakan model, bukan probabilitas fraud atau bukti fraud.
- Karena dataset sintetis dan reviewed outcomes terbatas, hasil evaluasi tidak boleh diklaim mewakili performa pada pelanggan atau transaksi digital wallet di dunia nyata. 

### Cara Menjalankan Evaluasi
Dari root repository dengan virtual environment aktif, jalankan:
```powershell
python -m pytest tests/test_evaluation_metrics_service.py -v -s
```

Run evaluasi yang dikonfirmasi menghasilkan **15 passed dalam 5.19 detik**. Integration test memproses 300 customer dan menghitung metrik pada 41 label biner (20 confirmed fraud dan 21 confirmed legitimate); 4 inconclusive dan 255 unreviewed dikecualikan.

| Metric | Rule-Based | Isolation Forest |
|---|---:|---:|
| TP | 8 | 19 |
| TN | 18 | 8 |
| FP | 3 | 13 |
| FN | 12 | 1 |
| Precision | 0.7273 | 0.5938 |
| Recall | 0.4000 | 0.9500 |
| F1-score | 0.5161 | 0.7308 |
| Accuracy | 0.6341 | 0.6585 |
| Specificity | 0.8571 | 0.3810 |

Rule-Based menggunakan `risk_score >= 30`; Isolation Forest menggunakan `predict() == -1`. Hasil ini bersifat eksploratif dan in-sample, bukan bukti performa pada data nyata. Detail interpretasi dan keterbatasan terdapat pada `docs/evaluation_limitations.md`.

`GET /api/method-comparison` menampilkan perbandingan top-N ranking, bukan classification metrics.

---

---

# 8. Application Architecture

Struktur aktual project setelah implementasi Phase 1–12:

```text
RiskLens/
├── app/
│   ├── anomaly_detection/
│   ├── api/
│   │   └── routes/ dan API services
│   ├── core/
│   ├── database/
│   ├── evaluation/
│   ├── feature_engineering/
│   ├── models/
│   ├── risk_scoring/
│   ├── schemas/
│   ├── services/
│   ├── static/
│   │   ├── css/
│   │   └── js/
│   ├── templates/
│   ├── web/
│   └── main.py
├── data/
│   ├── raw/
│   ├── processed/
│   ├── quarantine/
│   └── risklens.db
├── docs/
├── models/
│   └── anomaly_detector/
├── reports/
├── scripts/
├── tests/
├── .env.example
├── requirements.txt
└── README.md
```

Tanggung jawab utama:

| Komponen | Tanggung Jawab |
|---|---|
| `app/services/` | CSV loading, validation, normalization, quarantine, cleaning, dan ingestion |
| `app/database/` | Engine, session, declarative base, dan inisialisasi database |
| `app/models/` | SQLAlchemy ORM models |
| `app/feature_engineering/` | Perhitungan, agregasi, dan persistence point-in-time feature snapshots |
| `app/risk_scoring/` | Evaluasi lima rule dan agregasi risk score |
| `app/anomaly_detection/` | Training, preprocessing, persistence, loading, scoring, dan ranking Isolation Forest |
| `app/evaluation/` | Batch evaluation, ranking comparison, classification metrics, serta FP/FN analysis |
| `app/api/` | API routes dan API services |
| `app/schemas/` | Pydantic request/response schemas |
| `app/web/` | Login, dashboard, dan customer detail routes |
| `app/core/` | Settings, authentication, password hashing, dan security helpers |
| `app/templates/` dan `app/static/` | HTML templates, CSS, dan JavaScript |
| `scripts/` | Dataset generator, model training, password hash generator, dan diagnostic scripts |
| `tests/` | Automated tests |

Database menggunakan delapan tabel ORM: `customer_profiles`, `devices`, `login_events`, `transactions`, `reviewed_outcomes`, `ingestion_batches`, `customer_features`, dan `investigation_reviews`.

`reviewed_outcomes` merupakan evaluation-only labels, sedangkan `investigation_reviews` menyimpan catatan operasional analyst.

### Logical Data Flow

1. Synthetic CSV generation.
2. Validation, normalization, duplicate detection, dan referential checks.
3. Quarantine invalid records dan penyimpanan cleaned CSV.
4. Idempotent insert/skip/conflict ingestion ke SQLite.
5. Point-in-time feature calculation dan persistence.
6. Rule-Based scoring dan Isolation Forest scoring/ranking.
7. Evaluation dan method comparison.
8. FastAPI API dan investigation dashboard.
9. Penyimpanan serta pembacaan kembali investigation reviews.

# 9. Technical Implementation Plan

Implementasi dilakukan secara bertahap agar setiap komponen dapat diuji sebelum dilanjutkan ke tahap berikutnya.

## Phase 1 — Inisialisasi Proyek

Langkah:

1. Membuat direktori proyek.
2. Membuat virtual environment Python.
3. Menginstal dependency.
4. Membuat struktur folder.
5. Membuat konfigurasi aplikasi.
6. Membuat entry point FastAPI.
7. Memastikan aplikasi dapat dijalankan secara lokal.

Hasil yang diharapkan:

- Lingkungan Python siap digunakan.
- Struktur folder tersedia.
- Aplikasi FastAPI dasar dapat dijalankan.

## Phase 2 — Pembuatan Dataset Sintetis

Langkah:

1. Menentukan periode aktivitas selama dua bulan.
2. Membuat generator customer profiles.
3. Membuat generator devices.
4. Membuat generator login events.
5. Membuat generator transactions.
6. Membuat reviewed outcomes dengan tanggal setelah periode aktivitas.
7. Membuat relasi antar dataset.
8. Menambahkan duplicate records.
9. Menambahkan missing identifiers.
10. Menambahkan inconsistent identifier formats.
11. Menambahkan minimal dua format timestamp.
12. Membuat shared device dengan skenario normal dan mencurigakan.
13. Menambahkan variasi `legacy_blocked` yang bukan ground truth.
14. Menggunakan random seed.
15. Menyimpan seluruh hasil sebagai CSV.
16. Memeriksa jumlah record dan hubungan antar tabel menggunakan Pandas.

Hasil yang diharapkan:

- Empat dataset utama.
- Satu file reviewed outcomes.
- Generator yang dapat dijalankan ulang.
- Data sintetis dengan seluruh karakteristik yang diwajibkan.

## Phase 3 — Data Validation dan Data Cleaning

Langkah:

1. Membaca file CSV menggunakan Pandas.
2. Memeriksa keberadaan kolom wajib.
3. Memeriksa tipe data.
4. Mengidentifikasi missing values.
5. Mengidentifikasi duplicate records.
6. Menormalisasi identifier.
7. Mengonversi format timestamp.
8. Memeriksa periode aktivitas.
9. Memeriksa hubungan antar tabel.
10. Memvalidasi nominal transaksi.
11. Memisahkan record valid dan invalid.
12. Menyimpan invalid records ke folder quarantine.
13. Membuat data quality report.

Hasil yang diharapkan:

- Dataset yang sudah dibersihkan.
- Dataset invalid yang dapat ditelusuri.
- Laporan kualitas data.

## Phase 4 — Database dan Data Persistence

Langkah:

1. Membuat konfigurasi SQLite.
2. Membuat SQLAlchemy models.
3. Menentukan hubungan antar entitas.
4. Membuat database tables.
5. Membuat fungsi Python untuk menyimpan data.
6. Membuat fungsi Python untuk mengambil data.
7. Menyimpan hasil investigasi.
8. Menguji proses penyimpanan dan pengambilan data.

Hasil yang diharapkan:

- Database SQLite.
- SQLAlchemy models.
- Fungsi penyimpanan dan pengambilan data menggunakan Python.

## Phase 5 — Feature Engineering

Langkah:

1. Mengambil aktivitas historis setiap pelanggan.
2. Menghitung frekuensi transaksi.
3. Menghitung rata-rata nominal transaksi.
4. Menghitung nominal transaksi maksimum.
5. Menghitung jumlah login gagal.
6. Menghitung jumlah perangkat berbeda.
7. Menghitung jumlah IP berbeda.
8. Mengidentifikasi penggunaan perangkat baru.
9. Menghitung perubahan frekuensi aktivitas.
10. Membuat perhitungan berbasis waktu evaluasi.
11. Menguji hasil fitur menggunakan beberapa contoh pelanggan.

Hasil yang diharapkan:

- Feature engineering service.
- Dataset fitur pelanggan.
- Hasil pengujian fitur.

## Phase 6 — Rule-Based Risk Scoring

Langkah:

1. Menentukan indikator risiko.
2. Menentukan bobot setiap indikator.
3. Membuat fungsi perhitungan risk score.
4. Membatasi skor pada rentang 0–100.
5. Membuat kategori risiko.
6. Membuat reason codes.
7. Menyimpan versi metode scoring.
8. Menguji skenario normal dan mencurigakan.

Hasil yang diharapkan:

- Risk scoring service.
- Risk score.
- Risk category.
- Reason codes.

## Phase 7 — Anomaly Detection

Langkah:

1. Menentukan fitur yang digunakan.
2. Menangani missing values.
3. Mempersiapkan data.
4. Membuat model Isolation Forest.
5. Melatih model.
6. Menghasilkan anomaly score.
7. Mengurutkan pelanggan berdasarkan hasil deteksi.
8. Menyimpan model dan konfigurasi yang diperlukan.
9. Mendokumentasikan keterbatasan model.

Hasil yang diharapkan:

- Model Isolation Forest.
- Anomaly scores.
- Daftar pelanggan berdasarkan anomaly ranking.

## Phase 8 — Perbandingan dan Evaluasi Metode

Langkah:

1. Mengambil hasil rule-based scoring.
2. Mengambil hasil Isolation Forest.
3. Membandingkan pelanggan dengan prioritas tertinggi.
4. Membandingkan hasil dengan reviewed outcomes.
5. Menghitung metrik evaluasi jika memungkinkan.
6. Mengidentifikasi false positives.
7. Mengidentifikasi false negatives.
8. Mendokumentasikan keterbatasan evaluasi.

Hasil yang diharapkan:

- Laporan perbandingan metode.
- Metrik evaluasi.
- Analisis hasil.

## Phase 9 — Backend API

Endpoint yang direncanakan:

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | /api/health | Memeriksa status aplikasi |
| GET | /api/customers | Mengambil daftar pelanggan |
| GET | /api/customers/{customer_id} | Mengambil detail pelanggan |
| GET | /api/review-queue | Mengambil daftar investigasi |
| GET | /api/customers/{customer_id}/risk | Mengambil hasil risiko pelanggan |
| GET | /api/method-comparison | Mengambil perbandingan metode |
| GET | /api/data-quality | Mengambil laporan kualitas data |
| POST | /api/customers/{customer_id}/reviews | Menyimpan hasil investigasi |

Langkah:

1. Membuat FastAPI routes.
2. Membuat request dan response schemas.
3. Menghubungkan API dengan service layer.
4. Mengimplementasikan validasi input.
5. Mengimplementasikan error handling.
6. Menguji setiap endpoint.

Hasil yang diharapkan:

- Backend FastAPI.
- API yang dapat digunakan frontend.
- Response terstruktur.

## Phase 10 — Investigation Dashboard

Langkah:

1. Membuat struktur halaman dashboard.
2. Menampilkan ringkasan data pelanggan.
3. Menampilkan investigation queue.
4. Menampilkan kategori risiko.
5. Menampilkan detail pelanggan.
6. Menampilkan riwayat login.
7. Menampilkan riwayat transaksi.
8. Menampilkan perangkat yang digunakan.
9. Menampilkan risk score dan reason codes.
10. Menampilkan hasil anomaly detection.
11. Membuat form hasil investigasi.
12. Menghubungkan frontend dengan backend.
13. Menguji interaksi pengguna.

Hasil yang diharapkan:

- Dashboard investigasi.
- Halaman detail pelanggan.
- Fitur pencatatan hasil investigasi.

## Phase 11 — Security dan Access Control

Langkah:

1. Menambahkan autentikasi analyst sederhana.
2. Memvalidasi input API.
3. Menghindari informasi internal sensitif pada error response.
4. Memisahkan konfigurasi dan secret dari source code.
5. Mendokumentasikan keterbatasan keamanan.

### Implementasi Aktual

- Satu akun analyst dikonfigurasi melalui environment variables.
- Password menggunakan PBKDF2-HMAC-SHA256 dengan 600.000 iterations dan random salt.
- Starlette SessionMiddleware menggunakan signed cookie `risklens_session`, default max age 3.600 detik, HttpOnly, SameSite=Lax, dan Secure yang dapat dikonfigurasi.
- CSRF token divalidasi pada POST yang mengubah state, termasuk logout dan investigation review submission.
- Dashboard, customer detail, dan business API routes dilindungi autentikasi; health check dan static assets tetap public.
- Validation error tidak mengembalikan raw input atau internal context. Unexpected server error mengembalikan pesan generik dan detail dicatat secara internal.
- `.env` menyimpan konfigurasi lokal/secret dan tidak boleh dimasukkan ke repository; `.env.example` berisi placeholder.

**Batasan:** hanya satu akun analyst, tanpa role hierarchy/multi-role authorization, MFA, login rate limiting, atau production-grade audit trail. Signed session cookie tidak dienkripsi.

Hasil yang diharapkan:

- Autentikasi dasar.
- API dengan validasi input.
- Dokumentasi keamanan.

## Phase 12 — Testing

Pengujian mencakup:

1. Pembuatan dataset dan konsistensi random seed.
2. Jumlah pelanggan dan periode aktivitas dua bulan.
3. Hubungan antar empat tabel aktivitas.
4. Duplicate records, missing identifiers, dan inconsistent identifier formats.
5. Minimal dua format timestamp dan invalid timestamps.
6. Shared device normal dan mencurigakan.
7. `legacy_blocked` tidak digunakan sebagai ground truth.
8. Reviewed outcomes setelah periode aktivitas.
9. Data validation, cleaning, quarantine, dan ingestion idempotency.
10. Point-in-time feature windows dan temporal leakage.
11. Rule-Based scoring, reason codes, evidence, dan deterministic output.
12. Isolation Forest training, persistence, loading, scoring, dan ranking.
13. API authentication, input validation, safe error response, dan unknown customer handling.
14. Dashboard dan investigation review workflow.

### Baseline Regression Aktual

Pada 30 Desember 2026, perintah:

```powershell
python -m pytest -v
```

mengumpulkan 300 tests dan menghasilkan:

| Status | Jumlah |
|---|---:|
| Passed | 300 |
| Failed | 0 |
| Skipped | 0 |
| Warning | 1 |

Durasi run: **37.83 detik**. Satu warning merupakan deprecation warning non-blocking dari Starlette TestClient/AnyIO terkait alias `anyio.abc.BlockingPortal`.

Beberapa test manual berbasis `run_tests()` tidak otomatis dikumpulkan oleh pytest dan telah dijalankan secara eksplisit pada phase implementasi terkait.

Hasil yang diharapkan:

- Automated test suite.
- Test execution report.
- Daftar keterbatasan yang diketahui.

## Phase 13 — Dokumentasi dan Final Delivery

Langkah:

1. Mendokumentasikan arsitektur aplikasi.
2. Menjelaskan proses pembuatan dataset.
3. Menjelaskan struktur dan relasi empat tabel.
4. Menjelaskan realistic data imperfections.
5. Menjelaskan proses data cleaning.
6. Menjelaskan feature engineering.
7. Menjelaskan risk scoring.
8. Menjelaskan anomaly detection.
9. Menjelaskan hasil evaluasi.
10. Mendokumentasikan API.
11. Menyediakan instruksi instalasi.
12. Menyediakan instruksi menjalankan aplikasi.
13. Menyediakan contoh input dan output.
14. Mendokumentasikan keterbatasan sistem.

Hasil yang diharapkan:

- README lengkap.
- Aplikasi dapat dijalankan ulang.
- Bukti pengujian.
- Dokumentasi hasil.

---

# 10. Execution Evidence dan Batas Klaim

Implementasi akhir harus menyertakan bukti eksekusi yang berasal dari program yang benar-benar dijalankan. Screenshot atau contoh output yang dibuat secara manual tidak boleh dipresentasikan sebagai hasil eksekusi.

## 10.1 Bukti Minimum yang Harus Disimpan

Simpan bukti berikut di folder `reports/` atau `docs/evidence/`:

1. **Dataset generation:** konfigurasi random seed, periode aktivitas, jumlah record setiap file, serta pemeriksaan relasi antar empat tabel utama.
2. **Data quality dan quarantine:** jumlah record yang dibaca, valid, invalid, duplikat, serta contoh record karantina dengan alasan penolakan.
3. **Idempotent ingestion:** ringkasan jumlah record sebelum dan sesudah ingestion pertama dan kedua. Tunjukkan bahwa jumlah record tersimpan tidak bertambah pada pengulangan input yang sama.
4. **Point-in-time features:** contoh minimal satu pelanggan dengan `as_of`, jendela waktu, nilai fitur, dan demonstrasi bahwa aktivitas setelah `as_of` tidak memengaruhi hasil.
5. **Rule-based scoring:** contoh risk score, risk category, reason codes, evidence, `as_of`, dan `method_version`.
6. **Alternative ranking:** contoh ranking Isolation Forest dan perbandingan hasilnya dengan rule-based scoring.
7. **API/service:** contoh respons investigation queue, customer detail beserta evidence, serta respons HTTP 404 untuk unknown customer.
8. **Automated tests:** perintah yang dijalankan, ringkasan jumlah test passed/failed/skipped, dan detail kegagalan yang belum diselesaikan.
9. **Investigation interface:** screenshot halaman queue dan detail pelanggan yang menampilkan evidence di balik skor.
10. **Evaluation:** jumlah label yang digunakan, jumlah `inconclusive`, metrik yang dapat dihitung, dan keterbatasan interpretasinya.

Bukti harus konsisten dengan versi kode, konfigurasi, dataset, dan method version yang digunakan. Jika suatu bagian belum selesai, tandai sebagai incomplete dan jangan menyajikan bukti seolah-olah fitur tersebut sudah berjalan.

## 10.2 Batas Klaim Sistem

RiskLens adalah prototipe investigasi risiko berbasis dataset sintetis dan batch processing. Oleh karena itu:

- Risk score 0–100 tidak boleh disebut sebagai probabilitas fraud.
- Anomaly score tidak boleh disebut sebagai probabilitas fraud.
- Ranking tinggi berarti aktivitas perlu diprioritaskan untuk ditinjau, bukan berarti pelanggan terbukti melakukan fraud.
- `legacy_blocked` bukan ground truth.
- Reviewed outcomes hanya mencakup sebagian pelanggan dan dapat memiliki jumlah sampel terbatas.
- Metrik pada data sintetis tidak membuktikan performa yang sama pada data operasional nyata.
- Keputusan fraud final tetap memerlukan investigasi dan penilaian manusia.

## 10.3 Format Ringkasan Eksekusi

Laporan eksekusi minimal mencantumkan:

| Area | Informasi yang Dilaporkan |
|---|---|
| Dataset | Jumlah record per file dan periode data |
| Validation | Record valid, invalid, duplikat, dan alasan karantina |
| Ingestion | Jumlah record tersimpan pada run pertama dan run ulang |
| Features | Contoh `as_of`, jendela fitur, dan hasil point-in-time |
| Rule scoring | Score, category, reason codes, evidence, method version |
| Anomaly detection | Konfigurasi model dan ranking yang dihasilkan |
| Comparison | Perbedaan ranking dua metode |
| API | Status queue, detail pelanggan, dan unknown customer 404 |
| Tests | Total passed, failed, skipped, dan test yang belum tersedia |
| Evaluation | Jumlah label per kelas, metrik, dan batas klaim |

# 11. Non-Functional Requirements

## 11.1 Reproducibility

- Dataset dapat dibuat ulang menggunakan random seed yang sama.
- Proses pengolahan data memiliki langkah yang terdokumentasi.
- Hasil pengujian dapat diulang.

## 11.2 Maintainability

- Setiap komponen memiliki tanggung jawab yang jelas.
- Logika data processing dipisahkan dari API.
- Logika risk scoring dipisahkan dari anomaly detection.
- Kode memiliki struktur yang mudah dipahami dan dikembangkan.

## 11.3 Reliability

- Kesalahan data dapat diidentifikasi.
- Invalid records tidak boleh diproses seolah-olah valid.
- Kesalahan aplikasi ditangani dengan error handling.
- Data investigasi dapat disimpan dan diambil kembali.

## 11.4 Usability

- Dashboard mudah dipahami.
- Risk score disertai alasan.
- Informasi pelanggan disajikan secara terstruktur.
- Analyst dapat menelusuri aktivitas yang menjadi dasar penilaian.

# 12. Acceptance Criteria

Proyek dinyatakan memenuhi persyaratan apabila:

## Dataset

- [ ] Terdapat tepat empat tabel utama: customer_profiles, devices, login_events, dan transactions.
- [ ] Terdapat beberapa ratus pelanggan.
- [ ] Aktivitas berlangsung selama dua bulan.
- [ ] Keempat tabel memiliki hubungan yang dapat ditelusuri.
- [ ] Terdapat duplicate records.
- [ ] Terdapat missing identifiers.
- [ ] Terdapat inconsistent identifier formats.
- [ ] Terdapat minimal dua format timestamp.
- [ ] Terdapat shared devices dengan skenario normal.
- [ ] Terdapat shared devices dengan skenario mencurigakan.
- [ ] Terdapat kolom legacy_blocked.
- [ ] legacy_blocked tidak diperlakukan sebagai ground truth.
- [ ] Terdapat reviewed_outcomes.csv sebagai file tambahan.
- [ ] Reviewed outcomes memiliki tiga kategori hasil.
- [ ] Seluruh tanggal review berada setelah periode aktivitas.
- [ ] Dataset dapat dibuat ulang menggunakan random seed.

## Data Processing

- [ ] CSV dapat dibaca menggunakan Pandas.
- [ ] Data dapat divalidasi.
- [ ] Identifier dapat dinormalisasi.
- [ ] Timestamp dapat dinormalisasi.
- [ ] Duplikasi dapat diidentifikasi.
- [ ] Invalid records dapat dipisahkan.
- [ ] Data quality report dapat dihasilkan.
- [ ] Setiap record invalid disimpan di quarantine dengan alasan penolakan.
- [ ] Ingestion dapat dijalankan ulang tanpa menambah record duplikat.
- [ ] Ringkasan ingestion mencatat jumlah dibaca, diterima, ditolak, diperbarui, dan dilewati.

## Risk Detection

- [ ] Feature engineering menghasilkan minimal lima fitur yang definisi, jendela waktu, dan aturan `as_of`-nya terdokumentasi.
- [ ] Aktivitas pada atau setelah `as_of` tidak memengaruhi fitur untuk waktu tersebut.
- [ ] Risk score memiliki rentang 0–100.
- [ ] Risk score deterministik untuk input, konfigurasi, `as_of`, dan method version yang sama.
- [ ] Risk score memiliki reason codes dan evidence pendukung.
- [ ] Setiap hasil scoring mencantumkan method version dan `as_of`.
- [ ] Isolation Forest menghasilkan anomaly score.
- [ ] Kedua metode dapat dibandingkan.
- [ ] Reviewed outcomes digunakan secara tepat untuk evaluasi.
- [ ] Tidak terjadi temporal leakage.

## Application

- [ ] Backend FastAPI dapat dijalankan.
- [ ] Dashboard dapat menampilkan investigation queue.
- [ ] Detail pelanggan dapat diperiksa beserta evidence pendukung skor.
- [ ] Permintaan detail pelanggan yang tidak ditemukan menghasilkan HTTP 404.
- [ ] Hasil investigasi dapat disimpan.
- [ ] Data aplikasi memiliki penyimpanan permanen.
- [ ] Automated tests tersedia untuk duplikasi, missing identifier, idempotent ingestion, temporal leakage, deterministic scoring, dan unknown customer.
- [ ] Bukti eksekusi disimpan untuk data quality, ingestion run ulang, point-in-time features, risk score, method comparison, API, dan test results.
- [ ] README dan instruksi penggunaan tersedia.
- [ ] Dokumentasi menyatakan secara eksplisit bahwa risk score dan anomaly score bukan probabilitas fraud.

---

# 13. Prinsip Pengembangan

1. Mengutamakan implementasi Python yang mudah dipahami.
2. Tidak mewajibkan penggunaan SQL secara manual.
3. Menggunakan Pandas untuk pembuatan dan pengolahan dataset.
4. Menggunakan CSV sebagai format dataset sintetis.
5. Menggunakan SQLite dan SQLAlchemy ORM untuk penyimpanan aplikasi.
6. Menjaga hubungan antar empat tabel utama.
7. Memastikan seluruh realistic imperfections benar-benar tersedia dalam dataset mentah.
8. Tidak menganggap seluruh data tidak biasa sebagai fraud.
9. Tidak menganggap legacy_blocked sebagai ground truth.
10. Tidak menganggap anomaly score sebagai probabilitas fraud.
11. Mencegah temporal leakage.
12. Mengutamakan hasil yang dapat dijelaskan dan diuji.
13. Mendokumentasikan asumsi dan keterbatasan secara jujur.

---

# 14. Definition of Done

RiskLens dianggap selesai apabila:

1. Dataset sintetis berhasil dibuat dengan empat tabel utama dan satu file reviewed outcomes.
2. Seluruh persyaratan dataset terpenuhi dan dapat dibuktikan melalui pengujian.
3. Dataset memiliki aktivitas selama dua bulan dan beberapa ratus pelanggan.
4. Seluruh realistic imperfections tersedia.
5. Data dapat dibaca, divalidasi, dan dibersihkan menggunakan Pandas.
6. Data valid dapat disimpan secara permanen.
7. Feature engineering dapat menghasilkan indikator aktivitas pelanggan.
8. Rule-based risk scoring dapat menghasilkan risk score dan reason codes.
9. Isolation Forest dapat menghasilkan anomaly ranking.
10. Kedua metode dapat dibandingkan.
11. Analyst dapat melihat investigation queue dan detail pelanggan.
12. Analyst dapat menyimpan hasil investigasi.
13. Backend dan frontend dapat berfungsi bersama.
14. Automated tests dapat dijalankan, termasuk pengujian duplikasi, missing identifier, idempotent ingestion, temporal leakage, deterministic scoring, dan unknown customer.
15. Bukti eksekusi tersedia untuk proses utama sistem.
16. Dokumentasi instalasi dan penggunaan tersedia.
17. Batas klaim risk score, anomaly score, dan evaluasi dataset sintetis dijelaskan secara jujur.

**Prioritas utama pengembangan adalah memastikan dataset sintetis memenuhi seluruh persyaratan sebelum melanjutkan ke feature engineering, risk scoring, anomaly detection, dan dashboard.**


---

# 15. Technical Decision Note (TDN)

## 15.1 Tujuan

Technical Decision Note (TDN) merupakan dokumentasi yang menjelaskan keputusan teknis dan pertimbangan bisnis selama pengembangan RiskLens.

Dokumen ini harus menjelaskan alasan pemilihan pendekatan, arsitektur, alur data, pertimbangan keamanan, strategi evaluasi, serta keterbatasan sistem.

Dokumen ini harus dibuat berdasarkan implementasi yang benar-benar dikerjakan, bukan hanya berdasarkan rencana awal dalam PRD.

## 15.2 Business Problem

Menjelaskan permasalahan bisnis yang ingin diselesaikan oleh RiskLens.

Hal yang harus dijelaskan:

- Apa permasalahan utama dalam proses identifikasi dan investigasi fraud digital wallet?
- Mengapa permasalahan tersebut penting untuk ditangani?
- Siapa pengguna utama sistem?
- Apa kesulitan yang dialami fraud analyst?
- Bagaimana RiskLens membantu menyelesaikan permasalahan tersebut?
- Apa manfaat yang diharapkan dari setiap opsi assignment?

Penjelasan harus menghubungkan kebutuhan bisnis dengan solusi teknis yang dikembangkan.

## 15.3 Key Assumptions

Menjelaskan asumsi yang digunakan selama pengembangan.

Asumsi dapat mencakup:

- Dataset merupakan data sintetis, bukan data pelanggan sungguhan.
- Aktivitas pelanggan direpresentasikan dalam periode dua bulan.
- Jumlah pelanggan berada pada kisaran beberapa ratus.
- Reviewed outcomes merupakan hasil investigasi sintetis setelah periode aktivitas.
- `legacy_blocked` bukan ground truth.
- Shared device tidak selalu menunjukkan aktivitas fraud.
- Hasil anomaly detection merupakan indikasi ketidaknormalan, bukan probabilitas fraud.
- Sistem menggunakan batch processing dan bukan real-time streaming.
- Ketersediaan data historis dianggap cukup untuk membangun indikator risiko awal.

Setiap asumsi harus disertai penjelasan singkat mengenai pengaruhnya terhadap implementasi dan hasil sistem.

Asumsi tambahan yang muncul selama pengembangan juga harus dicatat.

## 15.4 Selected Approach

Menjelaskan pendekatan yang dipilih untuk menyelesaikan setiap permasalahan.

Untuk setiap opsi assignment, dokumentasikan:

- Pendekatan yang dipilih.
- Alasan pemilihan pendekatan.
- Alternatif yang dipertimbangkan.
- Alasan alternatif lain tidak dipilih.
- Kelebihan pendekatan.
- Kekurangan atau kompromi yang diterima.

Pendekatan harus sesuai dengan implementasi yang benar-benar selesai.

Apabila pendekatan berubah selama pengembangan, dokumentasikan pendekatan awal, pendekatan akhir, dan alasan perubahan.

## 15.5 Architecture and Data Flow

Menjelaskan arsitektur sistem dan aliran data dari awal hingga menghasilkan output.

Dokumentasi harus mencakup:

- Komponen utama sistem.
- Tanggung jawab setiap komponen.
- Teknologi yang digunakan.
- Hubungan antar komponen.
- Proses input, processing, storage, dan output.
- Aliran data pada setiap opsi assignment.

Untuk RiskLens, alur utama yang perlu dijelaskan adalah:

1. Pembuatan dataset sintetis.
2. Penyimpanan dataset dalam format CSV.
3. Pembacaan dataset menggunakan Pandas.
4. Data validation dan data cleaning.
5. Pemisahan data valid dan invalid.
6. Data ingestion.
7. Penyimpanan data aplikasi.
8. Feature engineering.
9. Rule-based risk scoring.
10. Anomaly detection.
11. Method comparison dan evaluation.
12. Penyajian hasil melalui backend API dan dashboard.
13. Pencatatan hasil investigasi.

Sertakan diagram arsitektur atau data flow agar hubungan antar komponen mudah dipahami.

## 15.6 Major Decisions

Mencatat keputusan teknis penting selama pengembangan.

Setiap keputusan harus mencakup:

- Keputusan yang dibuat.
- Alasan keputusan.
- Alternatif yang tersedia.
- Dampak terhadap sistem.
- Konsekuensi atau keterbatasan.

Contoh keputusan yang dapat didokumentasikan:

| Area | Keputusan |
|---|---|
| Dataset generation | Menggunakan Python dan Faker |
| Data processing | Menggunakan Pandas dan NumPy |
| Dataset storage | Menggunakan CSV |
| Application storage | Menggunakan SQLite |
| Database interaction | Menggunakan SQLAlchemy ORM |
| Backend | Menggunakan FastAPI |
| Frontend | Menggunakan HTML, CSS, dan JavaScript |
| Risk scoring | Menggunakan pendekatan rule-based |
| Anomaly detection | Menggunakan Isolation Forest |
| Processing approach | Menggunakan batch processing |

Tabel tersebut merupakan keputusan awal yang direncanakan. Perbarui jika implementasi akhir berbeda.

## 15.7 Security Considerations

Menjelaskan pertimbangan keamanan selama pengembangan.

Hal yang perlu dibahas:

- Penggunaan data sintetis untuk menghindari paparan data pelanggan sungguhan.
- Validasi input dari pengguna dan API.
- Penanganan error tanpa mengekspos informasi internal.
- Pengelolaan secret dan konfigurasi.
- Pengaturan akses terhadap fitur investigasi.
- Perlindungan data hasil investigasi.
- Pembatasan akses terhadap database dan file dataset.
- Potensi risiko apabila aplikasi digunakan di lingkungan produksi.

Jelaskan juga fitur keamanan yang benar-benar diimplementasikan dan fitur yang masih berupa rekomendasi.

## 15.8 Evaluation Strategy

Menjelaskan cara mengevaluasi keberhasilan sistem.

Evaluasi harus mencakup dua aspek:

### A. Technical Evaluation

Contoh evaluasi:

- Keberhasilan proses pembuatan dataset.
- Konsistensi hubungan antar tabel.
- Keberhasilan data validation.
- Keberhasilan data cleaning.
- Keberhasilan data ingestion.
- Akurasi perhitungan feature engineering.
- Konsistensi risk scoring.
- Keberhasilan anomaly detection.
- Keberhasilan API.
- Keberhasilan automated tests.

### B. Business and Model Evaluation

Contoh evaluasi:

- Kemampuan sistem mengidentifikasi aktivitas tidak biasa.
- Kesesuaian risk ranking dengan reviewed outcomes.
- Precision dan recall jika label mencukupi.
- False positive dan false negative.
- Kemampuan analyst memahami reason codes.
- Kegunaan investigation queue dalam memprioritaskan pemeriksaan.

Untuk seluruh opsi assignment, jelaskan metode evaluasi yang digunakan, hasil yang diperoleh, dan keterbatasan evaluasi.

Jangan mengklaim model memiliki akurasi tinggi tanpa hasil pengujian yang mendukung.

## 15.9 Cost and Deployment Considerations

Menjelaskan kebutuhan biaya dan strategi deployment.

Hal yang perlu dibahas:

- Biaya pengembangan.
- Biaya penggunaan library dan framework.
- Kebutuhan perangkat keras.
- Kebutuhan penyimpanan.
- Kebutuhan komputasi untuk pemrosesan data dan machine learning.
- Kebutuhan infrastruktur jika aplikasi dikembangkan lebih lanjut.
- Pilihan deployment lokal atau cloud.
- Potensi biaya operasional ketika jumlah data meningkat.

Untuk implementasi awal, prioritaskan penggunaan library open-source dan lingkungan lokal agar biaya pengembangan tetap rendah.

Jelaskan perbedaan kebutuhan deployment untuk prototipe dan lingkungan produksi.

## 15.10 Limitations

Menjelaskan keterbatasan sistem yang ditemukan selama pengembangan.

Contoh:

- Dataset merupakan data sintetis sehingga belum tentu merepresentasikan seluruh pola fraud di dunia nyata.
- Jumlah reviewed outcomes terbatas.
- Reviewed outcomes tidak selalu mencakup seluruh pelanggan.
- Rule-based scoring bergantung pada bobot dan aturan yang ditentukan.
- Isolation Forest dapat menandai aktivitas normal sebagai anomali.
- Anomaly score bukan probabilitas fraud.
- Sistem belum terintegrasi dengan transaksi digital wallet sungguhan.
- Sistem tidak melakukan pemrosesan real-time.
- Hasil investigasi masih membutuhkan keputusan manusia.

Dokumentasikan juga keterbatasan khusus yang ditemukan pada setiap opsi assignment.

## 15.11 What You Would Improve for Production

Menjelaskan peningkatan yang diperlukan apabila RiskLens akan dikembangkan menjadi sistem produksi.

Contoh peningkatan:

### Data and Infrastructure

- Menggunakan sumber data transaksi yang terintegrasi dengan sistem sebenarnya.
- Membangun data pipeline yang lebih kuat.
- Menambahkan data quality monitoring.
- Menggunakan database yang mendukung kebutuhan skala produksi.
- Menambahkan mekanisme backup dan recovery.
- Menambahkan monitoring performa dan penggunaan sumber daya.

### Fraud Detection

- Menggunakan data fraud historis yang telah diverifikasi.
- Mengembangkan pendekatan supervised learning jika label tersedia.
- Melakukan evaluasi model secara berkala.
- Melakukan kalibrasi threshold.
- Memantau false positive dan false negative.
- Menambahkan model monitoring dan drift detection.
- Memastikan hasil model tetap dapat dijelaskan.

### Application and Security

- Memperkuat autentikasi dan otorisasi.
- Menambahkan audit trail.
- Menerapkan enkripsi data yang sesuai.
- Menambahkan rate limiting pada API.
- Menambahkan logging dan monitoring.
- Melakukan pengujian keamanan.
- Menyiapkan deployment dan recovery strategy.

### Operational Improvements

- Menambahkan workflow investigasi yang lebih lengkap.
- Menambahkan mekanisme eskalasi kasus.
- Menambahkan riwayat perubahan hasil investigasi.
- Menambahkan feedback loop dari analyst.
- Menambahkan dokumentasi operasional.

Untuk masing-masing opsi assignment, jelaskan peningkatan yang paling relevan apabila solusi tersebut dikembangkan lebih lanjut.

---

# 16. AI Assistance & Ownership Note

## 16.1 Tujuan

AI Assistance & Ownership Note merupakan dokumentasi transparansi mengenai penggunaan AI selama pengembangan RiskLens.

Dokumen ini menjelaskan tools yang digunakan, kontribusi AI, kontribusi developer, proses peninjauan hasil AI, masalah yang diselesaikan, dan waktu aktual yang digunakan.

Tujuannya adalah menunjukkan bahwa developer memahami solusi yang dibangun dan bertanggung jawab terhadap hasil akhir implementasi.

Dokumen harus mencerminkan aktivitas pengembangan yang benar-benar terjadi, bukan klaim yang dibuat untuk melengkapi dokumentasi.

## 16.2 Tools Used

Mencatat seluruh tools yang digunakan selama pengembangan.

Contoh:

| Tool | Penggunaan |
|---|---|
| ChatGPT | Diskusi arsitektur, penjelasan konsep, bantuan debugging, dan review kode |
| Python | Implementasi aplikasi dan data processing |
| Pandas | Data manipulation dan analysis |
| Faker | Synthetic data generation |
| Scikit-learn | Machine learning dan anomaly detection |
| FastAPI | Backend development |
| SQLite | Persistent storage |
| SQLAlchemy | Database interaction |
| Pytest | Automated testing |
| Visual Studio Code | Code editor |
| Git dan GitHub | Version control dan repository management |

Daftar tersebut harus diperbarui sesuai tools yang benar-benar digunakan.

## 16.3 What AI Generated

Menjelaskan bagian pekerjaan yang mendapatkan bantuan AI.

Contoh aktivitas:

- Saran struktur proyek.
- Penjelasan konsep data processing.
- Rekomendasi pendekatan feature engineering.
- Contoh implementasi fungsi Python.
- Draft unit tests.
- Penjelasan error dan debugging.
- Saran dokumentasi.
- Review implementasi dan identifikasi potensi masalah.

Jelaskan bagian yang dihasilkan AI secara langsung dan bagian yang hanya mendapatkan saran atau arahan.

Jangan mengklaim seluruh kode ditulis sendiri jika sebagian dihasilkan melalui bantuan AI.

## 16.4 What You Designed Yourself

Menjelaskan keputusan dan pekerjaan yang dirancang atau ditentukan sendiri oleh developer.

Contoh:

- Memahami dan menerjemahkan kebutuhan assignment.
- Menentukan interpretasi permasalahan bisnis.
- Memilih pendekatan implementasi berdasarkan kebutuhan.
- Menentukan struktur dataset.
- Menentukan skenario data sintetis.
- Meninjau hasil pengolahan data.
- Menentukan keputusan akhir terhadap saran AI.
- Memilih fitur yang relevan untuk risk detection.
- Mengevaluasi hasil implementasi.
- Menentukan prioritas perbaikan.

Bagian ini harus menggambarkan kontribusi developer yang benar-benar dilakukan.

## 16.5 How You Reviewed Generated Code

Menjelaskan bagaimana kode atau solusi yang dihasilkan AI diperiksa sebelum digunakan.

Contoh proses:

1. Memahami tujuan kode yang disarankan.
2. Memeriksa apakah kode sesuai dengan persyaratan assignment.
3. Memeriksa struktur dan tipe data.
4. Menjalankan kode secara lokal.
5. Memeriksa hasil output.
6. Menguji kondisi normal dan edge cases.
7. Menjalankan automated tests jika tersedia.
8. Memperbaiki kode jika ditemukan kesalahan.
9. Memastikan developer memahami fungsi kode sebelum menggunakannya.

Jelaskan metode review yang benar-benar dilakukan pada setiap opsi.

## 16.6 One AI Suggestion You Rejected or Corrected

Mencatat minimal satu saran AI yang ditolak atau dikoreksi.

Informasi yang harus dicantumkan:

- Saran AI yang diberikan.
- Alasan saran tersebut tidak digunakan atau perlu diperbaiki.
- Keputusan akhir developer.
- Dampak keputusan terhadap implementasi.

Contoh format:

**AI Suggestion:** [Tuliskan saran AI.]

**Reason for Rejection or Correction:** [Jelaskan mengapa saran tersebut kurang sesuai.]

**Final Decision:** [Jelaskan pendekatan yang dipilih.]

Contoh harus berasal dari pengalaman pengembangan yang benar-benar terjadi.

## 16.7 One Issue You Resolved

Mencatat minimal satu masalah teknis atau implementasi yang berhasil diselesaikan selama pengembangan.

Informasi yang harus dicantumkan:

- Deskripsi masalah.
- Gejala atau error yang ditemukan.
- Penyebab masalah.
- Langkah penyelesaian.
- Hasil setelah perbaikan.
- Apakah penyelesaian dilakukan secara mandiri atau dengan bantuan AI.

Masalah yang dicatat dapat berupa:

- Kesalahan data processing.
- Kesalahan normalisasi identifier.
- Kesalahan parsing timestamp.
- Masalah hubungan antar dataset.
- Kesalahan perhitungan fitur.
- Kesalahan model.
- Masalah API.
- Masalah integrasi frontend dan backend.

Gunakan masalah yang benar-benar ditemukan dan diselesaikan selama pengembangan.

## 16.8 Remaining Uncertainties

Menjelaskan hal-hal yang belum sepenuhnya dipahami, belum diuji, atau masih membutuhkan validasi.

Contoh:

- Apakah pola data sintetis cukup mewakili kondisi fraud sebenarnya?
- Apakah bobot risk scoring sudah sesuai untuk penggunaan nyata?
- Apakah Isolation Forest merupakan metode yang paling sesuai?
- Apakah reviewed outcomes cukup untuk evaluasi?
- Apakah arsitektur penyimpanan cukup untuk skala data yang lebih besar?
- Apakah sistem sudah memenuhi kebutuhan keamanan produksi?

Untuk setiap ketidakpastian, jelaskan apakah hal tersebut memengaruhi hasil akhir atau hanya menjadi peluang pengembangan berikutnya.

Jangan menyembunyikan ketidakpastian yang masih ada.

## 16.9 Actual Time Spent per Option

Waktu pengerjaan Option A dicatat pada `docs/documentation.md`.

| Option | Aktivitas Utama | Waktu Aktual |
|---|---|---:|
| Option A | Fraud & Risk Intelligence (RiskLens) | 18 jam 35 menit |
| Option B | Tidak dikerjakan | 0 jam |
| Option C | Tidak dikerjakan | 0 jam |
| Option D | Tidak dikerjakan | 0 jam |
| **Total** | | **18 jam 35 menit** |

Rentang kalender pengerjaan adalah Senin, 28 Desember 2026 pukul 19.35 sampai Rabu, 30 Desember 2026 pukul 17.35, yaitu 46 jam. Rentang kalender tersebut mencakup jeda istirahat; total waktu kerja aktif dihitung dari interval mulai/berhenti yang dicatat.

## 16.10 Ownership and Accountability

Developer bertanggung jawab terhadap seluruh hasil akhir proyek, termasuk kode yang mendapatkan bantuan AI.

Developer harus mampu:

- Menjelaskan arsitektur sistem.
- Menjelaskan alasan pemilihan teknologi.
- Menjelaskan struktur dan hubungan dataset.
- Menjelaskan proses data cleaning.
- Menjelaskan logika feature engineering.
- Menjelaskan metode risk scoring.
- Menjelaskan anomaly detection.
- Menjelaskan hasil evaluasi.
- Menjalankan dan menguji aplikasi.
- Mengidentifikasi keterbatasan implementasi.

Penggunaan AI tidak menggantikan tanggung jawab developer dalam memahami, memeriksa, menguji, dan mempertanggungjawabkan implementasi.

---

# 17. Final Documentation Requirements

Dokumentasi akhir RiskLens harus mencakup:

1. README.md
2. PRD.md
3. Technical Decision Note (TDN)
4. AI Assistance & Ownership Note
5. Data Dictionary
6. Synthetic Dataset Documentation
7. Data Quality Report
8. Model Evaluation Report
9. API Documentation
10. Test Execution Report
11. Execution Evidence (ringkasan ingestion, data quality, feature snapshot, scoring, API, dan hasil test)

TDN dan AI Assistance & Ownership Note dapat disimpan sebagai bagian dari dokumentasi utama atau sebagai dua file Markdown terpisah.

Struktur dokumentasi yang disarankan:

```text
docs/
├── PRD.md
├── technical-decision-note.md
├── ai-assistance-and-ownership-note.md
├── data-dictionary.md
├── synthetic-dataset-documentation.md
├── data-quality-report.md
├── model-evaluation-report.md
└── test-execution-report.md
```

## Final Acceptance Criteria

- [ ] Technical Decision Note tersedia.
- [ ] Business problem dijelaskan.
- [ ] Key assumptions didokumentasikan.
- [ ] Selected approach dijelaskan.
- [ ] Architecture and data flow tersedia.
- [ ] Major decisions didokumentasikan.
- [ ] Security considerations dijelaskan.
- [ ] Evaluation strategy dijelaskan.
- [ ] Cost and deployment considerations dijelaskan.
- [ ] Limitations dicatat.
- [ ] Production improvements dijelaskan.
- [ ] TDN menjelaskan Option A yang dipilih; opsi lain dicatat tidak dikerjakan.
- [ ] AI Assistance & Ownership Note tersedia.
- [ ] Tools used dicatat.
- [ ] Kontribusi AI dijelaskan.
- [ ] Kontribusi developer dijelaskan.
- [ ] Proses review kode AI dijelaskan.
- [ ] Minimal satu saran AI yang ditolak atau dikoreksi dicatat.
- [ ] Minimal satu masalah yang diselesaikan dicatat.
- [ ] Remaining uncertainties dijelaskan.
- [ ] Waktu aktual setiap opsi dicatat.
- [ ] Feature engineering memiliki definisi fitur, jendela waktu, dan aturan `as_of` yang dapat diuji.
- [ ] Rule-based scoring deterministik dan mencantumkan reason codes, evidence, serta method version.
- [ ] Automated tests mencakup duplicate, missing identifier, temporal leakage, dan unknown customer.
- [ ] Execution evidence tersedia dan berasal dari run aplikasi yang sebenarnya.
- [ ] Klaim risk score dan anomaly score tidak menyatakan probabilitas atau bukti fraud.
- [ ] Seluruh dokumentasi sesuai dengan implementasi yang benar-benar dikerjakan.


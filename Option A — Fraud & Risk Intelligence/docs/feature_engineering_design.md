# RiskLens — Feature Engineering Design

## 1. Overview

Feature Engineering mengubah aktivitas login dan transaksi menjadi snapshot behavioral features pada waktu evaluasi tertentu (`as_of`).

Implementasi berjalan secara batch menggunakan SQLite dan SQLAlchemy ORM. Setiap feature snapshot memiliki metadata customer, timestamp `as_of`, versi pipeline, nilai feature, dan status ketersediaan feature.

**Feature pipeline version:** `feature_pipeline_v1.0`

Semua time windows menggunakan interval setengah terbuka:

`[as_of - N days, as_of)`

Dengan demikian, aktivitas yang terjadi tepat pada `as_of` tidak ikut dihitung ke dalam snapshot tersebut.

## 2. Shared Feature Engineering Foundation

**File:** `app/feature_engineering/feature_engineering_service.py`

Tanggung jawab:

1. Memvalidasi dan menormalisasi `as_of` menjadi timezone-aware UTC.
2. Menolak datetime `as_of` tanpa timezone.
3. Membuat window 7 hari dan 30 hari.
4. Memastikan cakupan dataset mencukupi untuk window yang diminta.
5. Menyediakan context yang sama kepada seluruh feature services.
6. Menetapkan versi pipeline `feature_pipeline_v1.0`.

Periode aktivitas baseline:

- Awal: 1 September 2026 pukul 00.00 WIB.
- Akhir: sebelum 1 November 2026 pukul 00.00 WIB.
- UTC: `[2026-08-31 17:00:00, 2026-10-31 17:00:00)`.

History yang tidak lengkap menghasilkan status `insufficient_history`, bukan nilai nol.

## 3. Feature Definitions

Feature aggregation menghasilkan delapan fitur.

| Feature | Window | Definition |
|---|---|---|
| `transaction_count_7d` | 7 hari | Jumlah transaksi valid pelanggan dalam window |
| `transaction_count_30d` | 30 hari | Jumlah transaksi valid pelanggan dalam window |
| `average_transaction_amount_30d` | 30 hari | Rata-rata amount positif dalam window |
| `max_transaction_amount_30d` | 30 hari | Amount positif maksimum dalam window |
| `failed_login_count_7d` | 7 hari | Jumlah login dengan `login_status = Failed` |
| `distinct_devices_30d` | 30 hari | Jumlah device unik dari login dan transaksi |
| `new_device_count_7d` | 7 hari | Jumlah device yang baru digunakan customer dalam window 7 hari |
| `distinct_ip_count_30d` | 30 hari | Jumlah IP unik dari login events |

### 3.1 Transaction Features

**File:** `app/feature_engineering/transaction_feature_service.py`

- Mengambil transaksi melalui SQLAlchemy.
- Status `Success`, `Failed`, dan `Pending` tetap dihitung sebagai aktivitas.
- Statistik amount hanya menggunakan nilai positif.
- Customer registration date dan dataset coverage diperiksa sebelum nilai dianggap lengkap.
- Tidak ada transaksi pada history lengkap menghasilkan count `0`.
- Jika tidak ada transaksi untuk statistik amount, average dan maximum bernilai `null` dengan status `no_transactions`.
- History yang tidak cukup menghasilkan `null` dengan status `insufficient_history`.

### 3.2 Login Feature

**File:** `app/feature_engineering/login_feature_service.py`

Menghitung `failed_login_count_7d` dengan menghitung event yang memiliki `login_status = Failed` dalam window 7 hari.

- Jika customer memiliki history lengkap tetapi tidak memiliki login event, nilai count adalah `0` dengan status `no_login_events`.
- Jika history tidak lengkap, nilai feature adalah `null` dengan status `insufficient_history`.

### 3.3 Device and IP Features

**File:** `app/feature_engineering/device_ip_feature_service.py`

- `distinct_devices_30d` menghitung gabungan device unik yang muncul pada login events dan transactions.
- `distinct_ip_count_30d` menghitung IP unik dari login events.
- Customer history harus mencakup seluruh window.
- Tidak adanya aktivitas menghasilkan status yang sesuai (`no_activity` atau `no_login_events`), bukan dianggap sebagai history yang tidak lengkap.

### 3.4 New Device Feature

**File:** `app/feature_engineering/new_device_feature_service.py`

`new_device_count_7d` menghitung device yang muncul pada window 7 hari dan belum pernah digunakan customer pada aktivitas sebelumnya yang tersedia sejak tanggal registrasi customer.

Perhitungan ini membandingkan riwayat penggunaan device oleh customer, bukan hanya nilai global `devices.first_seen_at`.

Customer yang terdaftar sebelum awal periode aktivitas sintetis tidak memiliki riwayat device sebelum periode tersebut. Untuk customer tersebut, novelty device tidak dapat dipastikan dan status feature menjadi `insufficient_history`.

Feature tetap dipertahankan pada feature layer dan Rule-Based scoring. Feature ini tidak digunakan oleh Isolation Forest baseline.

## 4. Feature Aggregation

**File:** `app/feature_engineering/feature_aggregation_service.py`

`FeatureAggregationService` memanggil empat layanan feature:

- `TransactionFeatureService`
- `LoginFeatureService`
- `DeviceIPFeatureService`
- `NewDeviceFeatureService`

Service menggabungkan delapan feature dan delapan status dalam urutan deterministik. Proses akan gagal jika salah satu feature atau status yang diwajibkan tidak tersedia.

## 5. Feature Status Semantics

Status feature membedakan nilai nol yang valid dari data yang tidak tersedia.

Status yang digunakan meliputi:

- `complete`: feature berhasil dihitung dari history yang mencukupi.
- `insufficient_history`: cakupan history tidak mencukupi.
- `no_activity`: tidak ada aktivitas relevan dalam window.
- `no_login_events`: tidak ada login events untuk perhitungan IP atau login.
- `no_transactions`: tidak ada transaksi untuk statistik amount.

Status tidak boleh dihapus atau dipaksa menjadi angka nol ketika maknanya menunjukkan history tidak mencukupi.

## 6. Feature Persistence

**Model:** `app/models/customer_feature.py`  
**Service:** `app/feature_engineering/feature_persistence_service.py`

Snapshot disimpan pada tabel `customer_features`.

Identitas snapshot:

- `customer_id`
- `as_of`
- `feature_pipeline_version`

Kombinasi tersebut memiliki unique constraint.

`FeaturePersistenceService`:

1. Memvalidasi `customer_id`, pipeline version, dan `as_of`.
2. Memastikan `as_of` timezone-aware dan menormalisasikannya ke UTC.
3. Memastikan tepat delapan feature dan delapan status tersedia.
4. Mengonversi nilai Decimal/datetime dan struktur bersarang menjadi nilai JSON-compatible.
5. Memasukkan snapshot baru jika belum tersedia.
6. Memperbarui feature/status dan `updated_at` jika snapshot dengan identitas yang sama sudah ada.

Pada baseline, 300 customer menghasilkan 300 feature snapshots. Menjalankan persistence kembali untuk identitas snapshot yang sama memperbarui snapshot yang sudah ada, bukan membuat baris baru.

## 7. Baseline Feature Snapshot

Pada baseline 300 customer, delapan feature menghasilkan total 2.400 status feature.

Distribusi status:

| Status | Count |
|---|---:|
| `complete` | 1,000 |
| `insufficient_history` | 300 |
| `no_activity` | 220 |
| `no_login_events` | 440 |
| `no_transactions` | 440 |
| **Total** | **2,400** |

Seluruh 300 snapshot memiliki `new_device_count_7d` berstatus `insufficient_history`. Ini menjadi alasan teknis fitur tersebut dikeluarkan dari input Isolation Forest, tetapi tetap tersedia untuk Rule-Based pipeline.

## 8. Testing

Test coverage mencakup:

- UTC normalization dan penolakan timezone-naive `as_of`.
- Pembentukan window 7 hari dan 30 hari.
- Batas window dan pencegahan temporal leakage.
- Complete/insufficient history.
- Perhitungan transaction count dan amount.
- Status transaksi yang dihitung.
- Failed login count.
- Distinct devices dan IP.
- New device berdasarkan histori customer.
- Aggregation delapan fitur.
- Persistence, update snapshot, unique identity, dan JSON normalization.

File test berada pada `tests/`, termasuk `test_feature_engineering_pipeline.py`, `test_transaction_feature_service.py`, `test_login_feature_service.py`, `test_device_ip_feature_service.py`, `test_new_device_feature_service.py`, `test_feature_aggregation_service.py`, dan `test_feature_persistence_service.py`.

Pada Phase 12.4, 13 pytest-compatible feature engineering tests dijalankan dan lulus. Beberapa test manual dari Phase 5 juga telah dijalankan pada saat implementasi.

## 9. Technical Principles

1. Seluruh feature memakai `as_of` yang eksplisit dan UTC.
2. Window memakai `[start, end)` untuk mencegah double counting.
3. Data setelah `as_of` tidak boleh memengaruhi feature snapshot.
4. Missing history tidak disamakan dengan tidak adanya aktivitas.
5. `reviewed_outcomes` dan `legacy_blocked` tidak digunakan sebagai feature.
6. Versi feature pipeline dicatat pada setiap snapshot.
7. Feature snapshot dapat ditelusuri dan dihitung ulang secara deterministik untuk input dan versi yang sama.

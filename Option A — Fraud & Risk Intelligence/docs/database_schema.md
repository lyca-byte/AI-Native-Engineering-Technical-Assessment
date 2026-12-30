# RiskLens Database Schema Design

## 1. Overview

RiskLens menggunakan SQLite sebagai persistent relational database dan SQLAlchemy 2.x ORM untuk pemetaan model serta operasi database.

Database menyimpan lima dataset hasil cleaning (customer, device, login, transaction, dan evaluation-only reviewed outcomes), snapshot feature point-in-time, catatan investigasi analyst, serta metadata batch ingestion.

Implementasi memiliki delapan tabel ORM.

## 2. Database Tables

### 2.1 `customer_profiles`

Menyimpan profil pelanggan sintetis.

- **Primary key:** `customer_id`
- **Columns:** `customer_id`, `full_name`, `email`, `phone_number`, `registration_date`, `account_status`, `legacy_blocked`.

`legacy_blocked` adalah flag historis, bukan label fraud dan tidak digunakan sebagai ground truth.

### 2.2 `devices`

Menyimpan informasi perangkat.

- **Primary key:** `device_id`
- **Columns:** `device_id`, `device_type`, `operating_system`, `browser`, `first_seen_at`.

### 2.3 `login_events`

Menyimpan aktivitas login.

- **Primary key:** `event_id`
- **Foreign keys:**
  - `customer_id` -> `customer_profiles.customer_id`
  - `device_id` -> `devices.device_id`
- **Columns:** `event_id`, `customer_id`, `device_id`, `event_timestamp`, `ip_address`, `location`, `login_status`.

### 2.4 `transactions`

Menyimpan aktivitas transaksi.

- **Primary key:** `transaction_id`
- **Foreign keys:**
  - `customer_id` -> `customer_profiles.customer_id`
  - `device_id` -> `devices.device_id`
- **Columns:** `transaction_id`, `customer_id`, `device_id`, `transaction_timestamp`, `amount`, `transaction_type`, `transaction_status`, `merchant_id`.

### 2.5 `reviewed_outcomes`

Menyimpan reviewed outcomes sintetis yang disediakan dataset untuk evaluasi metode.

- **Primary key:** `review_id`
- **Foreign key:** `customer_id` -> `customer_profiles.customer_id`
- **Columns:** `review_id`, `customer_id`, `review_timestamp`, `outcome`, `analyst_note`.

Tabel ini tidak digunakan sebagai input feature, training label Isolation Forest, atau evidence Rule-Based scoring. Outcome inconclusive dikecualikan dari binary classification metrics.

### 2.6 `ingestion_batches`

Mencatat hasil pemrosesan ingestion per dataset.

- **Primary key:** `id`
- **Columns:** `id`, `dataset_name`, `started_at`, `completed_at`, `records_read`, `records_accepted`, `records_rejected`, `records_updated`, `duplicates_skipped`, `status`.

Catatan interpretasi kolom berdasarkan implementasi saat ini:

- `records_read`: jumlah baris pada cleaned CSV yang dibaca.
- `records_accepted`: jumlah record baru yang berhasil di-insert pada batch tersebut.
- `records_rejected`: jumlah record dengan konflik primary key yang dikarantina saat ingestion.
- `duplicates_skipped`: jumlah record yang primary key dan seluruh nilai mapped-nya identik dengan record yang sudah ada.
- `records_updated`: saat ini diisi `0`; ingestion tidak melakukan update/upsert pada record yang sudah tersimpan.
- `status`: status batch, misalnya `running`, `completed`, atau `failed`.

### 2.7 `customer_features`

Menyimpan snapshot behavioral features untuk setiap customer pada waktu evaluasi tertentu.

- **Primary key:** `id` (autoincrement).
- **Foreign key:** `customer_id` -> `customer_profiles.customer_id`.
- **Unique constraint:** kombinasi `customer_id`, `as_of`, dan `feature_pipeline_version`.
- **Columns:** `id`, `customer_id`, `as_of`, `feature_pipeline_version`, `features`, `feature_status`, `created_at`, `updated_at`.

`features` dan `feature_status` disimpan sebagai JSON. Snapshot dapat diperbarui untuk identitas snapshot yang sama; snapshot berbeda pada waktu atau versi pipeline berbeda tetap dapat disimpan.

### 2.8 `investigation_reviews`

Menyimpan hasil investigasi operasional yang dikirim oleh analyst melalui dashboard/API.

- **Primary key:** `review_id` (UUID string).
- **Foreign key:** `customer_id` -> `customer_profiles.customer_id`.
- **Columns:** `review_id`, `customer_id`, `outcome`, `analyst_note`, `review_timestamp`.
- **Index:** customer dan review timestamp.

Outcome yang diterima: `confirmed_fraud`, `confirmed_legitimate`, dan `inconclusive`. Catatan analyst bersifat opsional dan dibatasi maksimal 1.000 karakter setelah normalisasi whitespace.

Tabel ini berbeda dari `reviewed_outcomes`. Data investigasi operasional tidak mengubah label evaluasi sintetis.

## 3. Relationships and Integrity

- Satu customer dapat memiliki banyak login events, transactions, customer feature snapshots, reviewed outcomes, dan investigation reviews.
- Satu device dapat direferensikan oleh banyak login events dan transactions.
- Activity records harus mereferensikan customer dan device yang tersedia.
- Reviewed outcomes dan investigation reviews harus mereferensikan customer yang tersedia.
- SQLite foreign-key enforcement diaktifkan pada koneksi database.
- Timestamp database mengikuti konvensi UTC.
- Source identifier menjadi primary key untuk tabel aktivitas dan evaluation labels.
- Feature snapshot memiliki unique identity berdasarkan customer, `as_of`, dan pipeline version.

## 4. Ingestion and Persistence Principles

1. Hanya cleaned CSV yang di-ingest ke lima tabel dataset.
2. Urutan ingestion mengikuti dependency foreign key: customer profiles, devices, login events, transactions, lalu reviewed outcomes.
3. Jika primary key belum ada, record baru di-insert.
4. Jika primary key sudah ada dan seluruh nilai sama, record dilewati sebagai duplicate.
5. Jika primary key sudah ada tetapi kontennya berbeda, incoming record dikarantina sebagai `conflicting_existing_record`; record database yang lama tidak ditimpa.
6. Re-running ingestion dengan sumber yang sama tidak menambah record baru.
7. Setiap dataset ingestion dicatat pada `ingestion_batches`.
8. Feature snapshots menggunakan insert-or-update berdasarkan identitas snapshot.
9. `reviewed_outcomes` tetap terpisah dari fitur/scoring, sedangkan `investigation_reviews` menyimpan tindakan analyst.

## 5. Implementation Snapshot

Pada project archive yang diperiksa, database berisi delapan tabel ORM yang disebutkan di atas. Jumlah record dataset hasil cleaning yang menjadi baseline project:

| Dataset | Cleaned records |
|---|---:|
| `customer_profiles` | 300 |
| `devices` | 50 |
| `login_events` | 1,995 |
| `transactions` | 2,994 |
| `reviewed_outcomes` | 45 |
| `customer_features` | 300 |

Jumlah pada tabel `ingestion_batches` dan `investigation_reviews` dapat berubah karena aktivitas pengujian dan penggunaan aplikasi; keduanya bukan jumlah record sintetis tetap.

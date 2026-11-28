# API backend untuk membaca view Notion KW

Impor [spesifikasi OpenAPI 3.1](./notion-kw-view.openapi.json) ke editor OpenAPI atau klien yang mendukungnya. Ganti alamat server dengan domain instalasi Notion KW. Contoh memakai `http://localhost:3000` dan ID fiktif.

## Pilih sumber data

| Kebutuhan | Endpoint | Bagian respons |
| --- | --- | --- |
| Baris sesuai view yang sudah dibagikan | `POST /api/rpc/shares.get` | `data.views[].rows` |
| Angka atau grafik dari view yang dibagikan | `POST /api/rpc/shares.get` | `data.views[].numberValue` atau `chartData` |
| Daftar database, view dan properti dari workspace | `POST /api/rpc/boot` | `data.databases[]` |
| Semua baris aktif dalam database yang dapat diakses | `POST /api/rpc/records.list` | `data[]` |
| Konten, komentar dan histori satu record | `POST /api/rpc/records.get` | `data.record`, `content`, `comments`, `history` |

## Baca view yang dibagikan

Gunakan tautan berbagi view yang sudah aktif. Ambil 64 karakter heksadesimal setelah `/s/` sebagai `token`. Untuk **View Only**, jalankan login di bagian berikut dan tambahkan `-b "$NOTION_COOKIE_JAR"` ke permintaan. Untuk **Public View**, token berfungsi sebagai akses bagi pemegang tautan, dengan aturan izin dan penguncian yang berlaku pada target.

```bash
: "${NOTION_BASE_URL:=http://localhost:3000}"
: "${NOTION_VIEW_TOKEN:?Isi dari secret store}"
jq -n '{token:env.NOTION_VIEW_TOKEN}' |
  curl -sS --fail-with-body "$NOTION_BASE_URL/api/rpc/shares.get" \
    -H 'Content-Type: application/json' --data-binary @-
```

Untuk tautan yang langsung menuju view, objek view ada di `data.views[0]`. Untuk tautan dashboard, cari `data.views[]` dengan `id` yang diinginkan, karena dashboard dapat memuat beberapa view. Tautan record mengisi `data.record`. Jika dashboard mengembalikan HTTP 200 dengan `data.page.passwordLocked: true`, lakukan `pageAccess.unlock` memakai ID halaman dan ulangi pembacaan.

| Tipe view | Isi respons |
| --- | --- |
| `table`, `calendar`, `gallery` | `properties` dan `rows`. Untuk kalender, rentang bulan yang sedang terlihat di browser bukan parameter API. |
| `board` | `properties` dan `rows`. Backend menyaring grup yang disembunyikan jika group-by dikonfigurasi. |
| `chart` | `chartData[]` dengan `key`, `label`, dan `value`. `rows` kosong. |
| `number` | `numberValue` berupa angka atau `null`. `rows` kosong. |
| `form` | Definisi properti form. `rows` kosong. Untuk data jawaban, gunakan sesi yang punya izin baca ke database sumber. |

Backend menerapkan `filter`, `groupFilter`, dan `sorts` yang tersimpan. Kolom tersembunyi dikeluarkan. Properti person dan relation pada hasil berbagi diproyeksikan menjadi label teks. Filter sementara, pencarian, dan filter URL dari UI tidak ikut dikirim lewat `shares.get`. Respons berisi seluruh hasil sekaligus, tanpa parameter paginasi.

## Login dan temukan ID view

Gunakan akun berperan minimal `viewer`. Isi `NOTION_USERNAME` dan `NOTION_PASSWORD` sebagai environment variables melalui secret store. Simpan cookie sesi di cookie jar dengan akses lokal terbatas. Contoh berikut menggunakan Bash, cURL, dan jq.

```bash
: "${NOTION_BASE_URL:=http://localhost:3000}"
: "${NOTION_USERNAME:?Isi dari secret store}"
: "${NOTION_PASSWORD:?Isi dari secret store}"
NOTION_COOKIE_JAR="$(mktemp)"
trap 'rm -f "$NOTION_COOKIE_JAR"' EXIT

jq -n '{username:env.NOTION_USERNAME, password:env.NOTION_PASSWORD}' |
  curl -sS --fail-with-body "$NOTION_BASE_URL/api/rpc/auth.login" \
    -c "$NOTION_COOKIE_JAR" -H 'Content-Type: application/json' --data-binary @- |
  jq -e '.ok and (.data.mustChangePassword | not)'

curl -sS --fail-with-body "$NOTION_BASE_URL/api/rpc/boot" \
  -b "$NOTION_COOKIE_JAR" -H 'Content-Type: application/json' \
  -H "X-Workspace-Id: ${NOTION_WORKSPACE_ID:-default}" --data '{}' |
  jq '{workspace:.data.workspace, views:[.data.databases[] | .views[] |
      {id,databaseId,name,type}]}'
```

Login mengembalikan `Set-Cookie: aaw_session=...`. Jika `data.mustChangePassword` bernilai `true`, ganti password akun melalui aplikasi sebelum mengambil data. Sesi mengikuti konfigurasi `SESSION_DAYS` instalasi. Ulangi login jika sesi berakhir. Untuk API RPC, kirim `Content-Type: application/json`. Klien server bisa mengosongkan header `Origin`. Jika mengirimnya, host pada Origin harus cocok dengan host yang dilihat aplikasi.

Untuk jalur terautentikasi, gunakan `X-Workspace-Id` yang sama pada `boot`, `records.list`, `records.get`, dan `pageAccess.unlock`. Verifikasi `data.workspace.id` pada respons boot, karena ID workspace yang tidak dikenal membuat server memilih workspace default. `shares.get` menentukan workspace dari token.

## Baca record dari database

Gunakan `databaseId` yang menaungi view. Contoh mengambil judul dan tanggal terakhir diperbarui. Ganti `prop-title` dengan ID properti bertipe `title` dari respons boot.

```bash
curl -sS --fail-with-body "$NOTION_BASE_URL/api/rpc/records.list" \
  -b "$NOTION_COOKIE_JAR" -H 'Content-Type: application/json' \
  -H "X-Workspace-Id: ${NOTION_WORKSPACE_ID:-default}" \
  --data '{"databaseId":"db-demo"}' |
  jq '.data[] | {id, judul:.values["prop-title"], updatedAt}'
```

Untuk menerapkan aturan view internal pada hasil tersebut, pasangkan `view.config` dengan `database.properties`. Jalankan filter umum dan filter kelompok bersama-sama, kemudian urutkan menurut `sorts`. Jika tidak ada sort aktif, urutan view mengikuti `position`. Implementasi aplikasi tersedia di `src/lib/query.ts` dan `src/components/views/view-host.tsx`. Filter relatif bergantung pada zona waktu proses yang menjalankan filter, dan nilai `me` merujuk ke akun yang membaca data. Gunakan `shares.get` jika integrasi hanya memerlukan hasil view tersimpan yang dibagikan.

| Properti | Bentuk pada `record.values[propertyId]` |
| --- | --- |
| Title, text, URL | String |
| Number, auto number | Angka |
| Select, status | ID opsi. Cocokkan dengan `property.config.options[].id` untuk mendapatkan nama. |
| Multi-select | Array ID opsi |
| Person, relation | Array ID user/record pada jalur database |
| Date | Objek `{ "start": "2026-11-16" }`, opsional `end`. Nilai dengan jam berbentuk ISO 8601. |
| Checkbox | Boolean |
| Formula, rollup | Hasil hitung, misalnya angka, teks, boolean, tanggal, array atau objek error |
| Created/edited | Metadata waktu atau identitas pengguna, tergantung jenis properti |

Nilai kosong dapat berupa `null` atau key yang tidak tersedia. Untuk detail satu baris, kirim `{"id":"record-demo"}` ke `records.get`. Jika sumber terkunci dan akun memiliki izin, kirim `{"id":"db-demo","password":"CONTOH_PASSWORD_HALAMAN"}` ke `pageAccess.unlock`, simpan cookie baru dengan `-b` dan `-c` pada jar yang sama, lalu ulangi pembacaan.

## Penanganan respons

Respons sukses berbentuk `{"ok":true,"data":...}`. Respons gagal berbentuk `{"ok":false,"error":{"code":"NOT_FOUND","message":"Database tidak ditemukan"}}`.

| HTTP | Kode atau kondisi | Tindakan |
| --- | --- | --- |
| 400 | `INVALID_INPUT` | Periksa JSON, nama field, ID, dan format token. |
| 401 | `UNAUTHENTICATED`, `SHARE_LOGIN_REQUIRED`, `INVALID_LOGIN` | Buat ulang sesi atau periksa kredensial sesuai kode. |
| 403 | `CSRF`, `FORBIDDEN`, `PASSWORD_CHANGE_REQUIRED`, `INVALID_PAGE_PASSWORD` | Periksa origin dan Content-Type, izin, atau password sesuai kode. |
| 404 | `NOT_FOUND` | Periksa ID, workspace, izin, status token, atau kunci database. `records.list` dapat memetakan kegagalan akses database ke 404. |
| 423 | `PAGE_LOCKED` | Buka database dengan akun yang berizin lalu ulangi. |
| 429 | `LOCKED` | Tunggu sesuai pesan sebelum mencoba login atau membuka kunci lagi. |
| 500 | `INTERNAL` | Periksa log server jika berulang. |

Integrasi ini menggunakan endpoint RPC yang sudah tersedia di backend lokal. Kontrak disusun dari kode aplikasi. Contoh memakai data dummy dan belum dijalankan dengan sesi produksi.

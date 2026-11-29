# herdr-orc-bridge (`orcmail`)

Jembatan komunikasi berbasis berkas (*file-based mailboxes*) dan notifikasi pointer satu baris antara agen AI pekerja di pane Herdr dan Orc (koordinator kampanye).

## Mengapa `orcmail`?

1. **Ringan & Hemat Konteks**: Laporan ditulis ke dalam berkas markdown di `state/inbox/`. Notifikasi yang dikirim ke Orc hanya berupa *pointer* satu baris (`MAIL <path> :: <kind> :: <subject> :: from <pane>`), sehingga jendela konteks Orc tidak terbebani tumpukan teks.
2. **Bebas Timer/Polling**: Menggantikan loop `sleep` atau polling manual dengan event *wake-up* instan melalui soket Herdr API (`herdr agent prompt`).
3. **Resolusi Dinamis Tanpa Cache**: Nomor pane (mis. `wG:p1`, `wG:p2C`), nama tab, dan nama workspace dapat berganti kapan saja saat sesi terminal di-restart. `orcmail` menyelesaikan identitas dan sasaran secara dinamis pada setiap pemanggilan tanpa menggunakan file cache.
4. **Protokol Anti-Piling & Pemulihan**: Pengiriman order (`orcmail order`) memverifikasi status agen sasaran (menolak menumpuk jika sibuk via exit 3) dan memiliki pemulihan otomatis via `esc` jika agen terhenti sebelum beralih ke status `working`.

---

## 5 Contoh Nyata Penggunaan

```bash
# 1. Validasi kesiapan kanal sebelum mulai bekerja (bootstrap wajib)
bin/orcmail doctor

# 2. Kirim laporan penyelesaian tugas ke Orc
bin/orcmail report "ORDER AE selesai: orcmail + AGENTS + uji TAP" --file hasil.md

# 3. Minta keputusan arsitektur saat terblokir
bin/orcmail ask "BLOCKED: konflik skema migration v2" --text "Perlu arahan..."

# 4. Lihat daftar pesan inbox yang belum di-ack
bin/orcmail inbox

# 5. Konfirmasi baca dan arsipkan pesan
bin/orcmail ack 20261129_152407-wG-p2C-test-subject
```

---

## Outbound: Menjawab Blocked (`orcmail deal`)

Ketika sebuah agen di pane terhenti oleh dialog izin interaktif (misalnya konfirmasi eksekusi perintah terminal berbahaya / di luar sandbox), daemon `herdr-watch` otomatis mendeteksi status `blocked` dan mengirim notifikasi satu baris ke Orc:
`BLOCKED wG:p2K (agy) @ 22:45:10 :: podman rm -f p3-c4 ... | opts: 1=yes 2=yes-conv 3=yes-persist 4=no`

Orc dapat langsung menjawab dialog izin dari pane-nya sendiri tanpa perlu berpindah konteks terminal:

```bash
# Jawab dialog di pane wG:p2K dengan opsi 3 (yes-persist)
bin/orcmail deal wG:p2K 3
```

### Mekanisme & Batasan `deal`:
1. **Pemeriksaan Status Awal**: `deal` memeriksa status pane sasaran **sebelum** mengirim tombol. Jika status pane bukan `blocked` (misalnya dialog sudah dijawab atau giliran sudah selesai), `deal` **menolak menekan** (exit 2) untuk mencegah salah ketik ke proses aktif.
2. **Injeksi Tombol**: Mengirim tombol opsi (`1`..`4`) diikuti tombol `enter` via API Herdr (`herdr agent send-keys <pane> <choice> enter`).
3. **Verifikasi Transisi**: Menunggu hingga 5 detik untuk membuktikan bahwa pane benar-benar keluar dari status `blocked` (beralih ke `working` atau `idle`). Jika tetap `blocked` setelah 5 detik, dilaporkan gagal (exit 4).
4. **Batasan**: Hanya bekerja pada dialog izin interaktif yang sedang menunggu input tombol angka. Dilarang digunakan pada pane yang sedang aktif berjalan.

---

## Batasan Keamanan & Kredensial

> [!WARNING]
> **Kanal ini khusus untuk koordinasi alur kerja dan pelaporan status.** Dilarang keras menulis rahasia, kunci privat, token produksi, atau kredensial API ke dalam subjek maupun berkas laporan `orcmail`. Gunakan referensi placeholder atau secret store tersendiri.

---

## Arsitektur Kotak Surat

```
state/
├── inbox/      # Laporan (report) & permohonan keputusan (ask) dari pane ke Orc
├── outbox/     # Perintah tugas (order) dari Orc ke pane pekerja
└── archive/    # Berkas yang sudah dikonfirmasi (ack)
```

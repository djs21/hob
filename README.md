# herdr-orc-bridge (`orcmail`)

Jembatan komunikasi berbasis berkas (*file-based mailboxes*) dan notifikasi pointer satu baris antara agen AI pekerja di pane Herdr dan Orc (koordinator kampanye).

Untuk referensi teknis ringkas yang ditujukan bagi agen AI (arsitektur, skema policy, adapter, engine, pengujian, dan daftar perintah dengan rujukan `file:line`), lihat [docs/README.md](docs/README.md).

---

## 1. Mengapa `orcmail`?

1. **Ringan & Hemat Konteks**: Laporan ditulis ke dalam berkas markdown di `state/inbox/`. Notifikasi yang dikirim ke Orc hanya berupa *pointer* satu baris (`MAIL <path> :: <kind> :: <subject> :: from <pane>`), sehingga jendela konteks Orc tidak terbebani tumpukan teks terminal.
2. **Bebas Timer/Polling**: Menggantikan loop `sleep` atau polling manual dengan event *wake-up* instan melalui soket Herdr API (`herdr agent prompt`).
3. **Resolusi Dinamis Tanpa Cache**: Nomor pane (mis. `wG:p1`, `wG:p2C`), nama tab, dan nama workspace dapat berganti kapan saja saat sesi terminal di-restart. `orcmail` menyelesaikan identitas dan sasaran secara dinamis pada setiap pemanggilan tanpa menggunakan berkas cache statis.
4. **Protokol Anti-Piling & Pemulihan**: Pengiriman order (`orcmail order`) memverifikasi status agen sasaran (menolak menumpuk jika sibuk via exit 3) dan memiliki pemulihan otomatis via `esc` jika agen terhenti sebelum beralih ke status `working`.

---

## 2. Cara Pakai

### Prasyarat
1. **Herdr server aktif**: Daemon herdr sedang berjalan dan soket UNIX aktif di `$HERDR_SOCKET_PATH` atau `~/.config/herdr/herdr.sock`.
2. **Identitas pane**: Variabel lingkungan `HERDR_PANE_ID` terpasang di pane agen pekerja (dapat diverifikasi mandiri dengan `orc-notice --print done test`).
3. **Python 3**: Terpasang di sistem untuk menjalankan daemon pemantau `bin/herdr-watch`.
4. **Supervisor proses**: Pengawas proses (systemd user unit, runit, s6, OpenRC, supervisord, atau launchd) aktif untuk menjaga `herdr-watch` tetap hidup.

---

### Alur Kerja per Peran

#### A. Alur Agen Pekerja
1. **Bootstrap Wajib (Gerbang Masuk)**:
   Sebelum menjalankan tugas apa pun, agen wajib memverifikasi konektivitas dan identitasnya:
   ```bash
   bin/orcmail doctor
   ```
   - Bila keluaran berbunyi `ORCMAIL SIAP` (exit 0): Lanjutkan pekerjaan.
   - Bila keluaran berbunyi `ORCMAIL TIDAK SIAP: <alasan>` (exit 2): **WAJIB BERHENTI**. Laporkan kendala di terminal host manusia; dilarang melanjutkan tugas dalam kondisi kanal terputus.

2. **Eksekusi & Pantangan Scroll**:
   - Kerjakan instruksi sesuai penugasan dari Orc.
   - **DILARANG** menaruh hasil atau ringkasan tugas hanya pada scrollbuffer terminal pane. Scroll terminal terbatas dan data historis terpotong. Seluruh bukti dan laporan lengkap wajib disimpan ke dalam berkas.

3. **Pelaporan Hasil Tugas**:
   - **Laporan Panjang / Artefak Lengkap**:
     Simpan laporan ke berkas markdown, lalu kirim via `orcmail report`:
     ```bash
     bin/orcmail report "ORDER XX selesai: verifikasi lulus" --file /tmp/laporan.md
     ```
     Perintah ini menulis pesan ke `state/inbox/` dan mengirim notifikasi pointer satu baris ke Orc.
   - **Pemberitahuan Cepat / Status Singkat**:
     Bila laporan bersifat instan tanpa lampiran berkas besar, kirim langsung via `orc-notice`:
     ```bash
     orc-notice done "ORDER XX selesai: 3 file diubah, verifikasi hijau"
     ```
   - **Melapor Terblokir / Minta Keputusan**:
     Jika tertahan dependensi, izin, atau membutuhkan klarifikasi arsitektur:
     ```bash
     # Notifikasi satu baris cepat:
     orc-notice blocked "kredensial API eksternal belum diatur di lingkungan"

     # Atau permohonan keputusan terstruktur dengan naskah rinci:
     bin/orcmail ask "BLOCKED: konflik skema migrasi" --text "Butuh arahan terkait kolom status..."
     ```

#### B. Alur Orc (Koordinator Kampanye)
1. **Melihat Daftar Laporan Masuk**:
   ```bash
   bin/orcmail inbox
   ```
2. **Membaca Isi Pesan**:
   ```bash
   bin/orcmail read 20261129_152407-wG-p2C-order-selesai
   # atau menggunakan path berkas langsung:
   bin/orcmail read state/inbox/20261129_152407-wG-p2C-order-selesai.md
   ```
3. **Konfirmasi & Arsipkan Pesan**:
   Setelah laporan ditinjau dan dicatat, arsipkan pesan agar tidak menumpuk di inbox:
   ```bash
   bin/orcmail ack 20261129_152407-wG-p2C-order-selesai
   ```
   *(Pesan dipindahkan secara atomik dari `state/inbox/` ke `state/archive/`).*
4. **Mengirim Instruksi Tugas Baru (Order) ke Pekerja**:
   ```bash
   bin/orcmail order wG:p2C --file /tmp/order_lanjutan.md
   ```
   - Menerapkan protokol verifikasi status: menolak pengiriman (exit 3) jika agen sasaran sedang sibuk (`working`).
   - Memantau transisi agen ke status `working` hingga 5 detik, dengan pemulihan otomatis via injeksi `esc` bila terjadi antrean input prompt macet.
5. **Menjawab Dialog Izin (Blocked) pada Pekerja**:
   ```bash
   bin/orcmail deal <target-pane> <1-4>
   ```

---

### 5 Contoh Nyata Penggunaan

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

### Arti Prefiks Notifikasi & Stempel Waktu `@ HH:MM:SS`

Setiap notifikasi yang masuk ke pane Orc membawa prefiks terstandarisasi untuk memudahkan pemindaian visual:

| Prefiks | Pengirim Asal | Arti dan Tindakan yang Diperlukan |
|---|---|---|
| `MAIL` | `orcmail report` / `orcmail ask` | Ada berkas surat baru masuk di `state/inbox/`. Orc membaca berkas via `orcmail read <path>` lalu mengarsipkan via `orcmail ack`. |
| `DONE` | `orc-notice done` / `herdr-watch` | Agen pekerja telah menyelesaikan gilirannya. Orc memverifikasi hasil dan dapat memberikan order baru. |
| `BLOCKED` | `orc-notice blocked` / `herdr-watch` | Agen pekerja tertahan dialog approval/izin atau kendala teknis. Pada notice dari `herdr-watch`, disertakan kutipan perintah dan daftar opsi (`opts: 1=yes 2=yes-conv 3=yes-persist 4=no`). |
| `ASK` | `orc-notice ask` | Pertanyaan langsung dari agen pekerja yang membutuhkan respons keputusan dari Orc. |
| `IDLE` | `herdr-watch` | Agen pekerja beralih ke status santai (`idle`) setelah sebelumnya aktif bekerja (`working`). |

#### Mengapa Stempel Waktu `@ HH:MM:SS` Krusial?
Notifikasi ke Orc dikirimkan melalui injeksi ketikan (`herdr agent prompt`). Kelemahan mekanisme prompt adalah pesan mengantre di belakang aktivitas yang sedang berjalan di terminal Orc.
- **Pembeda Basi vs Segar**: Stempel waktu `@ HH:MM:SS` dicatat pada detik notifikasi diproduksi. Jika Orc menerima notifikasi `BLOCKED` bertanda 10 menit lalu, ada kemungkinan dialog tersebut sudah dijawab oleh operator atau sesi telah berpindah.
- **Verifikasi Sebelum Menekan**: Jika terdapat keraguan apakah notifikasi masih relevan, periksa status aktual agen terlebih dahulu sebelum mengeksekusi tindakan:
  ```bash
  herdr agent get <target-pane>
  ```

---

## 2b. Inisiasi Satu Perintah: `orcinit` & Scope per Project

Sebelumnya, menyiapkan satu pane menjadi Orc atau pekerja menuntut empat langkah
manual (start agen, beri nama, tahu workspace-nya, ingat direktori kotak surat).
`orcinit` menggantinya dengan satu perintah:

`orcinit` adalah perintah mandiri (`bin/orcinit`), bukan subperintah `orcmail`.
Kode bersama tinggal di `bin/lib/orc/` dan dipakai juga oleh `bin/orcmail`,
`bin/orc-notice`, dan `bin/herdr-watch` (semuanya Python).

```bash
# dari dalam pane Herdr mana pun
orcinit orc pi                 # pane ini jadi Orc untuk project di cwd-nya
orcinit agent codex            # pane ini jadi pekerja
orcinit agent claude --name reviewer --brief
orcinit agent pig              # shorthand wrapper pig-herdr (HERDR_AGENT=pi)
# catatan: `--bin "pig-herdr -c"` akan MELANJUTKAN sesi pig yang sama, bukan
# membuat agen baru; pakai `pig-herdr` polos untuk Orc/pekerja baru.
orcinit orc --bin pig-herdr --manifest pi     # wrapper lain, eksplisit
orcinit agent agy --name agyu -- --profile agyu   # argumen diteruskan ke agen
orcinit agent codex --name agent1 --worktree feat-x  # agen di worktree, scope tetap proyek
orcinit orc pi --dry-run       # cetak rencana, tidak mengubah apa pun
```

Scope adalah **slug nama folder project** (mis. `firesoc`), bukan ID workspace:
ID berganti tiap sesi, nama folder tidak. Workspace Herdr diberi label yang sama
saat dibuat, tetapi identitas sebenarnya tetap folder project — mengganti label
tidak memindahkan kotak surat.

| Peran | Nama agen default | Dengan `--name reviewer` |
|---|---|---|
| Orc | `orc-<scope>` | `orc-<scope>` |
| Pekerja | `agent-<scope>-<n>` | `reviewer-<scope>` |

Aturan yang ditegakkan:

- **satu Orc per scope** — menjalankan ulang di pane yang sama aman (exit 0),
  pane lain yang memegang peran ditolak (exit 3) kecuali `--takeover`
  (Orc lama di-rename `retired-orc-<scope>-<HHMMSS>`);
- **`--bind`** memakai workspace yang sudah ada dan menolak bila pane berada di
  workspace lain;
- **brief** selalu ditulis ke `state/brief/<scope>/brief-<peran>.md`; dengan
  `--brief` satu baris pointer (`BRIEF <path> :: baca dan ikuti`) dikirim ke agen.

### Kotak surat per scope

```
state/inbox/<scope>/*.md          state/board/active/<scope>/*.json
state/outbox/<scope>/*.md         state/board/archive/<scope>/*.json
state/archive/<scope>/*.md        state/brief/<scope>/*.md
```

Isi `state/` tetap di-ignore; yang ter-commit hanya kerangkanya:
`state/{inbox,outbox,archive,board,brief}/.gitkeep`.

### Alamat berbasis nama agen

`order`, `board set/show/done`, dan `deal` menerima **nama agen** (mis.
`agent1-firesoc`) selain pane id. Nama agen adalah identitas stabil: pekerja yang
restart di pane baru mempertahankan baris papannya. Berkas board disimpan sebagai
`state/board/active/<scope>/<agent>.json` dengan `pane_id` di dalam JSON, dan
`migrate-state` me-rename berkas lama yang masih berkunci pane id.

Contoh:

```bash
orcmail order agent1-firesoc --file order.md     # resolve nama -> pane
orcmail board set agent1-firesoc --text "ORDER 1: ..."
orcmail board done agent1-firesoc
orcmail deal agent1-firesoc 3                    # tombol ditekan di pane-nya
```

Pemakaian lama tetap jalan: tanpa `--scope`/`ORCMAIL_SCOPE` dan tanpa workspace
yang bisa di-resolve, semua perintah memakai layout datar lama. Saat scope aktif,
`inbox`/`read`/`ack` juga membaca berkas datar, jadi surat belum termigrasi tidak
pernah menghilang.

### Migrasi surat lama

```bash
orcmail migrate-state                # dry-run: cetak rencana MOVE
orcmail migrate-state --apply        # pindahkan
```

Scope tiap surat diambil dari `from_pane` (inbox/archive) atau `to` (outbox) →
workspace → label → slug, dengan fallback `legacy`. `cwd` sengaja **tidak**
dipakai: satu pane bisa menjalankan perintah di project lain.

## 2c. Orkestrasi: `orcflow`

`orcmail` memindahkan surat dan `orcinit` membuat peran; `orcflow` yang
menjalankan **workflow sampai selesai**: pilih bead siap → kirim order → tunggu
laporan → jalankan acceptance → tutup atau tanya Orc → lanjut. Ia tidak pernah
commit/push dan tidak menebak wewenang: semuanya dari policy per repo.

```bash
orcflow init --detect        # tulis .orcflow/policy.yaml (deteksi, tidak menimpa)
orcflow plan --scope kalender        # validasi workflow sebelum agen dibangunkan
orcflow next                         # SATU direktif untuk agen (jangan menebak)
orcflow run --scope kalender         # loop sampai semua bead CLOSED + verify hijau
orcflow status --audit               # ringkasan + close tanpa record acceptance
orcflow approve inti --by djs --note "storage oke"
orcflow doctor                       # ORCFLOW SIAP / ORCFLOW TIDAK SIAP: <alasan>
```

Berkas yang dibaca:

- `.orcflow/policy.yaml` (committed): tracker, vcs, wewenang close/commit/push,
gerbang, budget, placement. Tanpa berkas ini: **deny-all**.
- `.orcflow/local.yaml` (gitignored): hanya `placement/wait/log/paths`; tidak bisa
menaikkan wewenang.
- `workflow/<scope>.yaml`: fase, bead, order template, acceptance, size.
- `.orcflow/run-<scope>.json`: attempt, deadline, pemegang, approval.
- `.agents/mailbox/<jenis>/<scope>/`: surat (inbox/outbox/archive/brief). Default
  `paths.mailbox`; **bukan** `state/*` milik repo bridge.

Untuk peran dispatcher terbatas, `orcflow run --once` mengirim satu transisi lalu
keluar; `--timeout N` membatasi satu kali tunggu.

Prinsip yang ditegakkan tes: `plan` menolak bead ganda, siklus, acceptance/order
hilang, kunci asing, bead tak dikenal tracker; `run` memakai dua jam (stall
berbasis sidik jari git + budget absolut) sehingga bead yang salah potong
kembali ke Orc untuk dipecah, bukan di-retry; `resume` merekonsiliasi tracker,
inbox, dan liveness lewat id bead; `orcinit` menulis blok kontrak di `AGENTS.md`
dan brief yang dimulai dengan `orcflow doctor && orcmail doctor`.

## 3. Papan Order (`orcmail board`)

Papan order adalah fitur pencatatan lokal untuk melacak order aktif di setiap pane tanpa membutuhkan daemon tambahan.

> [!NOTE]
> **Pencatatan Murni (Passive Tracking)**:
> `orcmail board` hanya bertindak sebagai pencatat status lokal di `state/board/`. Subperintah ini **belum mengirim apa pun sendiri** (tidak memicu notifikasi atau injeksi tombol).

### Perintah Papan Order

```bash
# 1. Tampilkan daftar seluruh order yang sedang berjalan beserta durasi umurnya:
bin/orcmail board ls

# 2. Catat penugasan baru untuk sebuah pane:
bin/orcmail board set wG:p2K "ORDER AW: gabungkan README dan verifikasi"

# 3. Timpa paksa order yang sudah ada di sebuah pane:
bin/orcmail board set wG:p2K "ORDER AX: tugas revisi" --force

# 4. Lihat rincian berkas JSON order aktif pada pane tertentu:
bin/orcmail board show wG:p2K

# 5. Tandai order selesai dan pindahkan berkasnya ke arsip:
bin/orcmail board done wG:p2K
```

### Dua Papan, Dua Pertanyaan

Papan order menjawab **"pekerjaan apa yang tertunda di pane itu"**. Ia tidak tahu pane mana yang menganggur, karena `idle` bukan kejadian yang dicatat papan — watcher hanya mengabarkan transisi `working → idle`, sehingga pane yang diam sejak awal tidak pernah muncul di sana.

Untuk pertanyaan **"pane mana yang kosong sekarang"**, gunakan papan ketersediaan:

```bash
bin/orcmail idle
```
```
PANE         AGENT      STATUS       ORDER
----         -----      ------       -----
wG:p2C       agy        idle
wG:p2K       agy        idle         ORDER BA: verifikasi penuh
wG:p2D       agy        working      HOB-2: orcmail idle
```

- Urutan baris: `idle` dulu, lalu `working`, lalu `blocked`, sisanya. Pane bebas tampil paling atas karena itu yang dicari saat hendak memberi order.
- Pane tanpa order tetap tampil — itu justru inti perintah ini; papan order tidak bisa menampilkannya.
- `board ls` juga punya kolom STATUS, tetapi hanya untuk order yang tercatat. Pane yang tidak dikenal helper ditandai `-`, **bukan** `idle`: "tidak tahu" dan "kosong" adalah dua jawaban berbeda, dan papan inilah yang dipakai sebelum mengirim order.
- Bila herdr tidak terjangkau, keduanya berbeda sikap dengan sengaja: `idle` keluar dengan exit 2, sedangkan `board ls` tetap tampil dengan STATUS `-` plus satu peringatan di stderr. Papan ketersediaan tanpa data adalah kebohongan; papan order tanpa status masih berguna.

---

## 4. Outbound: Menjawab Blocked (`orcmail deal`)

Ketika sebuah agen di pane terhenti oleh dialog izin interaktif (misalnya konfirmasi eksekusi perintah terminal berbahaya / di luar sandbox), daemon `herdr-watch` otomatis mendeteksi status `blocked` dari API Herdr dan mengirim notifikasi satu baris ke Orc:
```
BLOCKED wG:p2K (agy) @ 22:45:10 :: podman rm -f p3-c4 ... | opts: 1=yes 2=yes-conv 3=yes-persist 4=no
```

Orc dapat langsung menjawab dialog izin dari pane-nya sendiri tanpa perlu berpindah konteks terminal:

```bash
# Jawab dialog di pane wG:p2K dengan opsi 1 (yes once)
bin/orcmail deal wG:p2K 1

# Jawab dialog di pane wG:p2K dengan opsi 3 (yes-persist)
bin/orcmail deal wG:p2K 3
```

### Mekanisme & Perlindungan Status (Status Guard)
1. **Pemeriksaan Status Awal**: `deal` memeriksa status pane sasaran via Herdr API (`agent_status`) **sebelum** mengirim tombol. Jika status pane bukan `blocked` (misalnya dialog sudah dijawab atau giliran sudah selesai), `deal` **menolak menekan** dan keluar dengan **exit code 2** untuk mencegah salah ketik ke proses aktif:
   ```
   orcmail deal: ditolak: pane '<pane>' tidak sedang berstatus blocked (status saat ini: 'working')
   ```
2. **Injeksi Tombol**: Mengirim tombol opsi (`1`..`4`) diikuti tombol `enter` via API Herdr (`herdr agent send-keys <pane> <choice> enter`).
3. **Konfirmasi Transisi 5 Detik**: Memantau status agen selama hingga 5 detik:
   - Jika status beralih meninggalkan `blocked` -> Sukses (**exit 0**):
     `DEAL berhasil: pane '<pane>' menerima pilihan '<pilihan>' dan keluar dari status blocked (status baru: 'working').`
   - Jika pane tetap tertahan `blocked` setelah 5 detik -> Gagal (**exit 4**):
     `DEAL gagal: pane '<pane>' masih berstatus blocked setelah 5 detik.`
4. **Batasan Mutlak**: Hanya bekerja pada dialog izin interaktif yang sedang menunggu input tombol angka. Dilarang digunakan pada pane yang sedang aktif berjalan.

---

### Layout kode

Seluruh logika ada di `bin/lib/orc/` (Python): `herdr.py` (klien CLI + socket,
satu-satunya tempat path biner/socket ditentukan), `scope.py`, `state.py`,
`mail.py`, `order.py`, `board.py`, `doctor.py`, `init.py`, `notice.py`.
`bin/orcmail`, `bin/orcinit`, `bin/orc-notice`, dan `bin/herdr-watch` adalah
titik masuk tipis ke paket itu. Shell hanya dipakai `bin/install.sh` dan harness
tes TAP.

## 5. Instalasi & Manajemen Siklus Hidup

### Urutan Instalasi Terpadu via Makefile

`Makefile` menyediakan 8 target resmi untuk orkestrasi kanal:

```bash
# 1. Kloning repositori
git clone <url-repo-bridge> ~/project/herdr-orc-bridge
cd ~/project/herdr-orc-bridge

# 2. Tampilkan bantuan seluruh target yang tersedia
make help

# 3. Periksa kesiapan lingkungan (herdr, python3, soket, protokol API 22)
make check

# 4. Pratinjau rencana pemasangan tanpa mengubah sistem (dry-run)
make install-dry-run

# 5. Pasang symlink biner dan aktifkan unit systemd user
make install

# 6. Beri nama stabil pada pane koordinator Orc
herdr agent rename <pane-orc> orc

# 7. Validasi kesiapan akhir kanal (orcmail doctor + selftest notifikasi)
make doctor

# 8. Pantau status unit systemd, proses watcher, dan 15 baris log terakhir
make status

# 9. Jalankan seluruh suite pengujian TAP (herdr-watch-test & orcmail-test)
make test

# 10. Hapus symlink instalasi (opsional: tambahkan CONFIRM=1 untuk mematikan service)
make uninstall
```

---

### Sifat Pemasangan: Symlink, Bukan Salinan
1. **Single Source of Truth**: Berkas di repositori adalah satu-satunya sumber kebenaran. Pemasangan menggunakan symlink (`ln -sfn`) ke `~/.local/bin/` dan direktori unit systemd user (`~/.config/systemd/user/`). Pembaruan kode melalui git langsung aktif tanpa perlu menyalin ulang berkas biner.
2. **Proteksi File Asing (Exit Code 3) & Pencadangan Otomatis**:
   - Jika berkas tujuan di `~/.local/bin/` sudah ada dan **bukan** symlink yang mengarah ke repositori ini, pemasangan menolak menimpa dan keluar dengan kode keluar 3.
   - Bila operator menyertakan argumen `--force` pada skrip installer (`bin/install.sh --force`), skrip secara otomatis **mencadangkan (backup) berkas asing** ke `<berkas>.bak-<timestamp>` sebelum membuat symlink baru.

```bash
# Jalankan installer langsung secara mandiri:
./bin/install.sh --dry-run   # Simulasi rencana pemasangan
./bin/install.sh             # Pasang symlink
./bin/install.sh --force     # Backup berkas asing ke *.bak-<timestamp> lalu pasang symlink
```

---

### Tabel Pemecahan Masalah (Troubleshooting) Mesin Baru

| Masalah | Gejala Klinis | Penyebab Utama | Solusi Operasional |
|---|---|---|---|
| **Herdr belum berjalan** | `herdr pane list failed; is herdr reachable?` atau `connection refused` | Server herdr belum dijalankan pada mesin baru. | Jalankan `herdr` di latar belakang atau aktifkan service herdr di host. |
| **Path soket berbeda** | `orcmail doctor` gagal menemukan `/home/.../.config/herdr/herdr.sock` | Soket herdr berada di direktori non-standar atau mode kustom. | Definisikan variabel lingkungan secara eksplisit: `export HERDR_SOCKET_PATH=/path/ke/herdr.sock`. |
| **`~/.local/bin` belum di PATH** | `bash: orcmail: command not found` | Shell belum memuat direktori instalasi binary user. | Tambahkan `export PATH="$HOME/.local/bin:$PATH"` ke `~/.bashrc` atau `~/.profile`, lalu muat ulang (`source ~/.bashrc`). |
| **Tanpa sesi login (Linger)** | Unit pengawas mati saat koneksi SSH ditutup / logout | Systemd mematikan proses user saat logout jika linger non-aktif. | Aktifkan persistensi user: `loginctl enable-linger $USER` (membutuhkan privilege host atau hubungi admin). |
| **Protokol API Herdr berbeda** | Peringatan skema atau kegagalan parsing event status | Versi biner `herdr` menggunakan versi protokol API berbeda. | Periksa `herdr api schema`. Kanal ini diverifikasi pada protokol API versi 22. Perbarui `herdr` jika protokol berbeda. |

---

## 6. Supervisor Alternatif (Menjalankan `herdr-watch` Tanpa Systemd)

Proses pemantau `bin/herdr-watch` wajib berjalan terus-menerus. Jika sistem target tidak menggunakan `systemd --user`, berikut adalah panduan konfigurasi supervisor alternatif.

> [!IMPORTANT]
> **Prinsip Universal Seluruh Supervisor**:
> 1. Gunakan perintah `exec` agar sinyal terminasi UNIX (SIGTERM/SIGINT) langsung diterima oleh runtime Python, bukan tertahan di wrapper shell.
> 2. Tetapkan `PATH` secara eksplisit (`PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin"`).
> 3. Tetapkan `HERDR_SOCKET_PATH` secara eksplisit.
> 4. Alihkan stdout/stderr (`exec 2>&1`) ke pencatat log berkas berstempel waktu.
> 5. Jamin mekanisme restart otomatis aktif (`Restart=always`).

---

> **Portabilitas contoh di bawah**: tidak ada path yang di-hardcode ke satu mesin. Skrip shell (`runit`, fallback) memakai `$HOME` dan `${XDG_CONFIG_HOME:-$HOME/.config}` karena keduanya betul-betul diekspansi. Berkas konfigurasi non-shell (`s6` execlineb, `launchd` plist) memakai placeholder `<HOME>` dan `<REPO>` — ganti secara literal, karena format itu tidak mengekspansi variabel. `supervisord` memakai ekspansi miliknya sendiri (`%(ENV_HOME)s`).

---

### A. runit (Prioritas Utama — Rekomendasi Void Linux / Alpine)

Runit adalah init/supervisor berbasis direktori yang ringan, deterministik, dan secara alami me-restart proses yang mati tanpa konfigurasi tambahan (setara `Restart=always`).

#### 1. Skrip Layanan (`/etc/sv/herdr-watch/run`)
Buat berkas `/etc/sv/herdr-watch/run` dan jadikan executable (`chmod +x`):
```sh
#!/bin/sh
exec 2>&1
REPO="${HERDR_WATCH_REPO:-$HOME/project/herdr-orc-bridge}"
export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin"
export HERDR_SOCKET_PATH="${HERDR_SOCKET_PATH:-${XDG_CONFIG_HOME:-$HOME/.config}/herdr/herdr.sock}"
export PYTHONUNBUFFERED=1
exec python3 "$REPO/bin/herdr-watch" --notify blocked,done,idle
```

#### 2. Skrip Pencatat Log (`/etc/sv/herdr-watch/log/run`)
Buat berkas `/etc/sv/herdr-watch/log/run` dan jadikan executable (`chmod +x`):
```sh
#!/bin/sh
exec svlogd -tt /var/log/herdr-watch
```
*(Catatan: Opsi `-tt` pada `svlogd` menyematkan stempel waktu ISO 8601 UTC pada setiap baris log, esensial untuk membedakan notifikasi baru dari antrean lama).*

#### 3. Mengaktifkan & Mengendalikan Layanan
```bash
# Buat direktori log
mkdir -p /var/log/herdr-watch

# Aktifkan layanan via symlink ke direktori service runit:
# Pada Void Linux / Alpine:
ln -s /etc/sv/herdr-watch /var/service/herdr-watch
# Pada runit Debian/klasik:
# ln -s /etc/sv/herdr-watch /etc/service/herdr-watch

# Perintah kontrol sv:
sv status herdr-watch      # Periksa status proses dan durasi hidup
sv up herdr-watch          # Nyalakan layanan
sv restart herdr-watch     # Muat ulang / restart layanan
sv down herdr-watch        # Hentikan layanan
```

#### 4. Membaca Log Runit
Karena runit tidak menggunakan `journald`, log dibaca langsung dari berkas aktif `current`:
```bash
# Baca 10 baris log terakhir:
tail -n 10 /var/log/herdr-watch/current

# Pantau log secara langsung (live follow):
tail -f /var/log/herdr-watch/current
```

#### 5. Varian Runit Tingkat Pengguna (User-Level Runit Tanpa Root)
Bila Anda tidak memiliki hak akses root:
1. Buat direktori layanan di home: `mkdir -p ~/service/herdr-watch ~/log/herdr-watch`.
2. Simpan skrip `run` di `~/service/herdr-watch/run` dan sesuaikan path log ke `~/log/herdr-watch`.
3. Jalankan pemantau runit user:
   ```bash
   runsvdir -P ~/service &
   ```
   *Catatan Portabilitas*: Menjalankan `runsvdir -P ~/service` dari sesi user memerlukan runner yang tetap hidup (misalnya via sesi tmux permanen atau daemon host), yang fungsinya setara dengan `loginctl enable-linger` di systemd.

---

### B. s6 / s6-rc
Supervisor modern dengan arsitektur fail-safe:
1. Buat direktori layanan `/service/herdr-watch/` berisi skrip `run`:
   ```sh
   #!/bin/execlineb -P
   fdmove -c 2 1
   export PATH "<HOME>/.local/bin:/usr/local/bin:/usr/bin:/bin"
   export HERDR_SOCKET_PATH "<HOME>/.config/herdr/herdr.sock"
   export PYTHONUNBUFFERED "1"
   python3 <REPO>/bin/herdr-watch --notify blocked,done,idle
   ```
2. Buat skrip `finish` opsional untuk menangani pembersihan.
3. Kendalikan via perintah:
   ```bash
   s6-svc -u /service/herdr-watch       # Start / ensure up
   s6-svc -d /service/herdr-watch       # Stop
   s6-svc -r /service/herdr-watch       # Restart
   s6-svstat /service/herdr-watch       # Status
   ```

---

### C. OpenRC (Alpine / Gentoo)
Buat berkas layanan di `/etc/init.d/herdr-watch` (`chmod +x`):
```sh
#!/sbin/openrc-run
description="herdr-watch agent status watcher"
command="/usr/bin/python3"
command_args="${HERDR_WATCH_REPO:-/opt/herdr-orc-bridge}/bin/herdr-watch --notify blocked,done,idle"
command_user="<USER>"
command_background="true"
pidfile="/run/herdr-watch.pid"
output_log="/var/log/herdr-watch.log"
error_log="/var/log/herdr-watch.log"
supervisor="supervise-daemon"

depend() {
    need localmount
}
```
Aktifkan dan kendalikan:
```bash
rc-update add herdr-watch default
rc-service herdr-watch start
rc-service herdr-watch status
rc-service herdr-watch restart
rc-service herdr-watch stop
tail -n 10 /var/log/herdr-watch.log
```

---

### D. supervisord (Python Supervisor)
Tambahkan blok program ke `/etc/supervisor/conf.d/herdr-watch.conf`:
```ini
[program:herdr-watch]
command=python3 %(ENV_HOME)s/project/herdr-orc-bridge/bin/herdr-watch --notify blocked,done,idle
directory=%(ENV_HOME)s/project/herdr-orc-bridge
user=%(ENV_USER)s
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/supervisor/herdr-watch.log
stdout_logfile_maxbytes=10MB
stdout_logfile_backups=5
environment=PATH="%(ENV_HOME)s/.local/bin:/usr/local/bin:/usr/bin:%(ENV_PATH)s",HERDR_SOCKET_PATH="%(ENV_HOME)s/.config/herdr/herdr.sock",PYTHONUNBUFFERED="1"
```
Muat ulang dan kendalikan:
```bash
supervisorctl reread
supervisorctl update
supervisorctl status herdr-watch
supervisorctl restart herdr-watch
tail -n 10 /var/log/supervisor/herdr-watch.log
```

---

### E. launchd (macOS)
Buat berkas properti di `~/Library/LaunchAgents/dev.herdr.watch.plist`:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>dev.herdr.watch</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/python3</string>
        <string><HOME>/project/herdr-orc-bridge/bin/herdr-watch</string>
        <string>--notify</string>
        <string>blocked,done,idle</string>
    </array>
    <key>KeepAlive</key>
    <true/>
    <key>RunAtLoad</key>
    <true/>
    <key>StandardOutPath</key>
    <string><HOME>/Library/Logs/herdr-watch.log</string>
    <key>StandardErrorPath</key>
    <string><HOME>/Library/Logs/herdr-watch.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string><HOME>/.local/bin:/usr/local/bin:/usr/bin:/bin</string>
        <key>HERDR_SOCKET_PATH</key>
        <string><HOME>/.config/herdr/herdr.sock</string>
        <key>PYTHONUNBUFFERED</key>
        <string>1</string>
    </dict>
</dict>
</plist>
```
Aktifkan dan kendalikan:
```bash
launchctl load -w ~/Library/LaunchAgents/dev.herdr.watch.plist
launchctl list | grep herdr.watch
tail -n 10 ~/Library/Logs/herdr-watch.log
launchctl unload -w ~/Library/LaunchAgents/dev.herdr.watch.plist
```

---

### F. Tanpa Supervisor (Fallback Sesi Sementara / Debugging)

> [!CAUTION]
> Menjalankan tanpa supervisor **TIDAK AKAN** bertahan melintasi reboot sistem dan **TIDAK AKAN** direstart otomatis jika terjadi crash atau jika soket terputus. Pola ini hanya diizinkan untuk sesi pengujian darurat sementara.

```bash
setsid nohup python3 "$HOME/project/herdr-orc-bridge/bin/herdr-watch" --notify blocked,done,idle >> /tmp/herdr-watch.log 2>&1 &
echo "Watcher berjalan pada PID: $!"
tail -f /tmp/herdr-watch.log
```

---

### Tabel Perbandingan Supervisor

| Supervisor | Cara Mengaktifkan | Cara Melihat Log | Restart Otomatis | Hidup Tanpa Sesi Login |
|---|---|---|---|---|
| **systemd --user** | `systemctl --user enable herdr-watch` | `journalctl --user -u herdr-watch -f` | Ya (`Restart=always`) | Ya (`loginctl enable-linger`) |
| **runit** | `ln -s /etc/sv/herdr-watch /var/service/` | `tail -f /var/log/herdr-watch/current` | Ya (bawaan) | Ya (level sistem) / Perlu `runsvdir -P` |
| **s6** | `s6-svc -u /service/herdr-watch` | `s6-log` / berkas log terarah | Ya (bawaan) | Ya |
| **OpenRC** | `rc-service herdr-watch start` | `tail -f /var/log/herdr-watch.log` | Ya (`supervise-daemon`) | Ya |
| **supervisord**| `supervisorctl update` | `supervisorctl tail -f herdr-watch` | Ya (`autorestart=true`) | Ya (jika daemon sistem) |
| **launchd** | `launchctl load -w <plist>` | `tail -f ~/Library/Logs/herdr-watch.log` | Ya (`KeepAlive=true`) | Ya (jika LaunchDaemon root) |
| **Tanpa Supervisor** | `setsid nohup ... &` | `tail -f /tmp/herdr-watch.log` | **TIDAK** | **TIDAK** (mati saat shell kill) |

---

## 7. Batasan Keamanan & Operasional

1. **Bukan Kanal Kredensial / Data Rahasia**:
   Kanal ini dirancang khusus untuk koordinasi alur kerja, pengiriman perintah, dan pelaporan status kemajuan. **Dilarang keras** menuliskan kunci privat SSH, token API produksi, sertifikat privat, atau kata sandi ke dalam subjek maupun berkas laporan `orcmail`. Gunakan referensi placeholder atau secret store tersendiri.
2. **Tanpa Cache Identitas (Stateless Resolution)**:
   Tidak ada berkas cache yang memetakan nomor pane, nama tab, atau ID workspace secara statis. Seluruh target (baik Orc maupun pekerja) diselesaikan secara dinamis pada setiap pemanggilan (`on-demand resolution`). Hal ini menjaga kekebalan mutlak terhadap restart sesi terminal di mana ID pane fisik dapat berubah.
3. **Bebas Timer & Polling Manual**:
   Komunikasi dan sinkronisasi berorientasi event. Agen dilarang menjalankan loop polling berbasis `sleep` untuk menanti instruksi; agen harus mengakhiri gilirannya (*turn*) dan membiarkan Herdr serta Orc yang membangunkannya kembali.

---

## 8. Arsitektur Kotak Surat

```
state/
├── inbox/      # Laporan (report) & permohonan keputusan (ask) dari pane ke Orc
├── outbox/     # Perintah tugas (order) dari Orc ke pane pekerja
├── archive/    # Berkas yang sudah dikonfirmasi (ack)
└── board/      # Papan pencatatan order per pane (hanya mencatat, tanpa kirim sendiri)
    ├── active/ # Order aktif per pane (<pane>.json)
    └── archive/# Riwayat order yang telah selesai
```

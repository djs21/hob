# DOX Framework — herdr-orc-bridge Protocol Contract

Dokumen ini adalah kontrak kerja yang **WAJIB** dibaca dan dipatuhi oleh seluruh agen AI di setiap pane Herdr sebelum memulai tugas apa pun.

## 1. Identitas & Peran Orc

- **Siapa Orc**: Orc adalah koordinator kampanye, reviewer arsitektur, dan satu-satunya pemegang wewenang lifecycle (keputusan arsitektur, penutupan sbeads/task, serta `git commit` dan `git push`).
- **Target Herdr**: Orc memiliki nama stabil `orc` di Herdr (`herdr agent get orc`, jenis agen `pi`). Nomor pane fisik (seperti `wG:p1`) dan nama workspace bersifat **sementara** dan dapat berubah antar sesi.
- **Larangan Hardcode & Cache**: Dilarang meng-hardcode pane ID Orc atau menyimpan hasil resolusi ke file cache. Seluruh komunikasi wajib menggunakan `bin/orcmail` agar resolusi dilakukan secara dinamis pada setiap pemanggilan.

## 2. Aturan Bootstrap Wajib (Tindakan Pertama)

Tindakan **PERTAMA** yang wajib dieksekusi oleh setiap agen pada setiap order adalah menjalankan:

```bash
# Jalankan dari root repo (lokasi clone Anda):
bin/orcmail doctor
```

- **Vonis Kesiapan**: Perintah ini (atau `make doctor`) mengeluarkan baris vonis tunggal yang stabil: `ORCMAIL SIAP` (exit code 0) atau `ORCMAIL TIDAK SIAP: <alasan>` (exit code 2).
- **Gerbang Eksekusi**: `orcmail doctor` adalah pembuktian identitas dan konektivitas, bukan formalitas.
- **Wajib Berhenti**: Jika vonis adalah `ORCMAIL TIDAK SIAP`, agen **WAJIB SEGERA BERHENTI** dan melaporkan kegagalan di pane terminal manusia. Agen dilarang melanjutkan pekerjaan dalam keadaan tidak terhubung ke Orc.

## 3. Disiplin Pelaporan & Kotak Surat (File-Based Mailbox)

- **Kapan Wajib Lapor**:
  1. Setiap kali suatu order / instruksi selesai dikerjakan (`orcmail report`).
  2. Setiap kali agen terblokir / membutuhkan keputusan arah desain (`orcmail ask`).
  3. Setiap kali menemukan anomali, regresi, atau risiko adversarial (`orcmail ask` atau `orcmail report`).
- **Larangan Menaruh Hasil Hanya di Scroll**: Dilarang hanya mencetak ringkasan panjang di stdout terminal pane. Buffer scroll terminal terbatas dan terbukti memotong data penting. Semua laporan lengkap wajib ditulis ke file atau dikirim via `orcmail report`.
- **Notifikasi Pointer Saja (Lightweight Notification)**:
  - Notifikasi ke Orc dikirim otomatis oleh `orcmail` dalam format satu baris:
    `MAIL <path-absolut> :: report :: <subjek> :: from <pane>`
  - Dilarang menyalin (*copy-paste*) isi laporan ke pesan notifikasi atau ke prompt Herdr. Isi laporan dibaca oleh Orc langsung dari file pointer.
- **Subjek yang Terpindai (Scannable Subject)**:
  Gunakan format subjek yang jelas dan padat, contoh:
  - `ORDER AC selesai: 3 file, verifikasi hijau`
  - `BLOCKED: butuh token gateway untuk webhook bridge`
  - `RISIKO: false positive terdeteksi pada preflight check`

## 4. Disiplin Eksekusi & Batasan Wewenang

- **Dilarang Menggunakan Timer / Sleep**: Dilarang menggunakan loop polling `sleep` untuk menunggu balasan Orc atau agen lain. Agen harus mengakhiri giliran (*turn*) setelah lapor, dan akan dibangunkan oleh Herdr ketika ada giliran baru.
- **Dilarang Menumpuk Pesan (Anti-Piling Protocol)**: Pengiriman perintah antar-pane menerapkan protokol verifikasi status. Jangan menumpuk pesan saat agen sasaran sedang tidak idle.
- **Batas Wewenang Mutlak Orc**:
  - Agen di pane **DILARANG** menutup bead atau tugas sbeads (`sbeads close`).
  - Agen di pane **DILARANG** melakukan `git commit` atau `git push`.
  - Wewenang commit, push, dan penyelesaian tugas hanya dimiliki oleh Orc setelah verifikasi menyeluruh.
- **Bit eksekusi tidak selamat dari editan alat**: mengedit skrip lewat alat patch dapat menulis ulang berkas dan menghilangkan mode `+x`. Setelah setiap editan pada `bin/*` atau `test/*`, jalankan `chmod +x` lalu buktikan dengan `git diff --summary` bahwa tidak ada `mode change 100755 => 100644`. Commit yang membawa mode change itu mematikan `make test` untuk semua orang, dan gejalanya `Permission denied`, bukan kegagalan logika.
- **Gerbang tidak boleh dirangkai dengan `;`**: `make test ; git commit` tetap commit saat tes gagal. Rangkai dengan `&&` atau pisahkan gerbang sebagai langkah yang menghentikan alur. Kejadian nyata: commit `9fae742` membawa `mode change 100755 => 100644` pada `test/herdr-watch-test`; gerbangnya sudah dijalankan, hasilnya dibuang, dan tree-nya rusak sampai diperbaiki di commit berikutnya.

## 5. Permission Dialogs (Mengurangi Kebisingan Dialog Izin)

- **Opsi Persist (3) Wajib**: Setiap agen yang menemui dialog izin untuk perintah yang berulang dalam satu order **WAJIB** memilih opsi persist (`3`) untuk prefiks perintah yang sempit, **BUKAN** mengulang opsi `1` (yes once) berkali-kali yang membanjiri Orc dengan notifikasi `BLOCKED`.
- **Penggabungan Eksekusi**: Agen **WAJIB** menggabungkan percobaan sejenis ke dalam satu skrip atau beberapa perintah berurutan dalam satu panggilan terminal guna meminimalkan jumlah dialog izin.
  - *Contoh konkret sesi ini*: pembuatan container pengujian berulang (`podman run --privileged` seri `p3-cN`) atau eksekusi pengujian beruntun (`podman exec tester test.sh`).
- **Agen Blocked Tidak Perlu Lapor Manual**:
  - Bila agen terhenti di dialog izin (*blocked*), agen **TIDAK PERLU MELAPOR** via `orcmail` atau `orc-notice`. Daemon `herdr-watch` secara otomatis menangkap status `blocked` dari Herdr API (`agent.get`), mengekstrak perintah beserta opsi `1..4`, dan memberitahu Orc.
  - Orc dapat langsung menjawab dialog izin tersebut menggunakan `orcmail deal <pane> <1|2|3|4>`. Status agen diverifikasi ulang oleh `deal` sebelum menekan tombol guna mencegah balapan status (exit 2 jika bukan blocked).
- **Pelaporan Selesai / Keputusan**: Gunakan `orc-notice done "<subjek>"` saat tugas selesai, atau `orc-notice ask "<subjek>"` bila butuh keputusan desain sebelum melanjutkan.

## 6. Ringkasan Perintah Penting

```bash
# Periksa kesiapan sebelum mulai kerja (WAJIB, via biner atau make)
bin/orcmail doctor
make doctor

# Cek identitas diri sendiri
bin/orcmail whoami

# Kirim laporan selesai
bin/orcmail report "ORDER XX selesai: verifikasi lulus" --file laporan.md

# Minta keputusan saat terblokir
bin/orcmail ask "BLOCKED: butuh konfirmasi skema" --text "Rincian masalah..."

# Periksa inbox yang belum di-ack
bin/orcmail inbox

# Pantau papan order aktif (pencatatan lokal, tanpa kirim sendiri)
bin/orcmail board ls

# Lihat pane mana yang kosong sekarang (ketersediaan, bukan pekerjaan)
bin/orcmail idle

# Inisiasi pane sebagai Orc/pekerja untuk satu project (scope = folder project)
bin/orcinit orc pi
bin/orcinit agent codex --name reviewer --brief
bin/orcinit agent pig                          # wrapper pig-herdr (HERDR_AGENT=pi)
bin/orcinit agent codex --name agent1 --worktree feat-x   # scope tetap proyek

# Orkestrasi workflow (policy per repo; tanpa policy = deny-all)
bin/orcflow init --detect                # tulis .orcflow/policy.yaml dari fakta repo
bin/orcflow plan --scope <scope>         # validasi workflow sebelum agen dibangunkan
bin/orcflow next                         # SATU direktif untuk agen; worker: --as worker
bin/orcflow run --scope <scope>          # jalankan sampai semua bead CLOSED + verify hijau
bin/orcflow status --audit               # ringkasan + close tanpa record acceptance
bin/orcflow approve <fase> --by <nama>   # gerbang fase, append-only
bin/orcflow doctor                       # ORCFLOW SIAP / ORCFLOW TIDAK SIAP: <alasan>
bin/orcinit orc pi firesoc --dry-run

# Alamat berbasis nama agen (pane id tetap alias)
bin/orcmail order agent1-firesoc --file order.md
bin/orcmail board set agent1-firesoc --text "ORDER 1: ..."

# Pilih kotak surat satu project (opsional; tanpa ini layout datar lama dipakai)
bin/orcmail inbox --scope firesoc

# Migrasi surat lama ke state/<jenis>/<scope>/ (dry-run default)
bin/orcmail migrate-state
bin/orcmail migrate-state --apply

# Jalankan pengujian penuh (TAP)
make test

# Pantau status service dan proses watcher
make status
```

## 7. Task Tracking dengan sbeads

Repositori ini memakai sbeads sebagai papan kerja lokal. Papan adalah `.sbeads/sbeads.db` (lokal, tidak di-commit); `.sbeads/issues.jsonl` (hasil `sbeads export`) yang di-commit karena bentuknya bisa di-merge.

- **Klaim sebelum kerja**: `sbeads claim <id> --agent <nama-pane>`; `sbeads unclaim <id>` bila berhenti atau terblokir.
- **Lihat kerja yang siap**: `sbeads ready`. Detail satu bead: `sbeads show <id>`.
- **Tutup bead hanya Orc** (`sbeads close <id>`) setelah tes lulus — sejalan dengan batas wewenang di §4.
- **Jangan menyentuh berkas SQLite** `.sbeads/*.db` secara langsung. Semua mutasi lewat subcommand sbeads.
- **Bead wajib punya kriteria penerimaan yang bisa gagal**, plus bukti `file:line`. Bead tanpa tes atau tanpa anchor bukan bead, itu catatan.
- **Ekspor setelah mutasi**: `sbeads export` supaya `issues.jsonl` ikut berubah dalam commit yang sama.
- **Remote**: `origin` = `git@hob.github.com:djs21/hob.git`, branch `master` melacaknya. Sebelum remote ini ada, sepuluh commit hanya hidup di satu disk dan setiap laporan yang menyebut "pushed" salah.

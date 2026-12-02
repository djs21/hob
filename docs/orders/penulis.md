BEAD: docs-agent

PERAN: penulis — dokumentasi teknis di docs/, pembaca target = AI agent.
REPO: /home/djs/project/herdr-orc-bridge (hanya docs/**; jangan ubah kode).

BACA DULU, berurutan:
1. AGENTS.md (kontrak protokol kerja)
2. docs/plans/2026-12-02-docs-agent.md  <-- rencana lengkap, patuhi
3. /home/djs/project/firepro/docs/firepro.1.md dan firepro-conf.5.md  <-- CONTOH GAYA
   (man-page padat: tabel direktif, default, sumber, verifikasi). Jangan menyalin isinya.

KERJAKAN P1-P3 dari rencana:
- P1 audit klaim: untuk tiap perilaku yang akan didokumentasikan, cari file:line di
  bin/, bin/lib/orc/, test/, Makefile. Simpan /tmp/penulis-claims.md. Tanpa rujukan = jangan tulis.
- P2 tulis 11 dokumen: docs/README.md, architecture, protocol, state-layout,
  scope-and-addressing, policy-schema, adapters, engine, testing, troubleshooting, commands.
  Urutan baku tiap doc: Purpose -> Contract/Invariants -> tabel (nama, default, interaksi)
  -> contoh minimal -> contoh lengkap -> failure modes -> verification -> Source file:line -> Related.
  Angka (jumlah tes, exit code, default) WAJIB dari kode/tes, bukan ingatan.
  Verifikasi WAJIB perintah nyata (make test, bin/orcflow-test, orcmail doctor, orcflow doctor).
- P3 docs/README.md jadi indeks per tugas (menambah adapter, mengubah policy,
  menambah subperintah) + tautan silang. Tambah satu paragraf penunjuk di README.md root.

BATAS:
- Tanpa path mesin /home/djs di docs/. Tanpa klaim tanpa file:line.
- Jangan menyentuh docs/superpowers/**, jangan commit/push, jangan ubah kode.
- Kalau menemukan bug kode saat menulis: catat di laporan, jangan perbaiki diam-diam.

LAPOR sebelum selesai:
orcmail report "[docs-agent] P1-P3 selesai" --file docs/.penulis-report.md
Isi: daftar file + jumlah baris, 5 temuan gap, perintah verifikasi + hasil, yang sengaja tidak diubah.

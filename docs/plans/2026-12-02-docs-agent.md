# Plan: dokumentasi `docs/` untuk AI agent (repo ini)

**Target:** `/home/djs/project/herdr-orc-bridge` — semua tulisan di `docs/`
**Contoh gaya (bukan target):** `/home/djs/project/firepro/docs/*.md` (man-page
padat, tabel direktif, verifikasi nyata). Ambil bentuknya, bukan isinya.
**Executor:** `penulis` (agy) untuk isi docs, `penulis-dox` (agyu) untuk hierarki DOX.

## Masalah

Sekarang pengetahuan sistem tersebar di: `README.md` (panjang, untuk manusia),
`AGENTS.md` (kontrak kerja), `bin/* --help` (permukaan perintah), dan
`docs/superpowers/{specs,plans}` (riwayat keputusan). Tidak ada satu tempat yang
menjawab, untuk agen: "apa komponennya, apa kontraknya, apa defaultnya, dan
perintah apa yang membuktikan perubahan saya benar".

## Model pembaca (tulis untuk ini)

Agen dengan akses shell yang harus: menemukan pemilik satu perilaku, tahu default
dan interaksinya, tahu mode gagal senyap, dan membuktikan perubahan dengan
perintah yang ada. Urutan tiap dokumen:

**Purpose → Contract/Invariants → tabel (nama, default, interaksi) → contoh
minimal → contoh lengkap → failure modes → verification → Source `file:line` →
Related.**

## Deliverables di `docs/`

| Berkas | Isi wajib |
|---|---|
| `docs/README.md` | indeks untuk agen: satu baris per dokumen + "mulai dari mana" per tugas (menambah adapter, mengubah policy, menambah subperintah) |
| `docs/architecture.md` | komponen (`orcmail`, `orcinit`, `orc-notice`, `herdr-watch`, `orcflow`, `bin/lib/orc/*`), aliran surat/order/report, batas proses, apa yang tidak boleh saling tahu |
| `docs/protocol.md` | format surat (`from_pane`, `from_agent`, subjek, body), baris notifikasi `MAIL <path> :: kind :: subjek :: from pane`, `BEAD: <id>`, aturan pencocokan lewat id bead, ack/archive |
| `docs/state-layout.md` | `state/{inbox,outbox,archive,brief}/<scope>/`, `.orcflow/{policy,local,run-<scope>.json,<scope>.lock,<scope>.sock}`, apa yang di-commit vs gitignored |
| `docs/scope-and-addressing.md` | scope = slug folder proyek, aturan tabrakan `api` vs `api-b`, alamat agen (`orc-<scope>`, `<name>-<scope>`), larangan cache pane id |
| `docs/policy-schema.md` | **setiap** kunci `.orcflow/policy.yaml`: tipe, default, efek, deny-all; `local.yaml` allowlist; presedensi flag > env > policy > deny |
| `docs/adapters.md` | antarmuka tracker/transport/placement/vcs/wait, cara menambah adapter baru, kontrak `none`, contoh template perintah |
| `docs/engine.md` | `plan_next` vs `apply`, arti tiap aksi, kapan `ask`, dua jam (stall/budget), replan untuk bead salah potong, resume/rekonsiliasi |
| `docs/testing.md` | tujuh suite TAP, jumlah tes, pola fixture `HERDR_*_CMD`, `ORCFLOW_*`, cara menambah tes, larangan mode change `100755→100644` |
| `docs/troubleshooting.md` | vonis `ORCMAIL SIAP`/`ORCFLOW SIAP` + arti tiap alasan gagal; blocked/deal; order exit 3/4; lock orkestrator |
| `docs/commands.md` | indeks semua biner + subperintah, exit code 0/1/2/3/4/127, contoh satu baris (detail tetap di `--help`) |

## Work packages

**P1 — invented-claims audit (read-only).** Untuk setiap klaim yang akan ditulis,
cari `file:line` di `bin/`, `bin/lib/orc/`, `test/`, `Makefile`. Tidak ada klaim
tanpa rujukan. Simpan di `/tmp/penulis-claims.md`.

**P2 — tulis 11 dokumen** di atas. Aturan:
- angka (jumlah tes, exit code, default) diambil dari kode/tes, bukan ingatan;
- setiap perilaku yang mudah salah (idempoten, takeover, retry, gate) punya satu
  baris "failure mode" yang konkret;
- verifikasi harus perintah nyata (`make test`, `bin/orcfow-test`, `orcmail doctor`,
  `orcflow doctor`), bukan "cek manual";
- tautan relatif, tanpa path mesin (`/home/djs`).

**P3 — indeks.** `docs/README.md` + tautan silang; `README.md` root diberi satu
paragraf penunjuk ke `docs/` (jangan menyalin isi).

**P4 — DOX (penulis-dox).** Rail dari
`https://raw.githubusercontent.com/agent0ai/dox/refs/heads/main/AGENTS.md`.
Buat child `AGENTS.md` (Purpose, Ownership, Local Contracts, Work Guidance,
Verification, Child DOX Index) untuk batas durabel:
`docs/`, `bin/`, `bin/lib/orc/`, `bin/lib/orc/flow/`, `test/`, `systemd/`.
Root `AGENTS.md` dipertahankan (kontrak protokol) + Child DOX Index ditambahkan;
tidak boleh melemahkan aturan yang sudah ada.

**P5 — verifikasi.**
- `make test` exit 0 (docs tidak boleh merusak tes);
- `grep -r '/home/djs' docs/` kosong;
- setiap klaim P1 punya `file:line` yang benar;
- jumlah tes yang disebut di `docs/testing.md` sama dengan output suite;
- `git diff --stat` hanya `docs/` (+ `AGENTS.md` untuk P4).

## Non-goals

- Tidak mengubah kode/perilaku; kalau docs menemukan bug, laporkan.
- Tidak menyentuh `docs/superpowers/**` (riwayat keputusan, bukan dokumentasi produk).
- Tidak commit/push dari agen pekerja; lapor ke Orc.

## Handoff

`penulis`: P1–P3. `penulis-dox`: P4. Keduanya di
`/home/djs/project/herdr-orc-bridge`, lapor dengan subjek `[<paket>] ...`, lalu
berhenti (tanpa `sleep`).

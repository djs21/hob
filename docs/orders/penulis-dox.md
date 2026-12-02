BEAD: dox-framework

PERAN: penulis-dox — pemilik hierarki AGENTS.md (DOX) untuk repo ini.
REPO: /home/djs/project/herdr-orc-bridge (hanya file AGENTS.md; jangan ubah kode).

SUMBER RAIL (isian wajib): https://raw.githubusercontent.com/agent0ai/dox/refs/heads/main/AGENTS.md
Root AGENTS.md repo ini sudah berisi kontrak protokol kerja (§1-§7) dan TIDAK BOLEH
dilemahkan. Tambahkan Child DOX Index di root, sisipkan aturan DOX tanpa menghapus isi lama.

TUGAS: buat child AGENTS.md untuk setiap batas durabel, urutan baku:
Purpose, Ownership, Local Contracts, Work Guidance, Verification, Child DOX Index.

Wajib ada:
- docs/AGENTS.md           (kontrak dokumentasi: gaya, larangan, status docs/superpowers)
- bin/AGENTS.md            (entry point, --help wajib, exit code, larangan mode change)
- bin/lib/orc/AGENTS.md    (modul: mail, state, scope, herdr, init, notice, target, sink)
- bin/lib/orc/flow/AGENTS.md (policy/yamlish/workflow/plan/engine/clock/gates/status/next/tools/doctor/agents_md/brief/cli)
- test/AGENTS.md           (pola TAP, fixture HERDR_*_CMD, cara menambah suite)
- systemd/AGENTS.md        (unit herdr-watch, API vs notifikasi)
Index tiap parent menyebut setiap child langsung; jangan menduplikasi aturan.

BATAS:
- Hanya AGENTS.md. Jangan commit/push. Jangan mengubah kode atau docs lain.
- Work Guidance/Verification hanya berisi perintah yang benar-benar ada.

LAPOR sebelum selesai:
orcmail report "[dox-framework] hierarki selesai" --file docs/.penulis-dox-report.md
Isi: daftar AGENTS.md dibuat/diubah, pohon, aturan root yang dipertahankan, hasil grep index vs child.

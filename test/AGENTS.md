# test/ AGENTS.md

## Purpose

Menyediakan suite pengujian TAP dan fixture untuk `herdr-watch`, pustaka `orc`, serta validasi `--help` CLI.

## Ownership

- Suite pengujian: `test/herdr-watch-test`, `test/lib-orc-test`, `test/help-test`.
- Fixture pengujian: `test/fixtures/` (`blocked-podman-dialog.txt`, `events-blocked.jsonl`, `events-idle.jsonl`, `events-notice-fail.jsonl`).

## Local Contracts

- Semua suite pengujian mengikuti format output TAP (*Test Anything Protocol*) dan keluar dengan status `0` hanya jika seluruh kasus lulus.
- Pengujian `herdr-watch` dan CLI menggunakan injeksi/mock melalui variabel lingkungan `HERDR_*_CMD` dan fixture di `test/fixtures/` agar tidak bergantung pada daemon Herdr live.
- Seluruh skrip test di `test/` wajib memiliki mode eksekusi (`100755` / `+x`).

## Work Guidance

- Saat menambah suite baru, ikuti pola TAP yang ada dan pastikan skrip diberi `chmod +x`.
- Periksa `git diff --summary` setelah edit untuk memastikan tidak ada `mode change 100755 => 100644`.

## Verification

- `make test`
- `test/herdr-watch-test`
- `test/lib-orc-test`
- `test/help-test`

## Child DOX Index

(Tidak ada child AGENTS.md langsung di bawah `test/`.)

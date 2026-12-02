# bin/ AGENTS.md

## Purpose

Menyediakan entry point CLI yang dapat dieksekusi (`orcmail`, `orcflow`, `orcinit`, `orc-notice`, `herdr-watch`, `install.sh`) beserta test runner terkait.

## Ownership

- Entry point CLI: `bin/orcmail`, `bin/orcflow`, `bin/orcinit`, `bin/orc-notice`, `bin/herdr-watch`, `bin/install.sh`.
- Test runner di `bin/`: `bin/orcmail-test`, `bin/orcflow-test`, `bin/orcinit-test`, `bin/orc-notice-test`.
- Subpaket pustaka: `bin/lib/orc/` (dikelola oleh child `AGENTS.md`).

## Local Contracts

- Setiap entry point CLI wajib mendukung `--help` dan mengembalikan exit code yang jelas (`0` untuk sukses, non-zero untuk error/gagal).
- Seluruh skrip di `bin/` wajib mempertahankan mode eksekusi (`100755` / `+x`).
- Dilarang meninggalkan `mode change 100755 => 100644` setelah mengedit skrip.
- Dilarang meng-hardcode pane ID atau path sementara di dalam entry point.

## Work Guidance

- Setelah mengedit skrip di `bin/`, jalankan `chmod +x <file>` dan pastikan `git diff --summary` tidak menunjukkan `mode change`.

## Verification

- `make test`
- `bin/orcmail-test`
- `bin/orcflow-test`
- `bin/orcinit-test`
- `bin/orc-notice-test`
- `test/help-test`

## Child DOX Index

- [bin/lib/orc/AGENTS.md](lib/orc/AGENTS.md) — modul inti pustaka `orc` (`mail`, `state`, `scope`, `herdr`, `init`, `notice`, `target`, `sink`, dll.) dan subpaket `flow`.

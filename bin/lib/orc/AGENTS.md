# bin/lib/orc/ AGENTS.md

## Purpose

Menyediakan pustaka inti Python untuk komunikasi berbasis file (`mail`, `board`, `order`), manajemen state/scope, integrasi Herdr, inisialisasi pane, notifikasi, dan orkestrasi workflow.

## Ownership

- Modul inti: `mail.py`, `state.py`, `scope.py`, `herdr.py`, `init.py`, `notice.py`, `target.py`, `sink.py`, `board.py`, `order.py`, `doctor.py`, `main.py`, `selfname.py`, `errors.py`, `__init__.py`.
- Subpaket orkestrasi: `bin/lib/orc/flow/` (dikelola oleh child `AGENTS.md`).

## Local Contracts

- Resolusi target Herdr dan identitas diri wajib dinamis melalui `herdr.py` / `target.py` / `selfname.py`; dilarang meng-hardcode pane ID atau menyimpannya ke cache permanen.
- Operasi state dan mailbox (`state.py`, `mail.py`, `scope.py`) harus menghormati `ORCMAIL_SCOPE` bila aktif dan menjaga kompatibilitas layout datar bila tidak di-set.
- Modul `errors.py` mendefinisikan hierarki error standar; jangan menelan exception secara diam-diam.

## Work Guidance

- Pertahankan pemisahan tanggung jawab antar modul; logika orkestrasi workflow ditempatkan di `bin/lib/orc/flow/`, bukan di `mail.py` atau `init.py`.

## Verification

- `test/lib-orc-test`
- `bin/orcmail-test`
- `bin/orcinit-test`
- `bin/orc-notice-test`

## Child DOX Index

- [bin/lib/orc/flow/AGENTS.md](flow/AGENTS.md) — mesin orkestrasi workflow `orcflow` (`policy`, `yamlish`, `workflow`, `plan`, `engine`, `clock`, `gates`, `status`, `next`, `tools`, `doctor`, `agents_md`, `brief`, `cli`, `adapters/`).

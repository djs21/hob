# bin/lib/orc/flow/ AGENTS.md

## Purpose

Mengimplementasikan mesin orkestrasi `orcflow` untuk validasi policy, perencanaan workflow, penjadwalan tugas, gerbang fase, audit status, dan sinkronisasi blok kontrak `AGENTS.md`.

## Ownership

- Modul inti `flow`: `policy.py`, `yamlish.py`, `workflow.py`, `plan.py`, `engine.py`, `clock.py`, `gates.py`, `status.py`, `next.py`, `tools.py`, `doctor.py`, `agents_md.py`, `brief.py`, `cli.py`, `state.py`, `wait.py`, `__init__.py`.
- Adapter eksternal: `adapters/` (`placement.py`, `tracker.py`, `transport.py`, `vcs.py`).

## Local Contracts

- Tanpa `.orcflow/policy.yaml`, perilaku default adalah deny-all.
- Mutasi gerbang fase (`gates.py`) bersifat append-only.
- `agents_md.py` hanya mengelola blok bertanda `<!-- orcflow:begin ... -->` hingga `<!-- orcflow:end -->` dan tidak boleh menghapus konten di luar blok tersebut.
- `doctor.py` wajib mengeluarkan vonis tunggal `ORCFLOW SIAP` atau `ORCFLOW TIDAK SIAP: <alasan>`.

## Work Guidance

- Perubahan pada skema policy atau workflow harus tetap konsisten antara `policy.py`, `yamlish.py`, dan `workflow.py`.
- Jangan memanggil tracker SQLite secara langsung; gunakan `adapters/tracker.py`.

## Verification

- `bin/orcflow-test`
- `bin/orcflow doctor`

## Child DOX Index

(Tidak ada child AGENTS.md langsung di bawah `bin/lib/orc/flow/`.)

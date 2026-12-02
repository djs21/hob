# systemd/ AGENTS.md

## Purpose

Menyediakan definisi unit systemd user untuk menjalankan daemon `herdr-watch` di latar belakang.

## Ownership

- `systemd/herdr-watch.service`

## Local Contracts

- Unit `herdr-watch.service` menjalankan `herdr-watch` sebagai layanan user systemd yang memantau event Herdr API (`agent.get` / stream event) untuk mendeteksi status `blocked` dan meneruskan notifikasi ke Orc.
- Jangan mencampur logika notifikasi manual di unit file; pemrosesan event tetap berada di `bin/herdr-watch`.

## Work Guidance

- Setelah mengubah unit file, uji instalasi symlink dengan `make install-dry-run` sebelum `make install`.

## Verification

- `make install-dry-run`
- `make status`

## Child DOX Index

(Tidak ada child AGENTS.md langsung di bawah `systemd/`.)

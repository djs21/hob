#!/usr/bin/env bash
# install.sh — Idempotent and portable installer for herdr-orc-bridge
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

# Portable user home resolution (handles nested container agent subshells when HOME is unset)
USER_HOME="${HOME:-}"
if [ -z "$USER_HOME" ] && command -v getent >/dev/null 2>&1; then
    PASSWD_HOME="$(getent passwd "$(id -un)" 2>/dev/null | cut -d: -f6 || true)"
    if [ -n "$PASSWD_HOME" ]; then
        USER_HOME="$PASSWD_HOME"
    fi
fi

PREFIX="${PREFIX:-$USER_HOME/.local}"
BIN_DIR="${BIN_DIR:-$PREFIX/bin}"

if [ -n "${SYSTEMD_USER_DIR:-}" ]; then
    SYSTEMD_DIR="$SYSTEMD_USER_DIR"
elif [ -d "$USER_HOME/.config/systemd/user" ]; then
    SYSTEMD_DIR="$USER_HOME/.config/systemd/user"
else
    SYSTEMD_DIR="${XDG_CONFIG_HOME:-$USER_HOME/.config}/systemd/user"
fi

DRY_RUN=0
FORCE=0

usage() {
    cat <<EOF
Usage: install.sh [OPTIONS]

Contoh:
  ./install.sh --dry-run        # cetak rencana, tidak mengubah sistem
  make install                  # pasang symlink + unit systemd user
  PREFIX=/opt/pig ./install.sh  # pasang ke prefix lain

Exit code:
  0 pemasangan (atau dry-run) berhasil
  1 prasyarat tidak terpenuhi / gagal menulis symlink atau unit
  2 opsi tidak dikenal (usage)

Options:
  --dry-run   Print installation plan without modifying anything
  --force     Overwrite existing destination files/symlinks if they point elsewhere
  -h, --help  Show this help message

Environment:
  PREFIX            Target bin directory prefix (default: \$HOME/.local)
  SYSTEMD_USER_DIR  Target systemd user units directory (default: \$XDG_CONFIG_HOME/systemd/user or \$HOME/.config/systemd/user)
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run) DRY_RUN=1; shift ;;
        --force) FORCE=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "[ERROR] Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
done

# 1. Check prerequisites
for bin in bash python3 herdr; do
    if ! command -v "$bin" >/dev/null 2>&1; then
        echo "[ERROR] Prerequisite '$bin' not found in PATH" >&2
        exit 1
    fi
done

install_symlink() {
    local src="$1"
    local dest="$2"

    if [ -L "$dest" ]; then
        local current_target
        current_target="$(readlink -f "$dest" 2>/dev/null || readlink "$dest")"
        local real_src
        real_src="$(readlink -f "$src" 2>/dev/null || echo "$src")"
        if [ "$current_target" = "$real_src" ]; then
            echo "[OK] Symlink already points to repo: $dest -> $src"
            return 0
        elif [ "$FORCE" -eq 1 ]; then
            if [ "$DRY_RUN" -eq 1 ]; then
                echo "[DRY-RUN] Would update symlink (force): $dest -> $src (was $current_target)"
            else
                ln -sf "$src" "$dest"
                echo "[UPDATED] Symlink updated (force): $dest -> $src"
            fi
            return 0
        else
            echo "[FAIL] Target symlink points to a different target: $dest -> $current_target (use --force to overwrite)" >&2
            exit 3
        fi
    elif [ -e "$dest" ]; then
        if [ "$FORCE" -eq 1 ]; then
            local ts_bak
            ts_bak="$(date +"%Y%m%d-%H%M%S")"
            local bak_path="${dest}.bak-${ts_bak}"
            if [ "$DRY_RUN" -eq 1 ]; then
                echo "[DRY-RUN] Would backup foreign file to: $bak_path"
                echo "[DRY-RUN] Would replace foreign file with symlink (force): $dest -> $src"
            else
                cp -a "$dest" "$bak_path"
                echo "[BACKUP] Foreign file backed up to: $bak_path"
                rm -f "$dest"
                ln -s "$src" "$dest"
                echo "[OVERWRITTEN] Foreign file replaced with symlink (force): $dest -> $src"
            fi
            return 0
        else
            echo "[FAIL] Foreign file exists and is not a symlink to this repo: $dest (use --force to overwrite)" >&2
            exit 3
        fi
    else
        if [ "$DRY_RUN" -eq 1 ]; then
            echo "[DRY-RUN] Would create symlink: $dest -> $src"
        else
            ln -s "$src" "$dest"
            echo "[CREATED] Symlink created: $dest -> $src"
        fi
        return 0
    fi
}

# 2. Install executable binaries to $PREFIX/bin
if [ "$DRY_RUN" -eq 0 ]; then
    mkdir -p "$BIN_DIR"
else
    echo "[DRY-RUN] Ensure directory exists: $BIN_DIR"
fi

for f in "$REPO_DIR"/bin/*; do
    [ -f "$f" ] || continue
    [ -x "$f" ] || continue
    fname="$(basename "$f")"
    [ "$fname" = "install.sh" ] && continue
    [ "$fname" = "__pycache__" ] && continue
    install_symlink "$f" "$BIN_DIR/$fname"
done

# 3. Install systemd user unit to $SYSTEMD_DIR
if [ "$DRY_RUN" -eq 0 ]; then
    mkdir -p "$SYSTEMD_DIR"
else
    echo "[DRY-RUN] Ensure directory exists: $SYSTEMD_DIR"
fi

install_symlink "$REPO_DIR/systemd/herdr-watch.service" "$SYSTEMD_DIR/herdr-watch.service"

# 4. Systemd daemon-reload & enable (start only if inactive and user bus is reachable)
if command -v systemctl >/dev/null 2>&1; then
    if systemctl --user is-system-running >/dev/null 2>&1 || [ -S "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/systemd/private" ] || [ -S "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/bus" ]; then
        if [ "$DRY_RUN" -eq 1 ]; then
            echo "[DRY-RUN] Would run: systemctl --user daemon-reload"
            echo "[DRY-RUN] Would run: systemctl --user enable herdr-watch.service"
            if systemctl --user is-active --quiet herdr-watch 2>/dev/null; then
                echo "[DRY-RUN] Service 'herdr-watch' is already active; would not start"
            else
                echo "[DRY-RUN] Service 'herdr-watch' is inactive; would run: systemctl --user start herdr-watch.service"
            fi
        else
            systemctl --user daemon-reload 2>/dev/null || true
            systemctl --user enable herdr-watch.service >/dev/null 2>&1 || true
            if systemctl --user is-active --quiet herdr-watch 2>/dev/null; then
                echo "[OK] Service 'herdr-watch' is already active (skipped start)"
            else
                if systemctl --user start herdr-watch.service 2>/dev/null; then
                    echo "[STARTED] Service 'herdr-watch' started"
                else
                    echo "[INFO] Could not start service 'herdr-watch' (systemd user bus inactive; skipped start)"
                fi
            fi
        fi
    else
        echo "[INFO] systemd --user tidak tersedia atau bus user tidak aktif; aktivasi service dilewati (symlink unit tetap terpasang)"
    fi
else
    echo "[INFO] systemctl tidak ditemukan di PATH; aktivasi service dilewati (gunakan supervisor alternatif)"
fi

if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] Inspection completed successfully."
else
    echo "[DONE] herdr-orc-bridge installation complete."
fi

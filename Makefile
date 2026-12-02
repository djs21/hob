# herdr-orc-bridge Makefile
# Dynamic communication channel & monitoring between Herdr agent panes and Orc

.DEFAULT_GOAL := help

PREFIX ?= $(HOME)/.local
SYSTEMD_USER_DIR ?= $(HOME)/.config/systemd/user

INSTALL_PREFIX_ARG := PREFIX="$(PREFIX)"
INSTALL_SYSTEMD_ARG := SYSTEMD_USER_DIR="$(SYSTEMD_USER_DIR)"

.PHONY: help check install-dry-run install doctor status test uninstall

help:
	@echo "Available targets:"
	@echo "  help             Show this help message"
	@echo "  check            Check prerequisites and herdr API protocol version"
	@echo "  install-dry-run  Preview installation plan without modifying system"
	@echo "  install          Install binaries and systemd user unit symlinks"
	@echo "  doctor           Run orcmail doctor inspection and orc-notice selftest"
	@echo "  status           Display systemd unit status, logs, and watcher processes"
	@echo "  test             Run all 7 test suites (watch, mail, init, notice, orcflow, help, lib)"
	@echo "  uninstall        Remove symlinks (pass CONFIRM=1 to stop service)"

check:
	@echo "=== Checking Prerequisites ==="
	@for bin in bash python3 herdr; do \
		if command -v $$bin >/dev/null 2>&1; then \
			echo "  [OK] $$bin: $$(command -v $$bin)"; \
		else \
			echo "  [FAIL] $$bin not found in PATH" >&2; exit 1; \
		fi; \
	done
	@echo "=== Checking Herdr Socket Protocol ==="
	@if command -v herdr >/dev/null 2>&1 && command -v jq >/dev/null 2>&1; then \
		proto=$$(herdr api schema --json 2>/dev/null | jq -r '.protocol // empty' 2>/dev/null || true); \
		if [ -n "$$proto" ]; then \
			if [ "$$proto" = "22" ]; then \
				echo "  [OK] Protocol API Herdr: $$proto (sesuai ekspektasi skrip: 22)"; \
			else \
				echo "  [WARN] Protocol API Herdr: $$proto (skrip dirancang untuk protokol: 22)"; \
			fi; \
		else \
			echo "  [INFO] Protocol API Herdr: tidak diperiksa (herdr api schema tidak mengembalikan output)"; \
		fi; \
	else \
		echo "  [INFO] Protocol API Herdr: tidak diperiksa (herdr atau jq tidak tersedia)"; \
	fi

install-dry-run:
	$(INSTALL_PREFIX_ARG) $(INSTALL_SYSTEMD_ARG) bin/install.sh --dry-run

install:
	$(INSTALL_PREFIX_ARG) $(INSTALL_SYSTEMD_ARG) bin/install.sh

doctor:
	@echo "=== orcmail doctor ==="
	@bin/orcmail doctor
	@echo ""
	@echo "=== orc-notice selftest ==="
	@bin/orc-notice --print done "make doctor selftest"

status:
	@echo "=== Systemd Unit Status ==="
	@printf "  is-enabled : "; systemctl --user is-enabled herdr-watch 2>/dev/null || echo "unknown"
	@printf "  is-active  : "; systemctl --user is-active herdr-watch 2>/dev/null || echo "unknown"
	@echo ""
	@echo "=== Watcher Processes ==="
	@pgrep -af herdr-watch || echo "  (tidak ada proses herdr-watch aktif)"
	@echo ""
	@echo "=== Journalctl (last 15 lines) ==="
	@journalctl --user -u herdr-watch -n 15 --no-pager 2>/dev/null || echo "  (tidak ada log)"

test:
	@echo "=== Running test/herdr-watch-test ==="
	@test/herdr-watch-test
	@echo ""
	@echo "=== Running bin/orcmail-test ==="
	@bin/orcmail-test
	@echo ""
	@echo "=== Running bin/orcinit-test ==="
	@bin/orcinit-test
	@echo ""
	@echo "=== Running bin/orc-notice-test ==="
	@bin/orc-notice-test
	@echo ""
	@echo "=== Running bin/orcflow-test ==="
	@bin/orcflow-test
	@echo ""
	@echo "=== Running test/help-test ==="
	@test/help-test
	@echo ""
	@echo "=== Running test/lib-orc-test ==="
	@PYTHONPATH=bin/lib python3 test/lib-orc-test

uninstall:
	@if [ "$(CONFIRM)" = "1" ]; then \
		echo "Stopping and disabling herdr-watch user service..."; \
		systemctl --user disable --now herdr-watch 2>/dev/null || true; \
	else \
		echo "Notice: herdr-watch service not stopped (pass CONFIRM=1 to stop and disable running service)"; \
	fi
	@for name in orcmail orcinit orc-notice orcflow herdr-watch \
	             orcmail-test orcinit-test orc-notice-test orcflow-test; do \
		rm -f "$(PREFIX)/bin/$$name"; \
	done
	rm -f $(SYSTEMD_USER_DIR)/herdr-watch.service
	systemctl --user daemon-reload 2>/dev/null || true
	@echo "Symlinks removed."

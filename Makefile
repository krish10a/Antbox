.PHONY: setup init-db replay replay-shuffle views digest test down

PYTHON ?= python
APP_URL ?= http://localhost:8000
PACK_DIR ?= data/pack

setup:
	@if command -v docker >/dev/null 2>&1; then \
		docker compose up -d --build; \
		until curl -sf $(APP_URL)/health >/dev/null; do sleep 1; done; \
		echo "AntBox service ready at $(APP_URL)"; \
	else \
		echo "Docker not installed; running local DB init check."; \
		$(PYTHON) scripts/init_db.py; \
	fi

init-db:
	@if command -v docker >/dev/null 2>&1 && docker compose ps --status running app >/dev/null 2>&1; then \
		docker compose exec -T app python scripts/init_db.py; \
	else \
		$(PYTHON) scripts/init_db.py; \
	fi

replay:
	$(PYTHON) scripts/replay.py --url $(APP_URL) --pack-dir $(PACK_DIR)

replay-shuffle:
	$(PYTHON) scripts/replay.py --url $(APP_URL) --pack-dir $(PACK_DIR) --shuffle

views:
	@if command -v docker >/dev/null 2>&1 && docker compose ps --status running app >/dev/null 2>&1; then \
		docker compose exec -T app python scripts/run_views.py; \
	else \
		$(PYTHON) scripts/run_views.py; \
	fi

digest:
	@if command -v docker >/dev/null 2>&1 && docker compose ps --status running app >/dev/null 2>&1; then \
		docker compose exec -T app python scripts/digest.py --no-llm; \
	else \
		$(PYTHON) scripts/digest.py --no-llm; \
	fi

test:
	@if command -v docker >/dev/null 2>&1 && docker compose ps --status running app >/dev/null 2>&1; then \
		docker compose exec -T app pytest tests/ -v; \
	else \
		$(PYTHON) -m pytest tests/ -v; \
	fi

down:
	docker compose down

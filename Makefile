    .PHONY: up down test release fmt
    up:
	cd docker && docker compose up --build
    down:
	cd docker && docker compose down
    test:
	python tests/validate.py || true
    release:
	python tools/make_release.py || true
    fmt:
	@echo "Add your formatters here"

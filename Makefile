.PHONY: dev build test format

dev:
	pnpm dev
build:
	pnpm build
test:
	pnpm test
format:
	cargo fmt --manifest-path backend/Cargo.toml --all

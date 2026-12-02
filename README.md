# Uni.Sem9.NetworkAdministration

NGINX monitoring lab (`server-A` + `client-B`) with Prometheus, Grafana, two NGINX exporters (`nginx-prometheus-exporter` and `prometheus-nginxlog-exporter`), Jsonnet dashboards, and a modular Python HTTP traffic simulator.

## Repository Layout

- `flake.nix` / `Makefile` — Reproducible Nix `devShell` and task entrypoints (`up`, `deploy`, `lint`, `test`, `dashboards`, `down`).
- `infra/` — OpenTofu (`dmacvicar/libvirt`) configuration for `server-A` and `client-B` plus `ansible/inventory.ini` generation.
- `ansible/` — Greenfield Ansible playbook (`site.yml`) and roles (`nginx`, `exporters`, `monitoring`, `traffic_client`).
- `traffic/` — Cross-platform Python 3.15+ (`uv`, `httpx`, `asyncio`) traffic simulator with modular `scenarios/`, YAML `profiles/`, and `tests/`.
- `dashboards/` — Jsonnet sources (`lib/panels.libsonnet`, `src/*.jsonnet`) compiled via `make dashboards` into `generated/*.json` (gitignored).
- `.github/workflows/ci.yml` — Automated PR checks (`traffic`, `ansible`, `dashboards`).

## Quick Start

```bash
# Enter the devShell (Nix)
nix develop

# Run all local checks
make lint
make test
make dashboards
```

Contributors working on `traffic/` scenarios or YAML profiles on Linux/macOS/Windows only need `uv`:

```bash
cd traffic
uv run traffic-simulator list
uv run traffic-simulator validate profiles/normal.yaml
uv run pytest
```

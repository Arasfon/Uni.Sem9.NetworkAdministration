# Uni.Sem9.NetworkAdministration

NGINX monitoring lab (`server-A` + `client-B`) with Prometheus, Grafana, two NGINX instances, two stub exporters and a shared log exporter, Jsonnet dashboards, and a modular Python HTTP traffic simulator.

## Repository Layout

- `flake.nix` / `Makefile` — Reproducible Nix `devShell` and task wrappers (`up`, `deploy`, `ssh`, `down`, `lint`, `test`, `molecule`, `dashboards`, `dashboards-check`).
- `infra/` — OpenTofu (`dmacvicar/libvirt`) configuration for `server-A` and `client-B` on Linux, plus `infra/vagrant/` for Windows/macOS.
- `ansible/` — Playbook (`site.yml`), inventory template (`inventory.example.ini`), Molecule Docker tests (`molecule/default/`), and 4 roles: `nginx`, `exporters`, `monitoring`, `traffic_client`.
- `traffic/` — Cross-platform Python 3.15+ traffic simulator with a Click CLI, a Textual terminal UI, modular `scenarios/`, YAML `profiles/`, and `tests/`.
- `dashboards/` — Jsonnet sources (`lib/panels.libsonnet`, `src/*.jsonnet`) compiled via `make dashboards` into `generated/*.json` (gitignored).
- `.github/workflows/ci.yml` — Automated PR checks (`traffic`, `ansible` + Molecule, `dashboards`, `infra`).

---

## 1. Prerequisites by Host OS

> [!TIP]
> **Working only on `traffic/` scenarios or YAML profiles?** On any OS you only need [`uv`](https://docs.astral.sh/uv/) (`cd traffic && uv sync && uv run pytest`).

### Linux (with Nix)

- **Nix** with flakes enabled (`--extra-experimental-features 'nix-command flakes'`).
- **Docker** daemon running (for `make molecule`).
- **libvirt / KVM** (`qemu:///system`) with an active `default` storage pool (for `make up`).

Enter the devShell (provides `tofu` + libvirt/local/tls providers, `ansible`, `ansible-lint`, `yamllint`, `molecule`, `uv`, `python315`, `go-jsonnet`, `ruff`, `jq`, `cdrkit`):

```bash
cd Uni.Sem9.NetworkAdministration
nix develop
```

> [!TIP]
> You can also run single commands without entering an interactive shell via `nix develop -c <command>`.

### Linux (without Nix)

Install system tools:
- **OpenTofu** (`>= 1.6`), **libvirt / QEMU-KVM**, **cdrkit** (`mkisofs` for cloud-init ISOs)
- **Docker**, **make**, **jq**, **curl**, **go-jsonnet** (`v0.22.0`), **uv**

Create a Python virtualenv for Ansible & Molecule:

```bash
python3 -m venv .venv-ansible
source .venv-ansible/bin/activate
pip install ansible-core ansible-lint yamllint molecule docker
ansible-galaxy collection install community.docker
```

### Windows (WSL2 + Docker Desktop)

Ansible's control node requires POSIX, so `ansible` and `molecule` run inside **WSL2**, while `traffic/` runs natively in either PowerShell or WSL2.

- **Docker Desktop** with **WSL2 integration** enabled.
- **Inside WSL2:**
  - Install `python3-venv`, `make`, `jq`, `curl`, `uv`, and `go-jsonnet` (e.g. `go install github.com/google/go-jsonnet/cmd/jsonnet@v0.22.0` or binary release).
  - Create the Ansible/Molecule virtualenv:
    ```bash
    python3 -m venv .venv-ansible
    source .venv-ansible/bin/activate
    pip install ansible-core ansible-lint yamllint molecule docker
    ansible-galaxy collection install community.docker
    ```
- **For booting VMs from PowerShell (optional):** install **VirtualBox** (or VMware Workstation + `vagrant-vmware-desktop`) and **Vagrant** (`winget install Hashicorp.Vagrant`).

### macOS (without Nix)

- **Homebrew** packages:
  ```bash
  brew install uv go-jsonnet jq python
  ```
- **Docker Desktop** for macOS (for `molecule test`).
- **Ansible & Molecule virtualenv:**
  ```bash
  python3 -m venv .venv-ansible
  source .venv-ansible/bin/activate
  pip install ansible-core ansible-lint yamllint molecule docker
  ansible-galaxy collection install community.docker
  ```
- **For booting VMs (optional):**
  ```bash
  brew install --cask vagrant virtualbox
  # Or VMware Fusion (recommended on Apple Silicon):
  # brew install --cask vagrant vmware-fusion
  # vagrant plugin install vagrant-vmware-desktop
  ```

---

## 2. Provisioning VMs (or Using Existing VMs)

### Option A: Linux automated (`OpenTofu + libvirt`)

```bash
make up
```

This creates the isolated NAT network `192.168.150.0/24`, boots Debian 13 (`trixie`) VMs (`server-A` at `192.168.150.10`, `client-B` at `192.168.150.11`), and writes `ansible/inventory.ini`.

SSH key resolution is automatic: OpenTofu checks `~/.ssh/id_ed25519.pub`, then `~/.ssh/id_rsa.pub`, or generates an ephemeral key at `infra/.lab_id_ed25519` and wires it into `ansible/inventory.ini`.

### Option B: Windows / macOS automated (`Vagrant`)

From **PowerShell** (Windows) or **Terminal** (macOS):

```bash
cd infra/vagrant
vagrant up
# Or with VMware: vagrant up --provider=vmware_desktop
```

This boots `server-A` (`192.168.150.10`) and `client-B` (`192.168.150.11`) and generates `ansible/inventory.ini`.

> [!NOTE]
> On WSL2, if SSH complains about `0777` permissions on `.vagrant/.../private_key` under `/mnt/c`, copy the key into `~/.ssh/` with `chmod 600` or enable `metadata` in `/etc/wsl.conf`.

### Option C: Point Ansible at already existing VMs (any OS / cloud / manual VMs)

Ensure both Debian 12/13 VMs are reachable over SSH with `python3` installed and passwordless `sudo` for the SSH user.

1. Copy the example inventory:
   ```bash
   cp ansible/inventory.example.ini ansible/inventory.ini
   ```
2. Edit `ansible/inventory.ini` with your VM IPs, SSH user, and (if not using your default SSH key) `ansible_ssh_private_key_file`:
   ```ini
   [server_a]
   server-A ansible_host=192.168.150.10 ansible_user=debian

   [client_b]
   client-B ansible_host=192.168.150.11 ansible_user=debian
   ```
3. Verify connectivity:
   ```bash
   ANSIBLE_CONFIG=ansible/ansible.cfg ansible -i ansible/inventory.ini all -m ping
   ```

---

## 3. Deploying & Verifying the Stack

Compile the Jsonnet dashboards and run the Ansible playbook (from Linux, macOS Terminal, or WSL2):

```bash
make deploy
```

> [!NOTE]
> Without `make`, first compile the Jsonnet dashboards (see [Section 6](#6-testing--linting)) and then run `ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook -i ansible/inventory.ini ansible/site.yml`.

### SSH into the VMs

```bash
make ssh                     # SSH into server-A (default)
make ssh HOST=b              # SSH into client-B
make ssh HOST=a CMD='uptime' # Run a one-off command
```

### Verify `server-A` internals

```bash
<<<<<<< HEAD
# NGINX workers and all exporters must run as nginx:nginx
=======
# NGINX and all three exporter processes must run as nginx:nginx
>>>>>>> upstream/main
make ssh HOST=a CMD='ps -eo user,group,comm | grep -E "nginx|exporter"'

# Local metrics & stub_status endpoints
make ssh HOST=a CMD='curl -fsS http://127.0.0.1:7443/stub_status'
make ssh HOST=a CMD='curl -fsS http://127.0.0.1:9113/metrics | grep "^nginx_up "'
make ssh HOST=a CMD='curl -fsS http://127.0.0.1:9114/metrics | grep "^nginx_up "'
make ssh HOST=a CMD='curl -fsS http://127.0.0.1:4040/metrics | head -n 20'
```

---

## 4. Ports & Browser Access

Replace `192.168.150.10` with your `server-A` IP if using custom/manual VMs.

| Service | Address / Port | Scope | Notes |
|---|---|---|---|
<<<<<<< HEAD
| **Front NGINX** (`app.lab`, `api.lab`) | `http://192.168.150.10:80` | Lab network / host | Exact routes; see integration guide below |
| **Front `stub_status`** | `http://127.0.0.1:7443/stub_status` | `server-A` localhost only | Scraped by `nginx-prometheus-exporter` |
| **Front stub exporter** | `http://127.0.0.1:9113/metrics` | `server-A` localhost only | Scraped by Prometheus (`job="nginx"`) |
| **Back NGINX** | `http://127.0.0.1:8081` | server-A localhost only | HTML and Python proxy |
| **Python** | `http://127.0.0.1:8080` | server-A localhost only | API |
| **Back stub_status** | `http://127.0.0.1:7444/stub_status` | server-A localhost only | Back NGINX |
| **Back stub exporter** | `http://127.0.0.1:9114/metrics` | server-A localhost only | job=nginx, layer=back |
=======
| **NGINX** (`app.lab`, `api.lab`) | `http://192.168.150.10:80` | Lab network / host | `app.lab/` serves the lab HTML page; routes also include `/health`, `/api`, `/login`, `/admin`, `/missing`, `/fault`, and `/slow` |
| **NGINX `stub_status`** | `http://127.0.0.1:7443/stub_status` | `server-A` localhost only | Scraped by `nginx-prometheus-exporter` |
| **`nginx-prometheus-exporter`** (front) | `http://127.0.0.1:9113/metrics` | `server-A` localhost only | Uses port 7443; `job="nginx", layer="front"` |
| **`nginx-prometheus-exporter-back`** | `http://127.0.0.1:9114/metrics` | `server-A` localhost only | Uses port 7444; `job="nginx", layer="back"` |
>>>>>>> upstream/main
| **`prometheus-nginxlog-exporter`** | `http://127.0.0.1:4040/metrics` | `server-A` localhost only | Scraped by Prometheus (`job="nginx-log"`) |
| **Prometheus UI** | `http://192.168.150.10:9090` | Open in browser | Check **Status -> Targets**: both `nginx` targets and the `nginx-log` target should be **`UP`** |
| **Grafana UI** | `http://192.168.150.10:3000` | Open in browser | Admin: **`admin` / `admin`**, read-only: **`viewer` / `viewer-lab`** |

The front and back exporters share the installed binary but run as separate systemd services.
In Prometheus, query `up{job="nginx"}` to check both exporter targets and
`nginx_up{job="nginx"}` to check whether each exporter can read its NGINX status endpoint.
The two targets have `env="lab"`; `layer` identifies the front or back, and `role` is retained for existing dashboards.
Until the internal NGINX exposes `http://127.0.0.1:7444/stub_status`, the back exporter
is expected to report `nginx_up 0` even when Prometheus successfully scrapes it (`up 1`).

The `nginx-log` scrape job renames `internal_*` metrics to `nginx_*` before ingestion.
Once both log exporter namespaces are configured, query the same metric name for
either layer, for example `nginx_http_response_count_total{layer="back"}`.
The rule preserves all other labels, including `layer`, and leaves existing
`nginx_*` metric names unchanged.

### Prometheus Alerts

Alerting rules live in `ansible/roles/monitoring/files/nginx-alerts.yml` (deployed to `/etc/prometheus/rules/`). Open **Alerts** in the Prometheus UI while running a profile from `client-B`:

| Alert | Fires when | Triggered by |
|---|---|---|
| `NginxDown` / `NginxExporterDown` | `nginx_up == 0` or a scrape target is down | `systemctl stop nginx` on `server-A` |
| `NginxHigh5xxRatio` | > 5% of responses are `5xx` for 1 min | `backend-failure` scenario |
| `NginxAuthFailureSpike` | > 1 req/s of `401`/`403` for 30 s | `auth-failure` scenario (`attack.yaml`) |
| `NginxScannerActivity` | > 1 req/s of `404` on unknown routes for 30 s | `scanner-attack` scenario (`attack.yaml`) |
| `NginxHighLatencyP95` | p95 latency > 1 s for 1 min | `slow-backend` scenario |

```bash
make ssh HOST=a CMD='promtool check rules /etc/prometheus/rules/nginx-alerts.yml'
make ssh HOST=a CMD='curl -fsS http://127.0.0.1:9090/api/v1/alerts'
```

### Grafana Notes

- The **Prometheus** datasource (`uid: prometheus`, `http://127.0.0.1:9090`) and the unified dashboard (`NGINX Unified Dashboard`, three sections) are auto-provisioned in the **NGINX** folder.
- Accounts and permissions (`ansible/roles/monitoring/defaults/main.yml`):
  - `admin` (Admin) — full access; can edit dashboards and datasources.
  - `viewer` (Viewer) — can open dashboards and Explore, but cannot save or create anything (the API returns `403`).
  - Self sign-up and anonymous access are disabled; new users get the `Viewer` role by default.
  - Override passwords at deploy time: `make deploy` → `ansible-playbook ... -e monitoring_grafana_admin_password=S3cret -e monitoring_grafana_viewer_password=S3cret2`. The admin password is applied only on Grafana's first start; on an existing install change it in the UI or with `sudo grafana cli admin reset-admin-password <new>`.
- You can also inspect metrics directly via **Explore** (select `Prometheus` datasource) or export/import the compiled JSON files from `dashboards/generated/*.json`.
- In **NGINX Unified Dashboard**, select the environment, host, client and route. The request and error tables show estimated counts for the selected dashboard time range. To investigate an individual request, look up its `X-Request-ID` in the server access log.
- Compare 502 by origin with the 5xx rate in **NGINX Unified Dashboard**. For `python-api`, check the application journal. For `nginx-front`, check the upstream connection in the Nginx error log.

---

## 5. Running the Traffic Simulator

### Interactive terminal (Textual)

Run `traffic-simulator` on `client-B` or `uv run traffic-simulator` from the local
`traffic/` directory. With no arguments, the simulator opens the TUI with
`normal.yaml` selected and waits for you to start a run. The explicit
`traffic-simulator tui` command still works. Use `traffic-simulator tui --profiles-dir ~/profiles`
to browse your own `.yaml` and `.yml` files.

1. Select a profile in the sidebar with the arrow keys or mouse. In terminals
   narrower than 100 columns, use the **Profile** dropdown. Review the target,
   phase plan and limits. **F1** opens the scenario list and **Esc** closes it.
2. To save events, enable **Save JSONL**. Leave the path blank to create a
   timestamped `traffic-preview-*.jsonl` or `traffic-run-*.jsonl` file in the
   current directory. A custom path appends to that file on every run.
3. Use **Preview** (**F5**) to sample up to five requests per phase offline.
   The preview counts expected HTTP codes. **Start live** sends requests to
   the displayed target using the same limits as the CLI.
4. Follow the active phase (▶), completed phases (✓), elapsed time and estimated
   time left. The estimate uses scheduled phase durations. Slow responses can
   extend a run. **Stop** (**F8**) skips queued requests and waits for in-flight
   requests to finish. The interrupted phase is marked ■. **Ctrl+Q** stops and exits.

The live counters show the request total, HTTP status classes and average duration
in milliseconds. **Unexpected** counts responses that differ from the scenario's
expected status. **Errors** counts transport failures without an HTTP response.
For example, an expected 503 increments **5xx** only among these three counters.

### Command line (Click)

On `client-B` (`make ssh HOST=b`):

```bash
# Show commands and options
traffic-simulator --help

# List available scenarios
traffic-simulator list

# Validate a profile against safety limits
traffic-simulator validate /opt/traffic-simulator/profiles/demo_full.yaml

# Dry-run (prints planned requests without sending HTTP traffic)
traffic-simulator run /opt/traffic-simulator/profiles/demo_full.yaml --dry-run

# Run full demo and save JSONL ground truth
traffic-simulator run /opt/traffic-simulator/profiles/demo_full.yaml --jsonl ~/demo_run.jsonl
```

Included profiles in `/opt/traffic-simulator/profiles/`:
- `normal.yaml` (~30 s) — healthy `2xx` baseline
- `attack.yaml` (~50 s) — `auth-failure` (`401`/`403`) followed by `scanner-attack` (`404`/`403`)
- `demo_full.yaml` (~2.5 min) — baseline -> client errors -> scanner attack -> 5xx backend outage -> latency spike -> recovery

Each request sends an `X-Request-ID` header that is logged to both `--jsonl` and `/var/log/nginx/requests.json.log` on `server-A`.

Run `traffic-simulator rate-limit /opt/traffic-simulator/profiles/normal.yaml --jsonl ~/limited.jsonl`
on client-B to call `api.lab/limited`. Nginx accepts one request per second per client IP.
The client logs the 429 response, waits for `Retry-After`, then retries once.
On a fresh deployment, wait for one Prometheus scrape after the first run, then run the demo again.
In Grafana select host `api.lab` and route `unknown` to see optional /limited traffic. The detailed log retains the exact URI.

> [!NOTE]
> If `server-A` uses a non-default IP, copy a profile to `~/my_profile.yaml`, update `target.base_url` and `target.allowlist`, and pass it to `traffic-simulator run`.

### Export traffic report to CSV

Generate a CSV report containing request statistics, latency percentiles, and error rates grouped by scenario:

```bash
cd traffic
uv run python -m traffic_sim.report demo_run.jsonl report.csv
```

---

## 6. Testing & Linting

### Request correlation between nginx and Python

Nginx preserves a valid `X-Request-ID` (1–64 letters, digits, underscores or
hyphens), or generates one when absent or invalid. It forwards the ID to
back NGINX and then Python for `/api`, `/fault` and `/slow`, and returns exactly one `X-Request-ID` header
to the client, including on 4xx/5xx responses.

Nginx writes `/var/log/nginx/requests.json.log` with the ID, `host`, `server`,
`uri_path`, `http_method`, `http_status`, `src`, `upstream_addr`,
`upstream_status`, `upstream_response_time` and `origin`. Nginx reads the internal
`X-Lab-Origin` response header, hides it from clients and records the origin in
the metrics log. Unrecognized upstream responses are labeled `unknown`.
Request IDs are not Prometheus labels.

Python writes a JSON event to stdout for each GET or POST response, with the same
ID, route, status and `reason`. For `/fault`, the reason is
`simulated_backend_failure`. Its events appear in the `lab-backend` journal.
Both new JSON logs omit query parameters and authorization headers.

After deploying the nginx role, run on server-A:

```bash
curl -i -H 'Host: api.lab' -H 'X-Request-ID: demo-500' \
  'http://127.0.0.1/fault?code=500'
sudo grep demo-500 /var/log/nginx/{requests,back-requests}.json.log
journalctl -u lab-backend --since '5 minutes ago' -o cat | grep demo-500
```

The response and all three log entries must share `demo-500` and status `500`;
the front log identifies the back NGINX upstream; back identifies Python. Repeat without the
ID header to see a generated ID. Direct backend access on port 8080 also
supports ID validation and generation.

Python HTTP tests: `cd traffic && uv run pytest tests/test_backend_logging.py`.
`make molecule` additionally checks nginx/backend correlation for supplied,
missing and invalid IDs, including a local nginx 404 response.
The bounded metrics log is collected in Grafana; detailed JSON remains available for request correlation.

### With `make` (Linux / WSL2 / macOS)

```bash
make lint              # ruff, yamllint, ansible-lint, tofu fmt + validate
make test              # pytest + YAML profile validation
make dashboards-check  # compile Jsonnet -> dashboards/generated/*.json + jq validation
make molecule          # full Debian 13 systemd Docker test (converge -> idempotence -> verify)
```

### Without `make` (individual commands)

```bash
# Traffic simulator (works on Linux, macOS, Windows)
cd traffic
uv sync
uv run ruff check src tests
uv run pytest
for p in profiles/*.yaml; do uv run traffic-simulator validate "$p"; done

# Dashboards
mkdir -p dashboards/generated
for f in dashboards/src/*.jsonnet; do
  base=$(basename "$f" .jsonnet)
  jsonnet -J dashboards/lib "$f" > "dashboards/generated/${base}.json"
  jq -e '.uid and .title and (.panels | type == "array")' "dashboards/generated/${base}.json" > /dev/null
done

# Ansible & Molecule (Linux, macOS, WSL2 with Docker running)
yamllint ansible .github
ANSIBLE_CONFIG=ansible/ansible.cfg ansible-lint ansible/site.yml
cd ansible && molecule test
```

---

## 7. Teardown

- **OpenTofu (Linux):** `make down` (or `tofu -chdir=infra destroy`)
- **Vagrant (Windows/macOS):** `cd infra/vagrant && vagrant destroy -f`

See [INTEGRATION.md](INTEGRATION.md) for the exact route contract, acceptance checks, and branch provenance.

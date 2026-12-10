.PHONY: help up deploy down ssh lint test molecule dashboards dashboards-check

INVENTORY ?= ansible/inventory.ini
HOST ?= server-A
CMD ?=

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

up: ## Provision local VMs (server-A, client-B) via OpenTofu
	tofu -chdir=infra init
	tofu -chdir=infra apply

deploy: dashboards ## Compile dashboards and configure server-A and client-B via Ansible
	ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook -i $(INVENTORY) ansible/site.yml

down: ## Destroy local VMs via OpenTofu
	tofu -chdir=infra destroy

ssh: ## SSH into a deployed VM: make ssh [HOST=a|b|server-A|client-B] [CMD='uptime']
	@case "$(HOST)" in \
		a|A|server-a|server-A) name=server-A ;; \
		b|B|client-b|client-B) name=client-B ;; \
		*) echo "Unknown HOST '$(HOST)' (use a/server-A or b/client-B)" >&2; exit 1 ;; \
	esac; \
	vars=$$(ANSIBLE_CONFIG=ansible/ansible.cfg ansible-inventory -i $(INVENTORY) --host "$$name" 2>/dev/null) \
		|| { echo "Host '$$name' not found in $(INVENTORY) (run 'make up' or create the inventory first)" >&2; exit 1; }; \
	addr=$$(echo "$$vars" | jq -r '.ansible_host'); \
	user=$$(echo "$$vars" | jq -r '.ansible_user // "debian"'); \
	key=$$(echo "$$vars" | jq -r '.ansible_ssh_private_key_file // empty'); \
	case "$$key" in ""|/*) ;; *) key="ansible/$$key" ;; esac; \
	echo ">> ssh $$user@$$addr ($$name)" >&2; \
	exec ssh $${key:+-i "$$key"} \
		-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=10 \
		"$$user@$$addr" $(CMD)

dashboards: ## Compile Jsonnet dashboards into dashboards/generated/*.json
	@mkdir -p dashboards/generated
	@for f in dashboards/src/*.jsonnet; do \
		base=$$(basename "$$f" .jsonnet); \
		jsonnet -J dashboards/lib "$$f" > "dashboards/generated/$${base}.json"; \
	done

dashboards-check: dashboards ## Compile dashboards and validate generated JSON
	@for f in dashboards/generated/*.json; do \
		jq -e '.uid and .title and (.panels | type == "array")' "$$f" > /dev/null; \
	done

lint: ## Run linters across traffic, ansible, and infra
	cd traffic && uv run ruff check --config pyproject.toml src tests
	cd traffic && uv run ruff check --config ../ruff.toml ../tests ../scripts ../ansible/roles/nginx/files
	yamllint ansible .github
	ANSIBLE_CONFIG=ansible/ansible.cfg ansible-lint ansible/site.yml
	tofu -chdir=infra fmt -check
	tofu -chdir=infra init -backend=false -input=false >/dev/null
	tofu -chdir=infra validate

test: ## Run traffic simulator unit tests and profile validation
	cd traffic && uv run pytest tests ../tests
	cd traffic && for p in profiles/*.yaml; do uv run traffic-simulator validate "$$p"; done

molecule: dashboards ## Run Molecule Docker tests for Ansible roles
	cd ansible && molecule test

.PHONY: verify-chain dashboards-bundle
verify-chain: ## Verify client-B requests in server-A logs and metrics; FAULTS=true enables outage tests
	ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook -i $(INVENTORY) ansible/verify-chain.yml -e chain_test_faults=$(or $(FAULTS),false)

dashboards-bundle: dashboards-check ## Create an importable dashboard bundle
	tar -czf dashboards/generated/dashboards.tar.gz -C dashboards/generated overview.json diagnostics.json security.json request-chain.json

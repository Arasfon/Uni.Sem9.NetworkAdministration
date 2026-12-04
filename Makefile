.PHONY: help up deploy down lint test molecule dashboards dashboards-check

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

up: ## Provision local VMs (server-A, client-B) via OpenTofu
	tofu -chdir=infra init
	tofu -chdir=infra apply

deploy: dashboards ## Compile dashboards and configure server-A and client-B via Ansible
	ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook -i ansible/inventory.ini ansible/site.yml

down: ## Destroy local VMs via OpenTofu
	tofu -chdir=infra destroy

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
	ruff check traffic/src traffic/tests
	yamllint ansible .github
	ANSIBLE_CONFIG=ansible/ansible.cfg ansible-lint ansible/site.yml
	tofu -chdir=infra fmt -check
	tofu -chdir=infra init -backend=false -input=false >/dev/null
	tofu -chdir=infra validate

test: ## Run traffic simulator unit tests and profile validation
	cd traffic && uv run pytest
	cd traffic && for p in profiles/*.yaml; do uv run traffic-simulator validate "$$p"; done

molecule: dashboards ## Run Molecule Docker tests for Ansible roles
	cd ansible && molecule test

PY_API=apps/api
PY_ETL=apps/etl
WEB=apps/web

.PHONY: setup lint test build run api-local web etl sam-build sam-local sam-deploy-dev sam-deploy-prod sam-invoke-etl help

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-15s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Install all dependencies
	@echo "Setting up Python API..."
	cd $(PY_API) && poetry install
	@echo "Setting up Python ETL..."
	cd $(PY_ETL) && poetry install
	@echo "Setting up Web frontend..."
	cd $(WEB) && npm install
	@echo "Setup complete!"

lint: ## Run linting for all projects
	@echo "Linting API..."
	cd $(PY_API) && poetry run ruff check .
	@echo "Linting ETL..."
	cd $(PY_ETL) && poetry run ruff check .
	@echo "Linting Web..."
	cd $(WEB) && npm run lint

test: ## Run tests for all projects
	@echo "Testing API..."
	cd $(PY_API) && poetry run pytest -q
	@echo "Testing ETL..."
	cd $(PY_ETL) && poetry run pytest -q
	@echo "Testing Web..."
	cd $(WEB) && npm test -- --watch=false

build: ## Build web frontend
	cd $(WEB) && npm run build

run: ## Run web frontend dev server
	cd $(WEB) && npm run dev

api-local: sam-local ## Run API locally with SAM (recommended)

sam-build: ## Build SAM application
	cd infra/sam && sam build

sam-local: ## Run API locally with SAM
	cd infra/sam && sam local start-api --port 8000

sam-deploy-dev: ## Deploy to dev environment
	cd infra/sam && sam deploy --config-env default

sam-deploy-prod: ## Deploy to prod environment  
	cd infra/sam && sam deploy --config-env prod

deploy-web: ## Deploy web frontend to S3
	./infra/scripts/deploy_web.sh

deploy-all: sam-deploy-dev deploy-web ## Deploy both API and web frontend

sam-invoke-etl: ## Test ETL functions locally
	@echo "Testing ACS Ingest function..."
	cd infra/sam && sam local invoke ACSIngestFunction
	@echo "Testing OSM Extract function..."
	cd infra/sam && sam local invoke OSMExtractFunction

deploy-api: sam-deploy-dev ## Alias for sam-deploy-dev

clean: ## Clean build artifacts
	cd $(WEB) && rm -rf dist node_modules
	cd $(PY_API) && poetry env remove --all
	cd $(PY_ETL) && poetry env remove --all

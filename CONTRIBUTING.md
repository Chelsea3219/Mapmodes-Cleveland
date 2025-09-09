# Contributing to MapsModes

## Development Workflow

1. **Create a feature branch** from `main`
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes** following the code standards
3. **Run linting and tests** before committing
   ```bash
   make lint
   make test
   ```
4. **Commit your changes** with clear messages
5. **Push and create a pull request**

## Code Standards

### Python (API & ETL)
- Use **Black** for formatting
- Use **Ruff** for linting  
- Use **mypy** for type checking
- Write **pytest** tests for new functionality
- Follow **PEP 8** naming conventions

### TypeScript/React (Web)
- Use **Prettier** for formatting
- Use **ESLint** for linting
- Write **Vitest** tests for components
- Use **strict TypeScript** mode
- Follow **React** best practices

### Terraform (Infrastructure)
- Use `terraform fmt` for formatting
- Validate with `terraform validate`
- Use descriptive resource names
- Add comments for complex configurations

## Project Structure Rules

### API (`apps/api/`)
- **Routes**: Define in `src/routers/`
- **Business logic**: Keep in `src/services/`
- **Data models**: Use Pydantic in `src/models/`
- **Tests**: Mirror structure in `tests/`

### ETL (`apps/etl/`)
- **Jobs**: Main ETL scripts in `jobs/`
- **Shared code**: Reusable helpers in `libs/`
- **Tests**: Include sample data in `tests/data/`

### Web (`apps/web/`)
- **Components**: Reusable UI in `src/components/`
- **Pages**: Route components in `src/pages/`
- **API calls**: Typed fetchers in `src/api/`
- **Types**: Shared types in `src/types/`

## Testing Requirements

### API Tests
- **Unit tests** for services and utilities
- **Integration tests** using FastAPI TestClient
- **Contract tests** against OpenAPI spec
- Aim for **>80% coverage**

### ETL Tests  
- **Unit tests** for data transformations
- **Property tests** for geometry operations
- **Golden file tests** for deterministic outputs
- Test with **sample data fixtures**

### Web Tests
- **Component tests** using Vitest + React Testing Library
- **E2E tests** using Playwright for critical paths
- **Accessibility tests** with axe-core

## Pull Request Guidelines

### PR Template Checklist
- [ ] Tests added/updated for new functionality
- [ ] Documentation updated (README, API docs)
- [ ] Screenshots attached for UI changes
- [ ] Breaking changes documented
- [ ] Performance implications considered

### Code Review Process
1. **Automated checks** must pass (CI/CD)
2. **Code owner approval** required (see CODEOWNERS)
3. **Manual testing** for significant changes
4. **Merge strategy**: Squash and merge preferred

## Environment Setup

### Prerequisites
```bash
# Install Poetry for Python dependency management
curl -sSL https://install.python-poetry.org | python3 -

# Install Node.js and npm
# Use nvm or download from nodejs.org

# Install Terraform
# Use tfenv or download from terraform.io

# Install pre-commit
pip install pre-commit
```

### Initial Setup
```bash
# Clone and setup
git clone <repo-url>
cd mapsmodes
make setup

# Install pre-commit hooks
pre-commit install
```

## AWS Configuration

### SSO Setup
```bash
aws configure sso
# Profile: AdministratorAccess-692785897483
# Region: us-east-2
```

### Environment Variables
Copy `.env.example` to:
- `apps/api/.env`
- `apps/web/.env`

Fill in required values (see .env.example comments).

## Deployment

### Development Environment
- **Frontend**: Auto-deployed on PR merge to main
- **API**: Manual deployment via `make deploy-api`
- **Infrastructure**: Manual via `terraform apply`

### Production Environment
- **Tagged releases** trigger production deployment
- **Infrastructure changes** require manual approval
- **Database migrations** coordinated with team

## Getting Help

- **General questions**: Ask in team chat
- **Bug reports**: Create GitHub issue
- **Feature requests**: Discuss in team meeting first
- **Infrastructure issues**: Contact @devsog12

## Code Quality Tools

### Pre-commit Hooks
Automatically run on every commit:
- Code formatting (Black, Prettier)
- Linting (Ruff, ESLint)
- Type checking (mypy, tsc)
- Terraform validation

### CI/CD Checks
Run on every PR:
- All tests pass
- Code coverage meets threshold  
- No linting errors
- Terraform validates
- OpenAPI spec is valid

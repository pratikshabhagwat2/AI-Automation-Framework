# AI-Assisted QA Automation Framework

A production-ready, data-driven test automation framework that was bootstrapped with AI but runs **completely offline** at runtime. Add new test features by dropping JSON files—no Python code required.

## 🚀 Key Features

- **Data-Driven Testing**: Define API and UI tests in JSON—zero Python needed for new features
- **Generic Test Runners**: Single test runner auto-discovers and executes all features
- **OpenAPI Integration**: Auto-generate test scenarios from OpenAPI 3.x specs
- **Smart Bug Filing**: Automatic deduplication and root cause analysis (RCA)
- **Multi-Tracker Support**: Built-in integrations for Jira and Lark/Feishu
- **Offline RCA Engine**: Pattern-based root cause analysis without AI at runtime
- **Interactive Dashboard**: Self-contained HTML reports with charts and metrics
- **Playwright UI Testing**: Automated browser testing with screenshot/video capture
- **Edge Case Library**: Built-in XSS, SQL injection, Unicode, and boundary test data

## 📋 Prerequisites

- Python 3.9+
- Node.js (optional, for local app testing)

## 🔧 Installation

```bash
# Clone the repository
git clone <repo-url>
cd AI-Automation-Framework

# Install Python dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium

# Copy environment template (optional)
cp .env.example .env
```

## ⚡ Quick Start

### 1. List Available Features

```bash
python cli.py list
```

### 2. Run Tests for a Feature

```bash
# Run all tests for login feature
python cli.py run --feature=login

# Run only API tests
python cli.py run --scope=api --feature=login

# Run only UI tests
python cli.py run --scope=ui --feature=login

# Run all features against staging
python cli.py run --all --env=staging
```

### 3. View Test Results

```bash
# Generate interactive dashboard
python cli.py report

# Open reports/html/dashboard.html in your browser
```

### 4. Generate Test Data from OpenAPI Spec

```bash
python cli.py generate --from-spec=openapi.yaml --feature=contacts
```

## 📁 Project Structure

```
.
├── cli.py                      # Main CLI entry point
├── conftest.py                 # Pytest configuration & fixtures
├── pytest.ini                  # Pytest settings
├── requirements.txt            # Python dependencies
│
├── config/
│   └── environments.json       # Environment-specific configs
│
├── core/                       # Framework core modules
│   ├── api_client.py          # HTTP client wrapper
│   ├── bug_dedup.py           # Hash-based bug deduplication
│   ├── bug_reporter.py        # Auto bug report generator
│   ├── dashboard.py           # HTML dashboard builder
│   ├── data_factory.py        # Test data generator (Faker)
│   ├── feature_registry.py    # Feature discovery engine
│   ├── rca_engine.py          # Root cause analysis
│   ├── spec_parser.py         # OpenAPI spec parser
│   └── test_loader.py         # JSON test data loader
│
├── data/                       # Test data (JSON)
│   ├── features/              # Modern feature structure
│   │   ├── login/
│   │   │   ├── manifest.json
│   │   │   ├── api_data.json
│   │   │   └── ui_config.json
│   │   └── registration/
│   │       └── ...
│   ├── api_test_data/         # Legacy API test data
│   ├── test_cases/            # Test case documentation
│   └── rca_patterns/          # RCA pattern library
│
├── integrations/               # Bug tracker integrations
│   ├── base.py                # Abstract interface
│   ├── jira.py                # Jira Cloud integration
│   └── lark.py                # Lark/Feishu integration
│
├── tests/                      # Generic test runners
│   ├── api/
│   │   └── test_runner.py     # Auto-discovers API tests
│   └── ui/
│       └── test_runner.py     # Auto-discovers UI tests
│
└── reports/                    # Generated reports
    ├── html/                  # HTML & JSON reports
    └── bugs/                  # Bug reports JSON
```

## 🎯 Adding a New Feature

### Option 1: Manual JSON Creation

Create `data/features/checkout/manifest.json`:

```json
{
  "feature": "checkout",
  "display_name": "Shopping Cart Checkout",
  "description": "Complete purchase flow with payment",
  "api": {
    "endpoint": "/api/v1/checkout",
    "method": "POST"
  },
  "ui": {
    "url": "/checkout"
  },
  "tags": ["payments", "critical"],
  "depends_on": ["cart"]
}
```

Create `data/features/checkout/api_data.json`:

```json
{
  "endpoint": "/api/v1/checkout",
  "method": "POST",
  "base_url_env_var": "BASE_URL",
  "test_scenarios": [
    {
      "id": "API_CHECKOUT_001",
      "name": "Valid checkout with credit card",
      "payload": {
        "cart_id": "test-cart-123",
        "payment_method": "credit_card",
        "card_number": "4242424242424242"
      },
      "expected_status": 200,
      "validations": [
        "response.json().get('order_id') is not None",
        "response.json().get('status') == 'confirmed'"
      ]
    }
  ]
}
```

**That's it!** The test runner will automatically discover and execute these tests.

### Option 2: Generate from OpenAPI Spec

```bash
python cli.py generate --from-spec=api-spec.yaml --feature=checkout
```

## 🔐 Configuration

### Environment Variables

Create a `.env` file:

```bash
# API endpoints
BASE_URL=http://localhost:8000
UI_BASE_URL=http://localhost:3000

# Test credentials
TEST_EMAIL=testuser@example.com
TEST_PASSWORD=Test@1234

# Playwright settings
HEADLESS=true
SLOW_MO=0

# Jira integration (optional)
JIRA_BASE_URL=https://yourorg.atlassian.net
JIRA_EMAIL=your-email@company.com
JIRA_API_TOKEN=your-api-token
JIRA_PROJECT_KEY=QA

# Lark integration (optional)
LARK_WEBHOOK_URL=https://open.larksuite.com/...
```

### Environment Profiles

Use `config/environments.json` to define environment-specific settings:

```bash
# Run against staging
python cli.py run --all --env=staging

# Run against production
python cli.py run --all --env=production
```

## 🧪 Running Tests

### Pytest Directly

```bash
# Run all API tests
pytest tests/api/

# Run all UI tests
pytest tests/ui/

# Run with markers
pytest -m smoke          # Smoke tests only
pytest -m api           # API tests only
pytest -m "api and smoke"  # Combined markers

# Run specific feature
pytest tests/api/test_runner.py --feature=login

# Generate HTML report
pytest --html=reports/html/report.html --self-contained-html
```

### CLI Commands

```bash
# List all features
python cli.py list

# Generate test data
python cli.py generate --feature=contacts

# Run tests
python cli.py run --feature=login
python cli.py run --all
python cli.py run --scope=api

# Build dashboard
python cli.py report

# Bug management
python cli.py bugs                    # List all bugs
python cli.py bugs --reset-dedup      # Clear dedup cache

# Validate spec coverage
python cli.py validate --spec=openapi.yaml
```

## 🐛 Bug Reporting & Integrations

### Automatic Bug Filing

When a test fails, the framework automatically:
1. Generates a structured bug report with steps, expected vs actual, and context
2. Runs RCA to suggest likely root causes
3. Checks deduplication index to avoid filing duplicates
4. Files to configured bug tracker (Jira, Lark, etc.)

### Jira Integration

```bash
export JIRA_BASE_URL=https://yourorg.atlassian.net
export JIRA_EMAIL=your-email@company.com
export JIRA_API_TOKEN=your-api-token
export JIRA_PROJECT_KEY=QA
```

Bugs will be automatically filed to Jira on test failures.

### Lark/Feishu Integration

```bash
export LARK_WEBHOOK_URL=https://open.larksuite.com/...
```

Bug reports will be sent as formatted cards to your Lark channel.

### Custom Integration

Extend `integrations/base.py`:

```python
from integrations.base import BugTracker

class MyTracker(BugTracker):
    def file_bug(self, bug: dict) -> str:
        # Your implementation
        return ticket_url
```

## 📊 Dashboard & Reports

Generate an interactive HTML dashboard:

```bash
python cli.py report
```

The dashboard includes:
- Test execution summary (pass rate, total tests)
- Feature coverage breakdown
- Bug severity distribution
- Failed test details with RCA
- Historical trends

Reports are saved to `reports/html/dashboard.html`.

## 🎨 Test Data Generation

Use `DataFactory` for dynamic test data generation:

```python
from core.data_factory import DataFactory

factory = DataFactory()

# Valid data
factory.email("valid")          # jane.doe@example.com
factory.password("strong")      # T3st!xZ9#vQ2

# Edge cases
factory.email("xss")            # <script>alert(1)</script>@x.com
factory.email("sql")            # ' OR 1=1 --@x.com
factory.email("long")           # 200+ character email

# Get all variants
factory.variants("email")       # List of 15+ email test cases
```

Built-in variants: `valid`, `invalid`, `xss`, `sql`, `unicode`, `boundary`, `empty`, `null`

## 🔍 Root Cause Analysis (RCA)

The RCA engine matches failures against pre-generated patterns:

```json
{
  "error_pattern": "500 Internal Server Error on login",
  "likely_cause": "DB connection failure or missing env variable",
  "suggested_fix": "Check server logs. Verify DB_URL is set."
}
```

Add patterns to `data/rca_patterns/{feature}_rca_patterns.json`.

## 📝 Test Markers

Use pytest markers to organize test runs:

```python
@pytest.mark.smoke
@pytest.mark.api
def test_critical_path():
    pass
```

Available markers:
- `api` - API-level tests
- `ui` - UI/browser tests
- `smoke` - Smoke test subset
- `regression` - Full regression suite
- `security` - Security tests (XSS, SQL injection)
- `performance` - Performance/load tests

## 🤝 Contributing

1. Add new features by creating JSON files in `data/features/`
2. Extend core modules in `core/` for framework enhancements
3. Add integrations in `integrations/` for new bug trackers
4. Update RCA patterns in `data/rca_patterns/` as you discover issues

## 📄 License

[Your License Here]

## 🙋 Support

- Report issues via GitHub Issues
- For questions, see the [Wiki](wiki-url)
- Enterprise support: contact@example.com

---

**Built with ❤️ using AI assistance, running offline for production reliability.**

"""
cli.py — Single entry point for the AI-Assisted QA Automation Framework.
No AI dependency at runtime — all data was generated offline.

Commands:
  python cli.py list                              List all discovered features
  python cli.py generate --feature=contacts       Scaffold JSON data for a new feature
  python cli.py generate --feature=contacts \\
                --from-spec=openapi.yaml          Generate from OpenAPI spec
  python cli.py run --feature=login               Run tests for one feature
  python cli.py run --all --env=staging           Run all features against staging
  python cli.py run --scope=api                   Run only API tests for all features
  python cli.py report                            Build HTML dashboard
  python cli.py validate --spec=openapi.yaml      Check spec coverage vs test data
  python cli.py bugs                              Summarize all filed bug reports
  python cli.py bugs --reset-dedup                Clear the dedup hash index
"""

import json
import os
import subprocess
import sys

import click
from dotenv import load_dotenv

# Load .env before anything else
load_dotenv()

from core.feature_registry import FeatureRegistry
from core.dashboard import DashboardGenerator
from core.bug_dedup import BugDedup

FEATURES_DIR = os.path.join(os.path.dirname(__file__), "data", "features")
REPORTS_DIR  = os.path.join(os.path.dirname(__file__), "reports")


# ── CLI group ──────────────────────────────────────────────────────────────────

@click.group()
def cli():
    """AI-Assisted QA Automation Framework — offline-ready, production-grade."""
    pass


# ── list ───────────────────────────────────────────────────────────────────────

@cli.command("list")
def list_features():
    """List all discovered features and their available data files."""
    registry = FeatureRegistry()
    features = registry.discover_all()

    if not features:
        click.echo("No features found in data/features/. Run: python cli.py generate --feature=<name>")
        return

    click.echo(f"\n{'Feature':<20} {'API Data':<10} {'UI Config':<10} {'Test Cases':<12} {'RCA Patterns'}")
    click.echo("-" * 70)
    for feat in features:
        manifest   = registry.load_manifest(feat)
        has_api    = "yes" if registry.has_api_data(feat) else "-"
        has_ui     = "yes" if registry.has_ui_config(feat) else "-"
        cases      = len(registry.load_test_cases(feat))
        patterns   = len(registry.load_rca_patterns(feat))
        name       = manifest.get("display_name", feat)
        click.echo(f"{name:<20} {has_api:<10} {has_ui:<10} {cases:<12} {patterns}")

    click.echo(f"\nTotal: {len(features)} feature(s)\n")


# ── generate ───────────────────────────────────────────────────────────────────

@cli.command("generate")
@click.option("--feature", required=True, help="Feature name (e.g. contacts, broadcasts)")
@click.option("--from-spec", "spec_path", default=None, help="Path to OpenAPI YAML/JSON spec")
@click.option("--overwrite", is_flag=True, default=False, help="Overwrite existing files")
def generate(feature: str, spec_path: str, overwrite: bool):
    """Scaffold JSON test data for a new feature."""
    feature_dir = os.path.join(FEATURES_DIR, feature)
    os.makedirs(feature_dir, exist_ok=True)

    if spec_path:
        # Generate from OpenAPI spec
        click.echo(f"Parsing spec: {spec_path}")
        try:
            from core.spec_parser import SpecParser
            parser   = SpecParser(spec_path)
            features = parser.extract_features()

            if feature not in features:
                click.echo(
                    f"Feature '{feature}' not found in spec tags. "
                    f"Available: {', '.join(features.keys())}"
                )
                available = list(features.keys())
                if not available:
                    click.echo("No features extracted from spec.")
                    return
                # Use first available if exact match not found
                feature_data = list(features.values())[0]
                click.echo(f"Using first extracted feature: {available[0]}")
            else:
                feature_data = features[feature]

            api_data_path = os.path.join(feature_dir, "api_data.json")
            if not os.path.exists(api_data_path) or overwrite:
                with open(api_data_path, "w", encoding="utf-8") as f:
                    json.dump(feature_data, f, indent=2)
                click.echo(f"  Created: {api_data_path} ({len(feature_data['test_scenarios'])} scenarios)")
            else:
                click.echo(f"  Skipped (exists): {api_data_path} — use --overwrite to replace")

        except FileNotFoundError:
            click.echo(f"Spec file not found: {spec_path}", err=True)
            sys.exit(1)
        except Exception as e:
            click.echo(f"Spec parsing failed: {e}", err=True)
            sys.exit(1)

    # Always scaffold remaining files
    scaffold = FeatureRegistry.scaffold_files(feature)
    files_written = 0

    for filename, content in scaffold.items():
        if filename == "api_data.json" and spec_path:
            continue  # Already written from spec above
        path = os.path.join(feature_dir, filename)
        if not os.path.exists(path) or overwrite:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(content, f, indent=2)
            click.echo(f"  Created: {path}")
            files_written += 1
        else:
            click.echo(f"  Skipped (exists): {path}")

    click.echo(f"\nFeature '{feature}' ready in data/features/{feature}/")
    click.echo("Next step: fill in test_cases.json and rca_patterns.json with feature-specific data.\n")


# ── run ────────────────────────────────────────────────────────────────────────

@cli.command("run")
@click.option("--feature",  default=None, help="Single feature to test (e.g. login)")
@click.option("--all",      "run_all", is_flag=True, default=False, help="Run all features")
@click.option("--env",      default=None, help="Environment: local / staging / production / ci")
@click.option("--scope",    default="both", type=click.Choice(["api", "ui", "both"]), help="Test scope")
@click.option("--headless", default=None, type=bool, help="Override headless mode for UI tests")
@click.option("--markers",  default=None, help="pytest -m marker expression")
@click.option("--verbose",  "-v", is_flag=True, default=False)
def run(feature, run_all, env, scope, headless, markers, verbose):
    """Run tests for one or all features."""
    if not feature and not run_all:
        click.echo("Specify --feature=<name> or --all", err=True)
        sys.exit(1)

    # Load environment config
    _load_env_config(env)

    # Override headless
    if headless is not None:
        os.environ["HEADLESS"] = "true" if headless else "false"

    exit_codes = []

    if scope in ("api", "both"):
        code = _run_pytest(
            path="tests/api/test_runner.py",
            feature=feature,
            extra_args=_build_pytest_args(feature, markers, verbose, report_suffix="api"),
        )
        exit_codes.append(code)

    if scope in ("ui", "both"):
        code = _run_pytest(
            path="tests/ui/test_runner.py",
            feature=feature,
            extra_args=_build_pytest_args(feature, markers, verbose, report_suffix="ui"),
        )
        exit_codes.append(code)

    # Build dashboard after every run
    click.echo("\nGenerating dashboard...")
    _build_dashboard()

    # Exit with non-zero if any pytest run failed
    sys.exit(max(exit_codes) if exit_codes else 0)


# ── report ─────────────────────────────────────────────────────────────────────

@cli.command("report")
@click.option("--open", "open_browser", is_flag=True, default=False, help="Open in browser after build")
def report(open_browser: bool):
    """Build HTML dashboard from all test run data."""
    path = _build_dashboard()
    if open_browser:
        import webbrowser
        webbrowser.open(f"file://{os.path.abspath(path)}")


# ── validate ───────────────────────────────────────────────────────────────────

@cli.command("validate")
@click.option("--spec", "spec_path", required=True, help="Path to OpenAPI YAML/JSON spec")
@click.option("--feature", default=None, help="Limit check to one feature")
def validate(spec_path: str, feature: str):
    """Check how much of the OpenAPI spec is covered by existing test data."""
    try:
        from core.spec_parser import SpecParser
        parser    = SpecParser(spec_path)
        endpoints = parser.list_endpoints()
        total     = len(endpoints)
    except Exception as e:
        click.echo(f"Failed to parse spec: {e}", err=True)
        sys.exit(1)

    # Collect tested endpoints from api_data.json files
    registry = FeatureRegistry()
    features = [feature] if feature else registry.discover_all()
    tested: set[str] = set()

    for feat in features:
        try:
            data = registry.load_api_data(feat)
            ep   = data.get("endpoint", "")
            meth = data.get("method", "")
            if ep and meth:
                tested.add(f"{meth} {ep}")
        except FileNotFoundError:
            pass

    report_data = parser.coverage_report(list(tested))

    click.echo(f"\n{'='*50}")
    click.echo(f"Spec Coverage Report — {spec_path}")
    click.echo(f"{'='*50}")
    click.echo(f"  Total endpoints : {report_data['total']}")
    click.echo(f"  Covered         : {report_data['covered']}")
    click.echo(f"  Uncovered       : {report_data['uncovered']}")
    click.echo(f"  Coverage        : {report_data['percentage']}%")

    if report_data["uncovered_list"]:
        click.echo(f"\nUncovered endpoints:")
        for ep in report_data["uncovered_list"]:
            click.echo(f"  - {ep}")
        click.echo(f"\nRun 'python cli.py generate --feature=<name> --from-spec={spec_path}' to add them.\n")
    else:
        click.echo("\nAll spec endpoints are covered.\n")


# ── bugs ───────────────────────────────────────────────────────────────────────

@cli.command("bugs")
@click.option("--feature",     default=None, help="Filter by feature name")
@click.option("--severity",    default=None, type=click.Choice(["P0","P1","P2","P3"]), help="Filter by severity")
@click.option("--reset-dedup", is_flag=True, default=False, help="Clear the dedup hash index (start fresh)")
def bugs(feature, severity, reset_dedup):
    """Show summary of all filed bug reports."""
    if reset_dedup:
        BugDedup().reset()
        click.echo("Dedup index cleared. All bugs will be re-filed on next run.")
        return

    bugs_dir = os.path.join(REPORTS_DIR, "bugs")
    if not os.path.exists(bugs_dir):
        click.echo("No bug reports found yet.")
        return

    import glob
    all_bugs = []
    for path in sorted(glob.glob(os.path.join(bugs_dir, "bug_*.json"))):
        with open(path, encoding="utf-8") as f:
            try:
                all_bugs.append(json.load(f))
            except json.JSONDecodeError:
                pass

    # Filter
    if feature:
        all_bugs = [b for b in all_bugs if b.get("feature","").lower() == feature.lower()]
    if severity:
        all_bugs = [b for b in all_bugs if b.get("severity") == severity]

    if not all_bugs:
        click.echo("No bugs match the filter.")
        return

    # Summary
    counts = {"P0": 0, "P1": 0, "P2": 0, "P3": 0}
    for b in all_bugs:
        sev = b.get("severity", "P3")
        counts[sev] = counts.get(sev, 0) + 1

    click.echo(f"\n{'='*60}")
    click.echo(f"Bug Report Summary ({len(all_bugs)} total)")
    click.echo(f"{'='*60}")
    click.echo(f"  P0 Critical : {counts['P0']}")
    click.echo(f"  P1 High     : {counts['P1']}")
    click.echo(f"  P2 Medium   : {counts['P2']}")
    click.echo(f"  P3 Low      : {counts['P3']}")
    click.echo(f"\n{'Sev':<6} {'Feature':<16} {'Title'}")
    click.echo("-" * 60)
    for b in sorted(all_bugs, key=lambda x: x.get("severity","P3")):
        click.echo(f"  {b.get('severity','?'):<4} {b.get('feature','?'):<16} {b.get('title','')[:55]}")
    click.echo()


# ── Private helpers ────────────────────────────────────────────────────────────

def _load_env_config(env: str):
    """Load environment-specific config from config/environments.json into os.environ."""
    if not env:
        env = os.getenv("ENV", "local")
    config_path = os.path.join(os.path.dirname(__file__), "config", "environments.json")
    if not os.path.exists(config_path):
        return
    with open(config_path, encoding="utf-8") as f:
        configs = json.load(f)
    env_cfg = configs.get(env, {})
    for key, val in env_cfg.items():
        if key.startswith("_"):
            continue
        env_key = key.upper()
        if env_key not in os.environ:  # Don't override explicit env vars
            os.environ[env_key] = str(val)
    click.echo(f"Environment: {env} (BASE_URL={os.environ.get('BASE_URL','')})")


def _build_pytest_args(feature: str, markers: str, verbose: bool, report_suffix: str) -> list[str]:
    """Build the pytest argument list."""
    args = [
        f"--html=reports/html/{report_suffix}-report.html",
        "--self-contained-html",
        f"--json-report-file=reports/html/{report_suffix}-report.json",
        "--json-report",
    ]
    if feature:
        args += ["--feature", feature]
    if markers:
        args += ["-m", markers]
    if verbose:
        args.append("-v")
    return args


def _run_pytest(path: str, feature: str, extra_args: list) -> int:
    """Run pytest as a subprocess and return the exit code."""
    cmd = [sys.executable, "-m", "pytest", path] + extra_args
    click.echo(f"\nRunning: {' '.join(cmd)}")
    os.makedirs("reports/bugs", exist_ok=True)
    os.makedirs("reports/html", exist_ok=True)
    result = subprocess.run(cmd)
    return result.returncode


def _build_dashboard() -> str:
    """Build the HTML dashboard and return its path."""
    gen  = DashboardGenerator()
    path = gen.build()
    click.echo(f"Dashboard: {path}")
    return path


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli()

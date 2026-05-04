from __future__ import annotations

import argparse
import sys
from pathlib import Path

from agents.analyzer import AnalyzerAgent
from agents.executor import ExecutorAgent
from agents.test_generator import TestGeneratorAgent
from utils.config import load_settings
from utils.llm import LLMClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Auto Test Agent: analyze Python code, generate pytest tests, and execute them."
    )
    parser.add_argument(
        "--target",
        type=str,
        default="sample_code",
        help="Python file or directory to analyze. Default: sample_code",
    )
    parser.add_argument(
        "--tests-dir",
        type=str,
        default="tests",
        help="Directory where generated tests are written. Default: tests",
    )
    parser.add_argument(
        "--reports-dir",
        type=str,
        default="reports",
        help="Directory where test reports are written. Default: reports",
    )
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Use OpenAI if OPENAI_API_KEY is configured. Without a key, falls back to local heuristics.",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Force local AST heuristic generator even if OPENAI_API_KEY exists.",
    )
    parser.add_argument(
        "--skip-run",
        action="store_true",
        help="Only generate tests; do not run pytest.",
    )
    parser.add_argument(
        "--coverage",
        action="store_true",
        help="Run pytest with coverage report.",
    )
    parser.add_argument(
        "--max-files",
        type=int,
        default=30,
        help="Maximum number of Python files to analyze when target is a directory.",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    project_root = Path.cwd()
    target = (project_root / args.target).resolve()
    tests_dir = (project_root / args.tests_dir).resolve()
    reports_dir = (project_root / args.reports_dir).resolve()

    if not target.exists():
        print(f"❌ Target not found: {target}")
        return 2

    settings = load_settings(project_root)
    llm = LLMClient(settings)
    use_llm = args.use_llm and not args.no_llm

    analyzer = AnalyzerAgent()
    generator = TestGeneratorAgent(llm=llm, use_llm=use_llm)
    executor = ExecutorAgent()

    files = analyzer.discover_python_files(target, max_files=args.max_files)
    if not files:
        print("❌ No Python source files found to analyze.")
        return 2

    print("🚀 Auto Test Agent started")
    print(f"📁 Project root: {project_root}")
    print(f"🎯 Target: {target}")
    print(f"🧠 LLM enabled: {use_llm and llm.available}")
    if use_llm and not llm.available:
        print("⚠️  OPENAI_API_KEY not found. Falling back to local AST heuristic generator.")

    generated_count = 0
    for file_path in files:
        print(f"\n🔍 Analyzer Agent scanning: {file_path.relative_to(project_root)}")
        analysis = analyzer.analyze_file(file_path, project_root)
        print(f"   Functions: {len(analysis.functions)} | Risks: {len(analysis.risks)}")

        print("🧪 Test Generator Agent creating pytest file...")
        generated = generator.generate(analysis, project_root, tests_dir)
        generated_count += 1
        mode = "LLM" if generated.used_llm else "local heuristic"
        print(f"   Generated: {generated.test_file.relative_to(project_root)} ({mode})")

    print(f"\n✅ Generated {generated_count} test file(s).")

    if args.skip_run:
        print("⏭️  Skipped test execution by request.")
        return 0

    print("\n▶️ Executor Agent running pytest...")
    result = executor.run(project_root, tests_dir, reports_dir, coverage=args.coverage)
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    print(f"📝 Report saved: {result.report_path.relative_to(project_root)}")

    if result.passed:
        print("🎉 All generated tests passed.")
        return 0

    print("❌ Some tests failed. Review the report and feed failures into a repair agent.")
    return result.return_code


if __name__ == "__main__":
    raise SystemExit(main())

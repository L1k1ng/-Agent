from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

from agents.analyzer import CodeFileAnalysis, FunctionInfo
from utils.llm import LLMClient, extract_python_code


@dataclass
class GeneratedTest:
    source_file: Path
    test_file: Path
    code: str
    used_llm: bool


class TestGeneratorAgent:
    """Generate pytest files with an LLM first, and local heuristics as fallback."""

    def __init__(self, llm: LLMClient | None = None, use_llm: bool = True) -> None:
        self.llm = llm
        self.use_llm = use_llm

    def generate(self, analysis: CodeFileAnalysis, project_root: Path, tests_dir: Path) -> GeneratedTest:
        source = analysis.path.read_text(encoding="utf-8")
        code = ""
        used_llm = False

        if self.use_llm and self.llm and self.llm.available:
            prompt = self._build_prompt(source, analysis)
            response = self.llm.ask(prompt)
            code = extract_python_code(response)
            if self._looks_like_pytest(code):
                used_llm = True
            else:
                code = ""

        if not code:
            code = self._fallback_generate(analysis)

        tests_dir.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^a-zA-Z0-9_]+", "_", analysis.module_name)
        test_file = tests_dir / f"test_generated_{safe_name}.py"
        test_file.write_text(code, encoding="utf-8")
        return GeneratedTest(analysis.path, test_file, code, used_llm)

    @staticmethod
    def _build_prompt(source: str, analysis: CodeFileAnalysis) -> str:
        return f"""
Generate a complete pytest test file for the Python module below.

Constraints:
- Return ONLY Python code. No markdown, no explanation.
- Import the target module as: import {analysis.module_name} as target
- Cover nominal cases, edge cases, branch cases, and expected exceptions.
- Do not mock internal implementation unless necessary.
- Do not import unavailable packages except pytest and standard library.
- Keep tests deterministic and fast.

Analysis:
{analysis.to_prompt_text()}

Source code:
{source}
""".strip()

    @staticmethod
    def _looks_like_pytest(code: str) -> bool:
        return "def test_" in code and ("import pytest" in code or "pytest" in code or "import " in code)

    def _fallback_generate(self, analysis: CodeFileAnalysis) -> str:
        lines: list[str] = [
            "from __future__ import annotations",
            "",
            "import pytest",
            f"import {analysis.module_name} as target",
            "",
            "",
            "def test_module_imports_successfully():",
            "    assert target is not None",
            "",
        ]

        for fn in analysis.functions:
            lines.extend(self._fallback_for_function(fn))

        return "\n".join(lines).rstrip() + "\n"

    def _fallback_for_function(self, fn: FunctionInfo) -> list[str]:
        name = fn.name
        lower = name.lower()
        lines: list[str] = []

        if lower == "add" or lower.startswith("add_"):
            lines += [
                f"def test_{name}_adds_numbers():",
                f"    assert target.{name}(2, 3) == 5",
                f"    assert target.{name}(-1, 1) == 0",
                "",
            ]
        elif "divide" in lower:
            lines += [
                f"def test_{name}_divides_numbers():",
                f"    assert target.{name}(10, 2) == 5",
                f"    assert target.{name}(-9, 3) == -3",
                "",
                f"def test_{name}_raises_on_zero_denominator():",
                "    with pytest.raises(ValueError):",
                f"        target.{name}(1, 0)",
                "",
            ]
        elif lower in {"clamp", "clip"} or "clamp" in lower:
            lines += [
                f"def test_{name}_returns_value_inside_bounds():",
                f"    assert target.{name}(5, 0, 10) == 5",
                "",
                f"def test_{name}_returns_minimum_when_value_too_low():",
                f"    assert target.{name}(-1, 0, 10) == 0",
                "",
                f"def test_{name}_returns_maximum_when_value_too_high():",
                f"    assert target.{name}(11, 0, 10) == 10",
                "",
                f"def test_{name}_raises_when_minimum_greater_than_maximum():",
                "    with pytest.raises(ValueError):",
                f"        target.{name}(5, 10, 0)",
                "",
            ]
        elif lower.startswith("is_") or lower.startswith("has_") or lower.startswith("can_"):
            sample_true, sample_false = self._boolean_samples(lower)
            lines += [
                f"def test_{name}_boolean_cases():",
                f"    assert target.{name}({sample_true}) is True",
                f"    assert target.{name}({sample_false}) is False",
                "",
            ]
        elif fn.args:
            args = ", ".join(self._sample_args(fn))
            lines += [
                f"def test_{name}_smoke():",
                f"    result = target.{name}({args})",
                "    assert result is not None",
                "",
            ]
        else:
            lines += [
                f"def test_{name}_smoke():",
                f"    result = target.{name}()",
                "    assert result is not None",
                "",
            ]

        for exc in fn.raises:
            # Avoid duplicating well-known exception tests already generated above.
            if "divide" in lower or "clamp" in lower:
                continue
            args = ", ".join(self._invalid_args(fn))
            lines += [
                f"def test_{name}_raises_{exc.lower()}_on_invalid_input():",
                f"    with pytest.raises({exc}):",
                f"        target.{name}({args})",
                "",
            ]

        return lines

    @staticmethod
    def _sample_args(fn: FunctionInfo) -> list[str]:
        samples = []
        for arg in fn.args:
            lowered = arg.lower()
            if any(word in lowered for word in ["name", "text", "path", "key"]):
                samples.append("'sample'")
            elif any(word in lowered for word in ["items", "values", "numbers", "list"]):
                samples.append("[1, 2, 3]")
            elif any(word in lowered for word in ["flag", "enabled"]):
                samples.append("True")
            else:
                samples.append("1")
        return samples

    @staticmethod
    def _invalid_args(fn: FunctionInfo) -> list[str]:
        if not fn.args:
            return []
        return ["None" for _ in fn.args]

    @staticmethod
    def _boolean_samples(name: str) -> tuple[str, str]:
        if "even" in name:
            return "2", "3"
        return "1", "0"

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class FunctionInfo:
    name: str
    args: list[str]
    lineno: int
    raises: list[str] = field(default_factory=list)
    branches: int = 0
    returns: int = 0
    docstring: str | None = None


@dataclass
class CodeFileAnalysis:
    path: Path
    module_name: str
    functions: list[FunctionInfo]
    classes: list[str]
    imports: list[str]
    risks: list[str]
    suggested_tests: list[str]

    def to_prompt_text(self) -> str:
        function_lines = []
        for fn in self.functions:
            function_lines.append(
                f"- {fn.name}({', '.join(fn.args)}), line={fn.lineno}, "
                f"raises={fn.raises or []}, branches={fn.branches}, returns={fn.returns}"
            )
        return "\n".join(
            [
                f"File: {self.path}",
                f"Module: {self.module_name}",
                f"Classes: {', '.join(self.classes) or 'None'}",
                "Functions:",
                *(function_lines or ["- None"]),
                "Risks:",
                *(f"- {risk}" for risk in self.risks),
                "Suggested tests:",
                *(f"- {item}" for item in self.suggested_tests),
            ]
        )


class AnalyzerAgent:
    """Analyze Python source code using AST and emit test-oriented metadata."""

    def analyze_file(self, path: Path, project_root: Path) -> CodeFileAnalysis:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        module_name = self._module_name(path, project_root)

        functions: list[FunctionInfo] = []
        classes: list[str] = []
        imports: list[str] = []
        risks: list[str] = []
        suggested_tests: list[str] = []

        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                imports.append(self._format_import(node))
            elif isinstance(node, ast.ClassDef):
                classes.append(node.name)
            elif isinstance(node, ast.FunctionDef):
                args = [arg.arg for arg in node.args.args if arg.arg != "self"]
                fn = FunctionInfo(
                    name=node.name,
                    args=args,
                    lineno=node.lineno,
                    raises=self._raised_exceptions(node),
                    branches=self._branch_count(node),
                    returns=sum(isinstance(child, ast.Return) for child in ast.walk(node)),
                    docstring=ast.get_docstring(node),
                )
                functions.append(fn)

        for fn in functions:
            suggested_tests.extend(self._suggest_for_function(fn))
            if fn.raises:
                risks.append(f"Function {fn.name} has exception paths: {', '.join(fn.raises)}")
            if fn.branches:
                risks.append(f"Function {fn.name} has {fn.branches} branch(es); cover true/false paths")
            if any(keyword in fn.name.lower() for keyword in ["divide", "parse", "load", "read", "open"]):
                risks.append(f"Function {fn.name} may need invalid-input and failure-mode tests")

        if not functions:
            risks.append("No top-level functions found; consider class-level or integration tests")
            suggested_tests.append("Add import smoke test to ensure module loads successfully")

        return CodeFileAnalysis(
            path=path,
            module_name=module_name,
            functions=functions,
            classes=classes,
            imports=imports,
            risks=sorted(set(risks)),
            suggested_tests=sorted(set(suggested_tests)),
        )

    def discover_python_files(self, target: Path, max_files: int = 30) -> list[Path]:
        if target.is_file():
            return [target] if target.suffix == ".py" and not target.name.startswith("test_") else []

        ignored = {".venv", "venv", "__pycache__", ".git", "tests", "htmlcov"}
        files = []
        for path in target.rglob("*.py"):
            if any(part in ignored for part in path.parts):
                continue
            if path.name.startswith("test_"):
                continue
            files.append(path)
        return sorted(files)[:max_files]

    @staticmethod
    def _module_name(path: Path, project_root: Path) -> str:
        rel = path.resolve().relative_to(project_root.resolve())
        parts = list(rel.with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        return ".".join(parts)

    @staticmethod
    def _format_import(node: ast.AST) -> str:
        if isinstance(node, ast.Import):
            return ", ".join(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names = ", ".join(alias.name for alias in node.names)
            return f"from {module} import {names}"
        return ""

    @staticmethod
    def _raised_exceptions(node: ast.FunctionDef) -> list[str]:
        raised: list[str] = []
        for child in ast.walk(node):
            if isinstance(child, ast.Raise) and child.exc:
                exc = child.exc
                if isinstance(exc, ast.Call):
                    exc = exc.func
                if isinstance(exc, ast.Name):
                    raised.append(exc.id)
                elif isinstance(exc, ast.Attribute):
                    raised.append(exc.attr)
                else:
                    raised.append("Exception")
        return sorted(set(raised))

    @staticmethod
    def _branch_count(node: ast.FunctionDef) -> int:
        branch_types = (ast.If, ast.For, ast.While, ast.Try, ast.BoolOp, ast.IfExp, ast.Match)
        return sum(isinstance(child, branch_types) for child in ast.walk(node))

    @staticmethod
    def _suggest_for_function(fn: FunctionInfo) -> list[str]:
        name = fn.name.lower()
        suggestions = [f"Test nominal behavior for {fn.name}"]
        if fn.args:
            suggestions.append(f"Test boundary/invalid arguments for {fn.name}: {', '.join(fn.args)}")
        if "divide" in name or "ratio" in name:
            suggestions.append(f"Test zero denominator behavior for {fn.name}")
        if any(word in name for word in ["parse", "load", "read", "open"]):
            suggestions.append(f"Test malformed input and missing resource behavior for {fn.name}")
        if any(word in name for word in ["is_", "has_", "can_"]):
            suggestions.append(f"Test boolean true and false cases for {fn.name}")
        if fn.raises:
            suggestions.append(f"Assert expected exceptions for {fn.name}: {', '.join(fn.raises)}")
        if fn.branches:
            suggestions.append(f"Cover all branch paths in {fn.name}")
        return suggestions

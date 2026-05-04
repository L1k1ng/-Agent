from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class TestRunResult:
    command: list[str]
    return_code: int
    stdout: str
    stderr: str
    report_path: Path
    json_path: Path

    @property
    def passed(self) -> bool:
        return self.return_code == 0


class ExecutorAgent:
    """Run generated tests and persist execution reports."""

    def run(
        self,
        project_root: Path,
        tests_dir: Path,
        reports_dir: Path,
        coverage: bool = False,
    ) -> TestRunResult:
        reports_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = reports_dir / f"pytest_report_{timestamp}.txt"
        json_path = reports_dir / f"pytest_report_{timestamp}.json"

        command = [sys.executable, "-m", "pytest", str(tests_dir), "-q"]
        if coverage:
            command = [
                sys.executable,
                "-m",
                "pytest",
                str(tests_dir),
                "-q",
                "--cov",
                ".",
                "--cov-report=term-missing",
            ]

        env = os.environ.copy()
        env["PYTHONPATH"] = str(project_root) + os.pathsep + env.get("PYTHONPATH", "")

        proc = subprocess.run(
            command,
            cwd=project_root,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )

        result = TestRunResult(
            command=command,
            return_code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            report_path=report_path,
            json_path=json_path,
        )

        report_text = (
            f"Command: {' '.join(command)}\n"
            f"Return code: {proc.returncode}\n\n"
            f"===== STDOUT =====\n{proc.stdout}\n"
            f"===== STDERR =====\n{proc.stderr}\n"
        )
        report_path.write_text(report_text, encoding="utf-8")

        json_payload = asdict(result)
        json_payload["report_path"] = str(report_path)
        json_payload["json_path"] = str(json_path)
        json_path.write_text(json.dumps(json_payload, ensure_ascii=False, indent=2), encoding="utf-8")

        return result

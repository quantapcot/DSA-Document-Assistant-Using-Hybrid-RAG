"""Local validation for trusted Golden programs and cases."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from .schemas import SupportedLanguage
from .seed_manifest import GoldenBank, SeedError


class ToolchainBlocked(SeedError):
    """A required local validation tool could not run."""


_PROCESS_ENV = {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL"}


def _run(command: list[str], directory: Path, *, label: str, timeout: int, stdin: bytes = b"") -> bytes:
    try:
        result = subprocess.run(
            command,
            cwd=directory,
            env={key: value for key, value in os.environ.items() if key.upper() in _PROCESS_ENV},
            input=stdin,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except OSError:
        raise ToolchainBlocked(f"{label}: executable could not start.") from None
    except subprocess.TimeoutExpired:
        raise SeedError(f"{label}: timed out after {timeout} seconds.") from None
    if result.returncode:
        raise SeedError(f"{label}: exited with code {result.returncode}.")
    return result.stdout


def validate_golden_programs(bank: GoldenBank, *, cxx: str = "g++", starters: bool = False) -> int:
    """Check every reference case, or run one public input against each trusted starter."""
    compiler = shutil.which(cxx)
    if compiler is None or not sys.executable:
        raise ToolchainBlocked("Python 3 and a C++17/20/23 compiler are required.")
    compiler = str(Path(compiler).resolve())
    python = str(Path(sys.executable).resolve())
    runs = 0
    with TemporaryDirectory(prefix="practice-golden-") as temp_dir:
        directory = Path(temp_dir)
        probe = directory / "probe.cpp"
        probe.write_text("int main() {}\n", encoding="utf-8")
        for standard in ("c++17", "c++20", "c++23"):
            label = f"{standard} toolchain probe"
            try:
                _run([compiler, f"-std={standard}", "-pedantic-errors", "-fsyntax-only", str(probe)],
                     directory, label=label, timeout=10)
            except SeedError:
                raise ToolchainBlocked(f"{label} failed.") from None
        kind = "starter" if starters else "reference"
        for problem in bank.problems:
            for solution in problem.languages:
                language = solution.language.value
                label = f"{problem.public.slug} {language} {kind}"
                source = solution.starter_source if starters else solution.reference_source
                if solution.language == SupportedLanguage.PYTHON3:
                    path = directory / "solution.py"
                    path.write_text(source, encoding="utf-8", newline="\n")
                    command = [python, "-I", "-B", str(path)]
                else:
                    path = directory / "solution.cpp"
                    path.write_text(source, encoding="utf-8", newline="\n")
                    executable = directory / f"{problem.public.slug}-{language}{'.exe' if os.name == 'nt' else ''}"
                    standard = f"c++{language[3:]}"
                    _run(
                        [compiler, f"-std={standard}", "-pedantic-errors", "-O2", str(path), "-o", str(executable)],
                        directory, label=f"{label} compilation", timeout=60,
                    )
                    command = [str(executable)]
                for case in problem.cases[:1] if starters else problem.cases:
                    case_label = f"{label} {case.visibility} #{case.position}"
                    stdout = _run(command, directory, label=case_label, timeout=5, stdin=case.stdin.encode("utf-8"))
                    if not starters and stdout.split() != case.expected_stdout.encode("utf-8").split():
                        raise SeedError(f"{case_label}: output differs under the tokens checker.")
                    runs += 1
    return runs

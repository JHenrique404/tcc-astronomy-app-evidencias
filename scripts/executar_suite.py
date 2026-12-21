"""Reproduz a suite original com cobertura restrita ao codigo de producao.

Uso: python executar_suite.py CAMINHO_DO_REPOSITORIO DIRETORIO_DE_SAIDA
Requer pytest e pytest-cov nas versoes registradas no relatorio.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime, timezone

sys.stdout.reconfigure(encoding="utf-8")


def main():
    root = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2]).resolve()
    assert (root / "pytest.ini").is_file(), "Repositorio incorreto"
    output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "PYTHONPATH": str(Path(__file__).resolve().parent),
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "TCC_NETWORK_REPORT": str(output / "rede-suite.json"),
        "COVERAGE_FILE": str(output / ".coverage"),
        "PYTHONIOENCODING": "utf-8",
    })
    cmd = [sys.executable, "-m", "pytest", "-o", "addopts=",
           "-p", "pytest_cov.plugin", "-p", "bloqueio_rede",
           "--cov=core", "--cov=utils", "--cov=services", "--cov-branch",
           "--cov-report=term-missing",
           "--cov-report=xml:" + str(output / "cobertura.xml"),
           "--cov-report=json:" + str(output / "cobertura.json"),
           "--cov-report=html:" + str(output / "htmlcov"),
           "--junitxml=" + str(output / "testes-junit.xml"), "-q"]
    start = time.perf_counter()
    run = subprocess.run(cmd, cwd=root, env=env, capture_output=True,
                         text=True, encoding="utf-8", errors="replace")
    (output / "testes-saida.txt").write_text(
        run.stdout + "\nSTDERR\n" + run.stderr, encoding="utf-8")
    (output / "execucao-suite.json").write_text(json.dumps({
        "command": cmd, "cwd": str(root), "exit_code": run.returncode,
        "wall_seconds": time.perf_counter() - start,
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "env_overrides": {k: env[k] for k in (
            "PYTHONPATH", "PYTEST_DISABLE_PLUGIN_AUTOLOAD",
            "TCC_NETWORK_REPORT", "COVERAGE_FILE")},
    }, indent=2), encoding="utf-8")
    print(run.stdout)
    print(run.stderr)
    return run.returncode


if __name__ == "__main__":
    raise SystemExit(main())

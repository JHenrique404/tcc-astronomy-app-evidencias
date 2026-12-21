"""Reproduz a avaliação a partir de um arquivo git archive verificado."""
import argparse
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_files(root, expected):
    return [name for name, checksum in expected.items()
            if not (root / name).resolve().is_relative_to(root)
            or digest((root / name).read_bytes()) != checksum]


def extract(path, manifest, destination):
    with ZipFile(path) as archive:
        if archive.comment.strip().decode("ascii") != manifest["commit"]:
            raise ValueError("Use o arquivo gerado por git archive no commit do estudo.")
        for name, checksum in manifest["source_sha256"].items():
            contents = archive.read(name)
            target = (destination / name).resolve()
            if not target.is_relative_to(destination) or digest(contents) != checksum:
                raise ValueError(f"Fonte inválido ou divergente: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(contents)


def run(command, directory, env, log, expected_code):
    with log.open("wb") as stream:
        result = subprocess.run(command, cwd=directory, env=env, stdout=stream,
                                stderr=subprocess.STDOUT, check=False)
    if result.returncode != expected_code:
        raise RuntimeError(f"Código {result.returncode}, esperado {expected_code}: {log}")


def classname(case):
    name = case.get("classname")
    if name.endswith(".test_validacao_complementar"):
        return "test_validacao_complementar"
    return name


def outcomes(report):
    return {(classname(t), t.get("name")):
            sorted(c.tag for c in t if c.tag in {"failure", "error", "skipped"})
            for t in ElementTree.parse(report).iter("testcase")}


def verify_run(name, directory, report, network):
    reference = ROOT / "relatorios" / name
    current = outcomes(directory / report)
    if current != outcomes(reference / report):
        raise ValueError(f"{name}: IDs ou estados divergentes dos relatórios de referência.")
    attempts = load(directory / network)["attempt_count"]
    if attempts:
        raise ValueError(f"{name}: {attempts} tentativas de conexão monitoradas.")
    result = {"coletados": len(current), "aprovados": sum(not status for status in current.values()),
              "falhas": [key[1] for key, status in current.items() if "failure" in status],
              "conexoes_detectadas": attempts}
    if name != "complementar":
        actual = load(directory / "cobertura.json")["totals"]
        expected = load(reference / "cobertura.json")["totals"]
        keys = ("covered_lines", "num_statements", "covered_branches", "num_branches")
        result["cobertura"] = {key: actual[key] for key in keys}
        if any(actual[key] != expected[key] for key in keys):
            raise ValueError(f"{name}: totais de cobertura divergentes.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fontes", type=Path, help="ZIP gerado por git archive")
    parser.add_argument("saida", type=Path, help="diretório novo para cópias e relatórios")
    args = parser.parse_args()
    archive, output = args.fontes.resolve(), args.saida.resolve()
    if verify_files(ROOT, load(ROOT / "manifesto-sha256.json")["arquivos"]):
        raise ValueError("Há artefatos divergentes do manifesto do suplemento.")
    provenance = load(ROOT / "proveniencia.json")
    versions = dict(line.split("==") for line in
                    (ROOT / "dependencias-executadas.txt").read_text(encoding="utf-8-sig").splitlines() if line)
    if sys.version_info[:3] != (3, 12, 10) or any(version(name) != expected for name, expected in versions.items()):
        raise ValueError("Use CPython 3.12.10 e as dependências fixadas no arquivo do suplemento.")
    output.mkdir(parents=True, exist_ok=False)
    original, adjusted = output / "fontes-originais", output / "fontes-ajustados"
    extract(archive, provenance, original)
    extract(archive, provenance, adjusted)
    subprocess.run(["git", "apply", str(ROOT / "ajuste-testes.patch")], cwd=adjusted, check=True)
    checksums = provenance["source_sha256"]
    if verify_files(adjusted, checksums) != ["tests/test_conversions.py"]:
        raise ValueError("A alteração deve se restringir a tests/test_conversions.py.")

    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1",
               PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    control = output / "controle"
    control.mkdir()
    control_env = dict(env, PYTHONPATH=str(SCRIPTS), TCC_NETWORK_REPORT=str(control / "rede-controle.json"))
    command = [sys.executable, "-m", "pytest", "-p", "bloqueio_rede",
               str(SCRIPTS / "controle_bloqueio.py"), "-q"]
    run(command, control, control_env, control / "console.txt", 0)
    if load(control / "rede-controle.json")["attempt_count"] != 2:
        raise ValueError("O controle do bloqueador deve registrar duas tentativas.")
    results = {}
    for name, sources, code in (("original", original, 1), ("ajustada", adjusted, 0)):
        destination = output / name
        destination.mkdir()
        command = [sys.executable, str(SCRIPTS / "executar_suite.py"), str(sources), str(destination)]
        run(command, output, env, destination / "console.txt", code)
        results[name] = verify_run(name, destination, "testes-junit.xml", "rede-suite.json")
        results[name]["codigo_pytest"] = code

    comp = output / "complementar"
    comp.mkdir()
    env.update(PYTHONPATH=os.pathsep.join((str(original), str(SCRIPTS))),
               TCC_NETWORK_REPORT=str(comp / "rede-complementar.json"))
    command = [sys.executable, "-m", "pytest", "-o", "addopts=", "-p", "bloqueio_rede",
               str(SCRIPTS / "test_validacao_complementar.py"),
               f"--junitxml={comp / 'complementar-junit.xml'}", "-q", "--tb=short"]
    run(command, output, env, comp / "testes-saida.txt", 1)
    results["complementar"] = verify_run("complementar", comp, "complementar-junit.xml", "rede-complementar.json")
    results["complementar"]["codigo_pytest"] = 1
    run([sys.executable, str(SCRIPTS / "comparar_astropy.py"), str(comp)], output,
        env, comp / "oraculos-saida.txt", 0)

    if verify_files(original, checksums) or verify_files(adjusted, checksums) != ["tests/test_conversions.py"]:
        raise ValueError("Os fontes foram alterados durante a reprodução.")
    summary = {"commit": provenance["commit"], "sistema": platform.platform(),
               "python": platform.python_version(), "data_utc": datetime.now(timezone.utc).isoformat(),
               "dependencias_conferidas": len(versions), "fontes_preservados": True,
               "tentativas_registradas_no_controle": 2, "execucoes": results}
    (output / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    for name, result in results.items():
        print(f"{name}: {result['aprovados']}/{result['coletados']} aprovados, "
              f"{len(result['falhas'])} falhas, pytest {result['codigo_pytest']}")
    print(f"Reprodução conferida. Relatórios: {output}")


if __name__ == "__main__":
    main()

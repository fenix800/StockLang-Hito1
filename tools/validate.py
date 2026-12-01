"""Ejecuta la validación y registra las salidas reproducibles en evidence/."""

import io
import json
import platform
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from llvmlite import binding as llvm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.derivations import all_derivations

DEMO_OUTPUT = ['lapiz = 15', 'cuaderno = 5']
DEMO_ARGS = ['--run', '--emit-ir', 'evidence/demo.ir.json', '--emit-llvm',
             'evidence/demo.ll', '--build-native', 'build/demo_validacion']

CASES = [
    ('tokens.stock', ['--stage', 'lex', '--tokens'], 0, 'EOF'),
    ('valido.stock', [], 0, 'ANÁLISIS CORRECTO'),
    ('demo.stock', DEMO_ARGS, 0, '\n'.join(DEMO_OUTPUT)),
    ('error_lexico.stock', [], 1, 'L001'),
    ('error_sintactico.stock', [], 1, 'S001'),
    ('error_duplicado.stock', [], 1, 'E001'),
    ('error_no_declarado.stock', [], 1, 'E002'),
    ('error_condicional.stock', [], 1, 'E002'),
    ('error_stock_inicial.stock', [], 1, 'E003'),
    ('error_cantidad.stock', [], 1, 'E004'),
    ('error_ajuste_negativo.stock', [], 1, 'E005'),
    ('error_insuficiente.stock', [], 1, 'E006'),
    ('error_desbordamiento.stock', [], 1, 'E007'),
]


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def run(command):
    return subprocess.run(command, cwd=ROOT, capture_output=True, encoding='utf-8', timeout=20)


def validate_cli():
    cases = []
    for name, args, expected, marker in CASES:
        command = ['driver.py', 'examples/' + name, *args]
        completed = run([sys.executable, *command])
        cases.append(dict(file=name, command=['python', *command], expected_exit=expected,
                          observed_exit=completed.returncode, expected_output=marker,
                          ok=completed.returncode == expected and marker in completed.stdout,
                          stdout=completed.stdout, stderr=completed.stderr))

    if cases[2]['ok']:
        native = run(['./build/demo_validacion'])
        ok = native.returncode == 0 and native.stdout.splitlines() == DEMO_OUTPUT and not native.stderr
        cases.append(dict(file='demo_validacion', command=['./build/demo_validacion'],
                          expected_exit=0, observed_exit=native.returncode,
                          expected_output=DEMO_OUTPUT, ok=ok, stdout=native.stdout, stderr=native.stderr))
    else:
        cases.append(dict(file='demo_validacion', command=['./build/demo_validacion'],
                          expected_exit=0, observed_exit=None, expected_output=DEMO_OUTPUT,
                          ok=False, stdout='', stderr='No se generó el ejecutable de validación.'))
    return cases


def main():
    out = ROOT / 'evidence'
    out.mkdir(exist_ok=True)
    (ROOT / 'build').mkdir(exist_ok=True)
    (ROOT / 'docs').mkdir(exist_ok=True)
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    (out / 'pruebas.txt').write_text(stream.getvalue(), encoding='utf-8')
    cli = validate_cli()
    native = cli[-1]
    (out / 'salida_nativa.txt').write_text(native['stdout'], encoding='utf-8')
    derivations = all_derivations()
    write_json(ROOT / 'docs/derivaciones.json', derivations)
    write_json(out / 'validacion_cli.json', cli)
    summary = dict(
        timestamp_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
        platform=f'{platform.system()} {platform.machine()}', python=platform.python_version(),
        antlr_runtime=version('antlr4-python3-runtime'), llvmlite=version('llvmlite'),
        llvm='.'.join(map(str, llvm.llvm_version_info)), target=llvm.get_default_triple(),
        tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
        cli_cases=len(cli), cli_passed=sum(case['ok'] for case in cli),
        derivations=len(derivations), construction_examples=30, random_vm_programs=80,
        native_output=native['stdout'].splitlines(),
        ok=result.wasSuccessful() and all(case['ok'] for case in cli),
    )
    write_json(out / 'resumen_validacion.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

"""Demostración reproducible de la compilación y ejecución nativas."""

import shlex
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def show(*args, expected=0):
    display = ['python', *args[1:]] if args[0] == sys.executable else args
    print(f'$ {shlex.join(display)}', flush=True)
    result = subprocess.run(args, cwd=ROOT, timeout=20)
    if result.returncode != expected:
        raise SystemExit(f'Se esperaba retorno {expected}, se obtuvo {result.returncode}.')


def main():
    (ROOT / 'build').mkdir(exist_ok=True)
    show(sys.executable, 'driver.py', 'examples/demo.stock', '--run',
         '--emit-llvm', 'build/demo.ll', '--build-native', 'build/demo')
    show('./build/demo')
    show(sys.executable, 'driver.py', 'examples/error_insuficiente.stock', expected=1)


if __name__ == '__main__':
    main()

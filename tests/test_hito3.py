"""Emisión, enlace y ejecución de StockLang como programa nativo."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.compiler import analyze
from src.llvm_backend import compile_module, link_executable


ROOT = Path(__file__).resolve().parents[1]


class LiteralTests(unittest.TestCase):
    def test_very_long_declaration_reports_e003(self):
        result = analyze(f"producto a stock {'9' * 5000};", emit_ir=True)
        self.assertEqual([(e.code, e.line, e.column) for e in result.diagnostics],
                         [('E003', 1, 18)])
        self.assertEqual(result.ir, [])

    def test_very_long_expression_reports_e007(self):
        result = analyze(f"producto a stock 1;\najustar a = {'9' * 5000};", run=True)
        self.assertEqual([(e.code, e.line, e.column) for e in result.diagnostics],
                         [('E007', 2, 13)])
        self.assertIsNone(result.execution)

    def test_leading_zeros_through_the_pipeline(self):
        padding = '0' * 5000
        result = analyze(f'producto a stock {padding}8; entrada a {padding}5; mostrar a;',
                         run=True)
        self.assertTrue(result.ok, result.diagnostics)
        self.assertEqual(result.execution['output'], ['a = 13'])
        self.assertIn('store i32 8', str(compile_module(result.ir)[0]))


class NativeTests(unittest.TestCase):
    def compare(self, source, expected):
        result = analyze(source, run=True)
        self.assertTrue(result.ok, result.diagnostics)
        self.assertEqual(result.execution['output'], expected)
        self.assertEqual(result.execution['stocks'], result.final_stocks)
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / 'stocklang.o'
            link_executable(*compile_module(result.ir), executable)
            completed = subprocess.run([str(executable)], capture_output=True, text=True,
                                       timeout=10, check=True)
        self.assertEqual(completed.stdout.splitlines(), expected)
        self.assertEqual(completed.stderr, '')

    def test_demo(self):
        self.compare((ROOT / 'examples/demo.stock').read_text(encoding='utf-8'),
                     ['lapiz = 15', 'cuaderno = 5'])

    def test_no_output(self):
        self.compare('producto a stock 1;', [])

    def test_arithmetic_precedence_and_inventory_updates(self):
        self.compare('''producto a stock 100;
producto b stock 6;
ajustar a = 10 - 3 - 2 + 3 * (4 + b);
salida a b + 1;
entrada b (1 - 3) * (1 - 3);
mostrar b;
mostrar a;''', ['b = 10', 'a = 28'])

    def test_nested_branches_and_output_order(self):
        self.compare('''producto a stock 2;
mostrar a;
si a == 2 {
    si a == 0 { mostrar a; } sino { ajustar a = 7; }
    mostrar a;
} sino { ajustar a = 100; mostrar a; }
si a < 1 { mostrar a; }
si a == 7 { entrada a 1; }
mostrar a;''', ['a = 2', 'a = 7', 'a = 8'])

    def test_all_six_signed_comparators_with_both_outcomes(self):
        operands = {
            '<': ('0 - 1', '0'), '<=': ('0', '1'), '>': ('1', '0'),
            '>=': ('0', '0 - 1'), '==': ('0', '1'), '!=': ('0 - 1', '0'),
        }
        lines = ['producto a stock 0;']
        expected = []
        for index, (operator, (left_true, left_false)) in enumerate(operands.items(), start=1):
            for left, stock in ((left_true, index), (left_false, 0)):
                lines.append(f'si {left} {operator} 0 {{ ajustar a = {index}; }} '
                             'sino { ajustar a = 0; } mostrar a;')
                expected.append(f'a = {stock}')
        self.compare('\n'.join(lines), expected)

    def test_signed_limits(self):
        self.compare('''producto a stock 2147483647;
si 0 - 2147483647 - 1 < 0 { mostrar a; }
salida a 2147483647;
mostrar a;''', ['a = 2147483647', 'a = 0'])

    def test_identifiers_that_match_llvm_symbols(self):
        self.compare('''producto main stock 1;
producto printf stock 2;
producto L1 stock 3;
producto _t1 stock 4;
si main < printf { mostrar L1; } sino { mostrar _t1; }
mostrar main;
mostrar printf;''', ['L1 = 3', 'main = 1', 'printf = 2'])

    def test_llvm_ir_is_verified_and_reproducible(self):
        result = analyze('producto a stock 2; si a > 1 { mostrar a; }', emit_ir=True)
        first, _ = compile_module(result.ir)
        second, _ = compile_module(result.ir)
        self.assertEqual(str(first), str(second))
        self.assertIn('alloca i32', str(first))
        self.assertIn('icmp sgt i32', str(first))
        self.assertIn('br i1', str(first))
        self.assertIn('@printf', str(first))


class FinalCLITests(unittest.TestCase):
    def cli(self, *args, env=None):
        return subprocess.run([sys.executable, 'driver.py', *map(str, args)], cwd=ROOT,
                              capture_output=True, text=True, timeout=15, env=env)

    def test_cli_emits_json_llvm_and_native_together(self):
        with tempfile.TemporaryDirectory() as directory:
            llvm_ir = Path(directory) / 'demo.ll'
            code = Path(directory) / 'demo.json'
            executable = Path(directory) / 'demo'
            result = self.cli('examples/demo.stock', '--emit-ir', code, '--emit-llvm', llvm_ir,
                              '--build-native', executable, '--run', '--json')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['execution']['output'],
                             ['lapiz = 15', 'cuaderno = 5'])
            self.assertEqual(json.loads(code.read_text(encoding='utf-8'))[0]['op'], 'declare')
            self.assertIn('define i32 @main()', llvm_ir.read_text(encoding='utf-8'))
            executed = subprocess.run([str(executable)], capture_output=True, text=True,
                                      timeout=10, check=True)
            self.assertEqual(executed.stdout.splitlines(), ['lapiz = 15', 'cuaderno = 5'])

    def test_bad_input_creates_no_artifacts(self):
        for name, code in [('error_lexico', 'L001'), ('error_sintactico', 'S001'),
                           ('error_insuficiente', 'E006')]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                result = self.cli(f'examples/{name}.stock', '--emit-ir', root / 'bad.json',
                                  '--emit-llvm', root / 'bad.ll', '--build-native', root / 'bad')
                self.assertEqual(result.returncode, 1)
                self.assertIn(code, result.stdout)
                self.assertEqual(list(root.iterdir()), [])

    def test_missing_linker_keeps_existing_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / 'demo'
            executable.write_bytes(b'previous build')
            result = self.cli('examples/demo.stock', '--build-native', executable,
                              env={**os.environ, 'CC': str(Path(directory) / 'missing-cc')})
            self.assertEqual(result.returncode, 2)
            self.assertIn('No se encontró', result.stderr)
            self.assertEqual(executable.read_bytes(), b'previous build')
            self.assertEqual(list(Path(directory).iterdir()), [executable])

    def test_refuses_to_overwrite_source_or_duplicate_destinations(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'sample.stock'
            text = 'producto a stock 1;'
            source.write_text(text, encoding='utf-8')
            result = self.cli(source, '--build-native', source)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(source.read_text(encoding='utf-8'), text)
            destination = Path(directory) / 'output'
            result = self.cli(source, '--build-native', destination, '--emit-llvm', destination)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(destination.exists())

    def test_llvm_text_does_not_require_linker(self):
        with tempfile.TemporaryDirectory() as directory:
            llvm_ir = Path(directory) / 'demo.ll'
            result = self.cli('examples/demo.stock', '--emit-llvm', llvm_ir,
                              env={**os.environ, 'CC': str(Path(directory) / 'missing-cc')})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(llvm_ir.is_file())

    def test_early_stages_cannot_generate_output(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / 'demo.ll'
            result = self.cli('examples/demo.stock', '--stage', 'syntax', '--emit-llvm', destination)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(destination.exists())

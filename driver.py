"""Interfaz de consola de StockLang."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from src.compiler import analyze


def write_outputs(args, instructions):
    if args.emit_llvm or args.build_native:
        try:
            from src.llvm_backend import compile_module, link_executable
        except ImportError as exc:
            raise RuntimeError('Instala las dependencias de LLVM con pip install -r requirements.txt.') from exc
        module, machine = compile_module(instructions)
        if args.build_native:
            link_executable(module, machine, args.build_native)
        if args.emit_llvm:
            args.emit_llvm.write_text(str(module), encoding='utf-8')
    if args.emit_ir:
        args.emit_ir.write_text(json.dumps(instructions, ensure_ascii=False, indent=2) + '\n',
                               encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description="Compilador de StockLang con ANTLR4 y LLVM")
    parser.add_argument("file", type=Path, help="archivo .stock en UTF-8")
    parser.add_argument("--stage", choices=["lex", "syntax", "semantic"], default="semantic")
    parser.add_argument("--tokens", action="store_true", help="mostrar tokens")
    parser.add_argument("--tree", action="store_true", help="mostrar árbol sintáctico")
    parser.add_argument("--json", action="store_true", help="salida estructurada")
    parser.add_argument('--emit-ir', type=Path, help='guardar IR JSON si no hay errores')
    parser.add_argument('--run', action='store_true', help='ejecutar IR validado en la máquina virtual')
    parser.add_argument('--emit-llvm', type=Path, help='guardar el IR de LLVM verificado en un archivo .ll')
    parser.add_argument('--build-native', type=Path, help='generar un ejecutable nativo con LLVM y cc')
    args = parser.parse_args()
    destinations = [path for path in (args.emit_ir, args.emit_llvm, args.build_native) if path]
    if (destinations or args.run) and args.stage != 'semantic':
        parser.error('La generación de código y --run requieren --stage semantic')
    try:
        paths = {args.file.resolve()}
        for destination in destinations:
            path = destination.resolve()
            if path in paths:
                parser.error('El archivo fuente y los destinos deben ser diferentes.')
            paths.add(path)
        source = args.file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        print(f"No se puede leer el archivo: {exc}", file=sys.stderr)
        return 2
    result = analyze(source, stage=args.stage, emit_ir=bool(destinations), run=args.run)
    if destinations and result.ok:
        try:
            write_outputs(args, result.ir)
        except (OSError, RuntimeError) as exc:
            print(f'No se pudo generar código: {exc}', file=sys.stderr)
            return 2
    if args.json:
        payload = asdict(result)
        payload["ok"] = result.ok
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        if args.tokens:
            for token in result.tokens:
                print(f"{token['line']}:{token['column']} "
                      f"{token['type']:<14} {token['lexeme']!r}")
        if args.tree and result.tree is not None:
            print("ÁRBOL SINTÁCTICO:")
            print(result.tree)
        if result.diagnostics:
            for diagnostic in result.diagnostics:
                print(diagnostic)
            print(f"ANÁLISIS RECHAZADO: {len(result.diagnostics)} error(es).")
        else:
            labels = {"lex": "léxico", "syntax": "sintáctico", "semantic": "semántico completo"}
            print(f"ANÁLISIS CORRECTO: {labels[args.stage]}.")
            if args.stage == "semantic":
                print("TABLA DE SÍMBOLOS (stock declarado, sin ejecutar movimientos):")
                for symbol in result.symbols.values():
                    print(f"  {symbol.name}: entero, stock_inicial={symbol.initial_stock}, "
                          f"línea={symbol.line}")
        if result.ok and args.stage == 'semantic':
            print('STOCK FINAL VERIFICADO:', result.final_stocks)
        if result.execution:
            print('SALIDA DE LA MÁQUINA VIRTUAL:')
            for line in result.execution['output']:
                print(line)
        if result.ok:
            for destination in destinations:
                print(f'GENERADO: {destination}')
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

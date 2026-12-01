"""Traduce IR interno validado a LLVM y enlaza un ejecutable local."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from llvmlite import binding as llvm
from llvmlite import ir


def lower(instructions, machine):
    """Traduce temporales a SSA y productos a posiciones de memoria i32."""
    i32 = ir.IntType(32)
    i8 = ir.IntType(8)
    zero = ir.Constant(i32, 0)
    module = ir.Module(name='StockLang')
    module.triple = machine.triple
    module.data_layout = str(machine.target_data)
    main = ir.Function(module, ir.FunctionType(i32, []), name='main')
    printf = ir.Function(module, ir.FunctionType(i32, [i8.as_pointer()], var_arg=True),
                         name='printf')
    builder = ir.IRBuilder(main.append_basic_block('entry'))
    stocks, temps, blocks, formats = {}, {}, {}, {}
    arithmetic = {'add': builder.add, 'sub': builder.sub, 'mul': builder.mul}

    def block(label):
        if label not in blocks:
            blocks[label] = main.append_basic_block(label)
        return blocks[label]

    for instruction in instructions:
        op = instruction['op']
        if op == 'declare':
            name = instruction['name']
            stocks[name] = builder.alloca(i32, name=f'stock.{name}')
            builder.store(ir.Constant(i32, instruction['value']), stocks[name])
        elif op == 'const':
            temps[instruction['dest']] = ir.Constant(i32, instruction['value'])
        elif op == 'load':
            dest = instruction['dest']
            temps[dest] = builder.load(stocks[instruction['name']], name=dest)
        elif op in arithmetic:
            dest = instruction['dest']
            temps[dest] = arithmetic[op](temps[instruction['left']],
                                          temps[instruction['right']], name=dest)
        elif op == 'store':
            builder.store(temps[instruction['arg']], stocks[instruction['name']])
        elif op == 'cmp':
            dest = instruction['dest']
            temps[dest] = builder.icmp_signed(instruction['comparator'],
                                              temps[instruction['left']],
                                              temps[instruction['right']], name=dest)
        elif op == 'branch_false':
            then = main.append_basic_block(f"si.{instruction['label']}")
            builder.cbranch(temps[instruction['arg']], then, block(instruction['label']))
            builder.position_at_end(then)
        elif op == 'jump':
            builder.branch(block(instruction['label']))
        elif op == 'label':
            target = block(instruction['name'])
            if not builder.block.is_terminated:
                builder.branch(target)
            builder.position_at_end(target)
        elif op == 'print':
            name = instruction['name']
            if name not in formats:
                data = f'{name} = %d\n\0'.encode('ascii')
                string = ir.GlobalVariable(module, ir.ArrayType(i8, len(data)), name=f'.fmt.{name}')
                string.linkage = 'private'
                string.global_constant = True
                string.initializer = ir.Constant(string.value_type, bytearray(data))
                formats[name] = string
            address = builder.gep(formats[name], [zero, zero], inbounds=True)
            builder.call(printf, [address, builder.load(stocks[name])])
        elif op != 'positive':
            raise ValueError(f'Instrucción IR desconocida: {op}')
        # La semántica ya demostró que las cantidades de movimiento son positivas.

    builder.ret(zero)
    return module


def compile_module(instructions):
    llvm.initialize_native_target()
    llvm.initialize_native_asmprinter()
    machine = llvm.Target.from_default_triple().create_target_machine(reloc='pic')
    module = llvm.parse_assembly(str(lower(instructions, machine)))
    module.name = 'StockLang'
    module.verify()
    return module, machine


def link_executable(module, machine, destination: Path):
    """Publica el ejecutable solo cuando termina el enlace."""
    compiler = os.environ.get('CC') or 'cc'
    with TemporaryDirectory(dir=destination.parent) as build:
        object_file = Path(build) / 'stocklang.o'
        executable = Path(build) / 'program'
        object_file.write_bytes(machine.emit_object(module))
        try:
            subprocess.run([compiler, str(object_file), '-o', str(executable)],
                           capture_output=True, text=True, check=True)
        except FileNotFoundError as exc:
            raise RuntimeError(f"Instala un compilador C o configura CC. No se encontró '{compiler}'.") from exc
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f'Falló el enlace con {compiler}. {exc.stderr.strip()}') from exc
        executable.replace(destination)

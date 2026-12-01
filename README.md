
# StockLang · Hito 3

StockLang es un lenguaje de dominio específico para administrar inventarios. El compilador analiza archivos `.stock`, valida las operaciones y genera código de tres direcciones. LLVM traduce ese código a un objeto nativo y `cc` lo enlaza como ejecutable. El mismo IR se puede ejecutar en una máquina virtual escrita en Python.

## Requisitos

- Python 3.10 o posterior con `pip` y `venv`.
- Linux con un compilador C accesible como `cc`, por ejemplo GCC en Ubuntu o WSL. La generación y ejecución nativas se verificaron en Linux x86-64.
- Java solo se necesita para regenerar el lexer y el parser.

En una VM Ubuntu, si faltan las herramientas del sistema, instala `python3-venv` y `build-essential`.

## Ejecución en Linux o WSL

Desde la raíz del proyecto, con el entorno activado:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p build
python driver.py examples/demo.stock --run --emit-ir build/demo.ir.json --emit-llvm build/demo.ll --build-native build/demo
./build/demo
```

La VM y el ejecutable producen, en el mismo orden:

```text
lapiz = 15
cuaderno = 5
```

La opción `--emit-llvm` guarda un módulo `.ll` verificado por LLVM y funciona con `llvmlite` sin enlazador. Para enlazar con otro compilador C, se puede definir `CC` con el nombre o ruta de ese ejecutable. Para usar el front end y la VM sin LLVM, instala únicamente `vendor/antlr4_python3_runtime-4.13.2-py3-none-any.whl` y omite `--emit-llvm` y `--build-native`.

## Análisis por fases

```bash
python driver.py examples/tokens.stock --stage lex --tokens
python driver.py examples/demo.stock --stage syntax --tree
python driver.py examples/demo.stock --json
python driver.py examples/error_insuficiente.stock --build-native build/rechazado
```

`0` indica éxito, `1` indica rechazo del programa y `2` indica un problema de argumentos, archivos o herramientas. Los diagnósticos L001, S001 y E001 a E007 impiden la generación de artefactos para el programa rechazado. El análisis semántico valida ambas ramas desde una copia del inventario de entrada. La ejecución aplica únicamente el bloque seleccionado.

## Validación y estructura

```bash
python tools/demo.py
python tools/validate.py
```

`tools/validate.py` ejecuta la batería completa con el enlazador instalado y escribe los resultados en `evidence/`. `docs/` contiene el informe, las diapositivas, el video y las derivaciones.

| Ruta | Contenido |
| --- | --- |
| `grammar/StockLang.g4` y `generated/` | Gramática ANTLR4, lexer, parser y visitante generados |
| `driver.py` y `src/compiler.py` | Interfaz de consola y coordinación de fases |
| `src/semantic.py` | Tabla de símbolos y validación de stock |
| `src/ir.py` | Generación de IR JSON y máquina virtual |
| `src/llvm_backend.py` | Traducción a LLVM, verificación, emisión de objeto y enlace |
| `examples/` y `tests/` | Programas válidos e inválidos, 30 muestras de construcciones y pruebas |
| `evidence/` | Salidas reales de la validación, IR JSON e IR de LLVM de la demo |

Para regenerar el lexer y el parser con ANTLR 4.13.2:

```bash
python tools/generate.py vendor/antlr-4.13.2-complete.jar
```

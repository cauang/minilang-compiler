"""Conjunto de instruções da máquina virtual da MiniLang e disassembler.

A referência completa das instruções está em docs/BYTECODE.md.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from typing import List, NamedTuple, Union

from src.symbol_table import Symbol


class Op(Enum):
    # Constantes e variáveis
    PUSH = "PUSH"
    LOAD = "LOAD"
    STORE = "STORE"
    CLEAR = "CLEAR"
    # Conversão implícita int -> float
    I2F = "I2F"
    # Aritmética inteira, de ponto flutuante e concatenação
    IADD = "IADD"
    ISUB = "ISUB"
    IMUL = "IMUL"
    IDIV = "IDIV"
    IMOD = "IMOD"
    INEG = "INEG"
    FADD = "FADD"
    FSUB = "FSUB"
    FMUL = "FMUL"
    FDIV = "FDIV"
    FNEG = "FNEG"
    CONCAT = "CONCAT"
    # Comparação e lógica
    EQ = "EQ"
    NE = "NE"
    LT = "LT"
    LE = "LE"
    GT = "GT"
    GE = "GE"
    NOT = "NOT"
    # Fluxo de controle
    JMP = "JMP"
    JMPF = "JMPF"
    HALT = "HALT"
    # Entrada e saída
    PRINT = "PRINT"
    READ = "READ"


Value = Union[int, float, bool, str]


class Instruction(NamedTuple):
    op: Op
    arg: Union[Value, None]
    line: int
    column: int


@dataclass(frozen=True)
class BytecodeProgram:
    code: List[Instruction]
    slots: List[Symbol]


_SLOT_OPS = {Op.LOAD, Op.STORE, Op.CLEAR, Op.READ}
_JUMP_OPS = {Op.JMP, Op.JMPF}


def disassemble(program: BytecodeProgram) -> str:
    """Lista o programa com endereço, linha do código-fonte, instrução e operando."""
    lines = [f"{'End.':<6}{'Linha':<7}Instrução"]
    for address, (op, arg, line, _) in enumerate(program.code):
        text = f"{address:04d}  {line:<7}{op.value:<8}"
        if op in _SLOT_OPS:
            symbol = program.slots[arg]
            text += f"{arg:<8}; {symbol.sym_type} {symbol.name} ({symbol.scope_name})"
        elif op in _JUMP_OPS:
            text += f"{arg:04d}"
        elif op is Op.PUSH:
            text += json.dumps(arg, ensure_ascii=False)
        lines.append(text.rstrip())
    return "\n".join(lines)

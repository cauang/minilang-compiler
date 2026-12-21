"""Máquina virtual de pilha que executa o bytecode da MiniLang.

O programa só enxerga as próprias variáveis e as funções `read_line` e `write`
recebidas de quem chama. Com `VMLimits`, também executa código não confiável:
o custo de cada passo é limitado pelo tamanho máximo de inteiros e strings.
"""

from __future__ import annotations

import math
import operator
import re
from dataclasses import dataclass
from typing import Callable, List, Optional

from src.bytecode import BytecodeProgram, Op, Value
from src.errors import Diagnostic, DiagnosticPhase
from src.lexer import INT_MAX, INT_MIN
from src.symbol_table import Symbol


@dataclass(frozen=True)
class VMLimits:
    """Limites de execução; `None` significa sem limite."""

    max_steps: Optional[int] = None
    max_output_chars: Optional[int] = None
    max_string_length: int = 1_000_000


@dataclass(frozen=True)
class ExecutionResult:
    steps: int
    error: Optional[Diagnostic]

    @property
    def success(self) -> bool:
        return self.error is None


class _RuntimeFault(Exception):
    """Falha do programa em execução; a posição vem da instrução corrente."""


# =============================================================================
# Aritmética
# =============================================================================


def _checked_int(value: int) -> int:
    if not INT_MIN <= value <= INT_MAX:
        raise _RuntimeFault("Estouro de inteiro: o resultado não cabe em 64 bits.")
    return value


def _checked_float(value: float) -> float:
    if not math.isfinite(value):
        raise _RuntimeFault("Estouro de ponto flutuante: o resultado não é finito.")
    return value


def _int_div(left: int, right: int) -> int:
    """Divisão inteira truncada em direção a zero, como em C e Java."""
    if right == 0:
        raise _RuntimeFault("Divisão por zero.")
    quotient = abs(left) // abs(right)
    return _checked_int(quotient if (left < 0) == (right < 0) else -quotient)


def _int_mod(left: int, right: int) -> int:
    """Resto com o sinal do dividendo: a == (a / b) * b + a % b."""
    if right == 0:
        raise _RuntimeFault("Módulo por zero.")
    remainder = abs(left) % abs(right)
    return -remainder if left < 0 else remainder


def _float_div(left: float, right: float) -> float:
    if right == 0.0:
        raise _RuntimeFault("Divisão por zero.")
    return _checked_float(left / right)


_BINARY_OPS: dict[Op, Callable[[Value, Value], Value]] = {
    Op.IADD: lambda left, right: _checked_int(left + right),
    Op.ISUB: lambda left, right: _checked_int(left - right),
    Op.IMUL: lambda left, right: _checked_int(left * right),
    Op.IDIV: _int_div,
    Op.IMOD: _int_mod,
    Op.FADD: lambda left, right: _checked_float(left + right),
    Op.FSUB: lambda left, right: _checked_float(left - right),
    Op.FMUL: lambda left, right: _checked_float(left * right),
    Op.FDIV: _float_div,
    Op.EQ: operator.eq,
    Op.NE: operator.ne,
    Op.LT: operator.lt,
    Op.LE: operator.le,
    Op.GT: operator.gt,
    Op.GE: operator.ge,
}

_UNARY_OPS: dict[Op, Callable[[Value], Value]] = {
    Op.I2F: float,
    Op.INEG: lambda value: _checked_int(-value),
    Op.FNEG: operator.neg,
    Op.NOT: operator.not_,
}


# =============================================================================
# Entrada e saída
# =============================================================================


def format_value(value: Value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _parse_input(line: str, symbol: Symbol) -> Value:
    """Converte uma linha da entrada para o tipo estático da variável."""
    if symbol.sym_type == "string":
        return line

    text = line.strip()
    if symbol.sym_type == "bool" and text in ("true", "false"):
        return text == "true"
    if symbol.sym_type == "int":
        match = re.fullmatch(r"([+-]?)0*([0-9]+)", text)
        if match and len(match[2]) <= len(str(INT_MAX)):
            value = int(match[1] + match[2])
            if INT_MIN <= value <= INT_MAX:
                return value
    if symbol.sym_type == "float" and re.fullmatch(
        r"[+-]?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?", text
    ):
        value = float(text)
        if math.isfinite(value):
            return value
    raise _RuntimeFault(
        f"Entrada inválida para '{symbol.name}': esperado '{symbol.sym_type}', "
        f"recebido '{text[:40]}'."
    )


# =============================================================================
# Execução
# =============================================================================

_UNINITIALIZED = object()


class VirtualMachine:
    """Executa um programa. `read_line` segue `file.readline`: devolve "" no fim da entrada."""

    def __init__(
        self,
        program: BytecodeProgram,
        read_line: Callable[[], str],
        write: Callable[[str], object],
        limits: Optional[VMLimits] = None,
    ) -> None:
        self._program = program
        self._read_line = read_line
        self._write = write
        self._limits = limits or VMLimits()
        self._slots: List[object] = [_UNINITIALIZED] * len(program.slots)
        self._written = 0
        self._pc = 0
        self._steps = 0

    def run(self) -> ExecutionResult:
        try:
            self._execute()
        except _RuntimeFault as fault:
            current = self._program.code[self._pc]
            error = Diagnostic(
                phase=DiagnosticPhase.RUNTIME,
                message=str(fault),
                line=current.line,
                column=current.column,
            )
            return ExecutionResult(steps=self._steps, error=error)
        return ExecutionResult(steps=self._steps, error=None)

    def _execute(self) -> None:
        code = self._program.code
        slots = self._slots
        stack: List[Value] = []

        while True:
            if self._steps == self._limits.max_steps:
                raise _RuntimeFault(f"Limite de {self._steps} passos de execução atingido.")
            self._steps += 1
            op, arg, _, _ = code[self._pc]
            next_pc = self._pc + 1

            if op is Op.LOAD:
                value = slots[arg]
                if value is _UNINITIALIZED:
                    name = self._program.slots[arg].name
                    raise _RuntimeFault(f"Variável '{name}' lida antes de receber um valor.")
                stack.append(value)
            elif op is Op.PUSH:
                stack.append(arg)
            elif op is Op.STORE:
                slots[arg] = stack.pop()
            elif op in _BINARY_OPS:
                right = stack.pop()
                stack.append(_BINARY_OPS[op](stack.pop(), right))
            elif op in _UNARY_OPS:
                stack.append(_UNARY_OPS[op](stack.pop()))
            elif op is Op.JMP:
                next_pc = arg
            elif op is Op.JMPF:
                if not stack.pop():
                    next_pc = arg
            elif op is Op.CONCAT:
                right = stack.pop()
                stack.append(self._concat(stack.pop(), right))
            elif op is Op.PRINT:
                self._print(stack.pop())
            elif op is Op.READ:
                slots[arg] = self._read(self._program.slots[arg])
            elif op is Op.CLEAR:
                slots[arg] = _UNINITIALIZED
            else:  # HALT
                return

            self._pc = next_pc

    def _check_string_length(self, length: int) -> None:
        limit = self._limits.max_string_length
        if length > limit:
            raise _RuntimeFault(f"String excede o limite de {limit} caracteres.")

    def _concat(self, left: str, right: str) -> str:
        self._check_string_length(len(left) + len(right))
        return left + right

    def _print(self, value: Value) -> None:
        text = format_value(value) + "\n"
        limit = self._limits.max_output_chars
        if limit is not None and self._written + len(text) > limit:
            raise _RuntimeFault(f"Saída excede o limite de {limit} caracteres.")
        self._written += len(text)
        self._write(text)

    def _read(self, symbol: Symbol) -> Value:
        line = self._read_line()
        if not line:
            raise _RuntimeFault(f"Fim da entrada ao ler '{symbol.name}'.")
        line = line.rstrip("\r\n")
        self._check_string_length(len(line))
        return _parse_input(line, symbol)

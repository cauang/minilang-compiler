"""Estruturas padronizadas para reporte de erros e avisos com linha e coluna."""

from dataclasses import dataclass
from enum import Enum


class DiagnosticPhase(str, Enum):
    LEXICAL = "ERRO LÉXICO"
    SYNTAX = "ERRO SINTÁTICO"
    SEMANTIC = "ERRO SEMÂNTICO"
    RUNTIME = "ERRO DE EXECUÇÃO"
    WARNING = "AVISO SEMÂNTICO"


@dataclass(frozen=True)
class Diagnostic:
    phase: DiagnosticPhase
    message: str
    line: int
    column: int

    @property
    def is_error(self) -> bool:
        return self.phase != DiagnosticPhase.WARNING

    def format(self, source: str = "") -> str:
        header = f"[{self.phase.value}] Linha {self.line}, Coluna {self.column}: {self.message}"
        if not source or self.line < 1:
            return header

        # Só '\n' conta como quebra de linha, como no lexer (splitlines() aceita outras)
        lines = source.split("\n")
        if self.line > len(lines):
            return header

        code_line = lines[self.line - 1].rstrip("\r")
        prefix = code_line[: max(0, self.column - 1)]
        # Preserva tabulações para que o '^' fique alinhado à coluna reportada
        pointer = "".join("\t" if char == "\t" else " " for char in prefix) + "^"
        return f"{header}\n    {self.line:>4} | {code_line}\n         | {pointer}"

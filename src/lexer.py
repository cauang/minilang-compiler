"""Especificação do analisador léxico da MiniLang usando PLY (ply.lex).

No ecossistema Python/PLY, este módulo cumpre o papel equivalente a um
arquivo `.flex` / `.l`, definindo palavras reservadas, expressões regulares
dos tokens, tratamento de comentários, rastreamento de linha/coluna e
recuperação de erros léxicos.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import List

import ply.lex as lex

from src.errors import Diagnostic, DiagnosticPhase

_ESCAPE_MAP = {
    '"': '"',
    "\\": "\\",
    "n": "\n",
    "t": "\t",
    "r": "\r",
}


def _unescape_string(raw: str) -> str:
    return re.sub(r"\\(.)", lambda m: _ESCAPE_MAP.get(m.group(1), m.group(1)), raw)


# 'int' é um inteiro de 64 bits com sinal
INT_MIN = -(2**63)
INT_MAX = 2**63 - 1

# Palavras reservadas da MiniLang
RESERVED = {
    "int": "INT",
    "float": "FLOAT",
    "bool": "BOOL",
    "string": "STRING",
    "if": "IF",
    "else": "ELSE",
    "while": "WHILE",
    "for": "FOR",
    "print": "PRINT",
    "read": "READ",
    "break": "BREAK",
    "continue": "CONTINUE",
    "true": "TRUE",
    "false": "FALSE",
}

# Lista completa de tokens exportada ao gerador sintático (ply.yacc)
tokens = [
    # Identificadores e literais
    "ID",
    "INT_LIT",
    "FLOAT_LIT",
    "STRING_LIT",
    # Operadores aritméticos
    "PLUS",
    "MINUS",
    "TIMES",
    "DIVIDE",
    "MOD",
    # Operadores relacionais e atribuição
    "EQ",
    "NEQ",
    "LE",
    "GE",
    "LT",
    "GT",
    "ASSIGN",
    # Operadores lógicos
    "AND",
    "OR",
    "NOT",
    # Delimitadores
    "LPAREN",
    "RPAREN",
    "LBRACE",
    "RBRACE",
    "SEMI",
] + list(RESERVED.values())


@dataclass(frozen=True)
class TokenInfo:
    type: str
    value: object
    line: int
    column: int


def find_column(source: str, lexpos: int) -> int:
    """Calcula a coluna (base 1) de um token a partir da posição absoluta."""
    line_start = source.rfind("\n", 0, lexpos)
    return (lexpos - line_start) if line_start >= 0 else (lexpos + 1)


class MiniLangLexer:
    """Analisador léxico baseado em PLY (ply.lex)."""

    tokens = tokens

    # Espaços e tabulações ignorados
    t_ignore = " \t\r"

    # Operadores compostos (ordem garantida pelo comprimento no PLY)
    t_EQ = r"=="
    t_NEQ = r"!="
    t_LE = r"<="
    t_GE = r">="
    t_AND = r"&&"
    t_OR = r"\|\|"

    # Operadores simples e delimitadores
    t_PLUS = r"\+"
    t_MINUS = r"-"
    t_TIMES = r"\*"
    t_DIVIDE = r"/"
    t_MOD = r"%"
    t_LT = r"<"
    t_GT = r">"
    t_ASSIGN = r"="
    t_NOT = r"!"
    t_LPAREN = r"\("
    t_RPAREN = r"\)"
    t_LBRACE = r"\{"
    t_RBRACE = r"\}"
    t_SEMI = r";"

    def __init__(self) -> None:
        self.source: str = ""
        self.errors: List[Diagnostic] = []
        self.lexer = lex.lex(module=self)

    def _report(self, message: str, t: lex.LexToken) -> None:
        self.errors.append(
            Diagnostic(
                phase=DiagnosticPhase.LEXICAL,
                message=message,
                line=t.lineno,
                column=find_column(self.source, t.lexpos),
            )
        )

    # Comentário de bloco bem formado: /* ... */
    def t_COMMENT_BLOCK(self, t: lex.LexToken) -> None:
        r"/\*[\s\S]*?\*/"
        t.lexer.lineno += t.value.count("\n")

    # Comentário de bloco não fechado: /* ... <EOF>
    def t_COMMENT_BLOCK_UNCLOSED(self, t: lex.LexToken) -> None:
        r"/\*[\s\S]*"
        self._report("Comentário de bloco '/*' não foi fechado antes do fim do arquivo.", t)
        t.lexer.lineno += t.value.count("\n")

    # Comentário de linha: // ...
    def t_COMMENT_LINE(self, t: lex.LexToken) -> None:
        r"//[^\n]*"

    # Literal ponto flutuante (deve preceder INT_LIT)
    def t_FLOAT_LIT(self, t: lex.LexToken) -> lex.LexToken:
        r"[0-9]+\.[0-9]+"
        value = float(t.value)
        if math.isinf(value):
            self._report("Literal 'float' fora do intervalo representável.", t)
            value = 1.0  # valor neutro: evita erros semânticos em cascata
        t.value = value
        return t

    # Literal inteiro
    def t_INT_LIT(self, t: lex.LexToken) -> lex.LexToken:
        r"[0-9]+"
        digits = t.value.lstrip("0") or "0"
        # O teste de comprimento evita converter literais arbitrariamente longos
        if len(digits) > len(str(INT_MAX)) or int(digits) > INT_MAX:
            self._report(f"Literal 'int' fora do intervalo de 64 bits (máximo {INT_MAX}).", t)
            digits = "1"  # valor neutro: evita erros semânticos em cascata
        t.value = int(digits)
        return t

    # Literal string válido (suporta sequências de escape básicas)
    def t_STRING_LIT(self, t: lex.LexToken) -> lex.LexToken:
        r'"([^"\\\n]|\\.)*"'
        t.value = _unescape_string(t.value[1:-1])
        return t

    # Literal string não fechado até a quebra de linha ou EOF
    def t_STRING_UNCLOSED(self, t: lex.LexToken) -> None:
        r'"([^"\\\n]|\\.)*'
        self._report("Literal string não fechado (aspas '\"' ausentes).", t)

    # Identificadores e palavras reservadas
    def t_ID(self, t: lex.LexToken) -> lex.LexToken:
        r"[A-Za-z_][A-Za-z0-9_]*"
        t.type = RESERVED.get(t.value, "ID")
        if t.type == "TRUE":
            t.value = True
        elif t.type == "FALSE":
            t.value = False
        return t

    # Contagem de novas linhas
    def t_newline(self, t: lex.LexToken) -> None:
        r"\n+"
        t.lexer.lineno += len(t.value)

    # Erro léxico para qualquer caractere inválido
    def t_error(self, t: lex.LexToken) -> None:
        self._report(f"Caractere inválido '{t.value[0]}'.", t)
        t.lexer.skip(1)

    def reset(self, source: str) -> None:
        self.source = source
        self.errors = []
        self.lexer.lineno = 1
        self.lexer.input(source)

    def tokenize(self, source: str) -> List[TokenInfo]:
        """Executa a análise léxica isolada e retorna todos os tokens reconhecidos."""
        self.reset(source)
        result: List[TokenInfo] = []
        while True:
            tok = self.lexer.token()
            if tok is None:
                break
            col = find_column(source, tok.lexpos)
            result.append(TokenInfo(type=tok.type, value=tok.value, line=tok.lineno, column=col))
        return result

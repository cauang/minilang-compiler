"""Orquestrador integrado do pipeline: Léxico -> Sintático -> Semântico."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import List, Optional

from src.ast_nodes import ASTNode
from src.errors import Diagnostic, DiagnosticPhase
from src.lexer import MiniLangLexer, TokenInfo
from src.parser import MiniLangParser
from src.semantic import SemanticAnalyzer
from src.symbol_table import SymbolTable

# Semântica, geração de código e serialização percorrem a AST recursivamente. O limite
# fica bem abaixo da recursão do Python e transforma código aninhado demais em diagnóstico.
MAX_AST_DEPTH = 100


@dataclass
class AnalysisResult:
    source: str
    tokens: List[TokenInfo]
    ast: Optional[ASTNode]
    symbol_table: SymbolTable
    lexical_errors: List[Diagnostic]
    syntax_errors: List[Diagnostic]
    semantic_errors: List[Diagnostic]
    warnings: List[Diagnostic]

    @property
    def all_errors(self) -> List[Diagnostic]:
        return [*self.lexical_errors, *self.syntax_errors, *self.semantic_errors]

    @property
    def success(self) -> bool:
        return len(self.all_errors) == 0


def _first_node_too_deep(ast: Optional[ASTNode]) -> Optional[ASTNode]:
    """Percorre a AST em largura (sem recursão) e devolve um nó além do limite, se houver."""
    level = [ast] if ast is not None else []
    for _ in range(MAX_AST_DEPTH):
        level = [child for node in level for _, child in node.children()]
    return level[0] if level else None


class MiniLangAnalyzer:
    """Facade integrando análise léxica, sintática (PLY) e semântica.

    Lexer, parser e analisador semântico guardam estado durante a análise, e a API
    atende requisições em várias threads; por isso cada análise roda sob um lock.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tokenizer = MiniLangLexer()
        self._parser = MiniLangParser()
        self._semantic = SemanticAnalyzer()

    def analyze(self, source: str) -> AnalysisResult:
        with self._lock:
            return self._analyze(source)

    def _analyze(self, source: str) -> AnalysisResult:
        # 1) Tokenização dedicada (para listagem e coleta completa de erros léxicos)
        tokens_list = self._tokenizer.tokenize(source)

        # 2) Análise sintática integrada ao lexer PLY -> construção da AST
        ast = self._parser.parse(source)
        lexical_errors = list(self._parser.lexer_wrapper.errors)
        syntax_errors = list(self._parser.errors)

        too_deep = _first_node_too_deep(ast)
        if too_deep is not None:
            syntax_errors.append(
                Diagnostic(
                    phase=DiagnosticPhase.SYNTAX,
                    message=f"Código aninhado demais: o limite é de {MAX_AST_DEPTH} níveis.",
                    line=too_deep.line,
                    column=too_deep.column,
                )
            )
            ast = None

        # 3) Análise semântica sobre a AST (executa mesmo com recuperação parcial)
        symbol_table = self._semantic.analyze(ast)
        semantic_errors = list(self._semantic.errors)
        warnings = list(self._semantic.warnings)

        return AnalysisResult(
            source=source,
            tokens=tokens_list,
            ast=ast,
            symbol_table=symbol_table,
            lexical_errors=lexical_errors,
            syntax_errors=syntax_errors,
            semantic_errors=semantic_errors,
            warnings=warnings,
        )

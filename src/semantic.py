"""Analisador semântico da MiniLang.

Percorre a AST construída pelo PLY Yacc para:
- gerenciar escopos léxicos aninhados na Tabela de Símbolos;
- detectar redeclarações no mesmo escopo e variáveis não declaradas;
- inferir e verificar tipos em declarações, atribuições, expressões e condições;
- validar comandos de controle de fluxo (`break` / `continue` apenas em laços);
- detectar divisão/módulo literal por zero;
- emitir avisos sobre variáveis usadas sem inicialização ou declaradas e não usadas.
"""

from __future__ import annotations

from typing import List, Optional

from src.ast_nodes import (
    Assign,
    ASTNode,
    BinaryOp,
    Block,
    BreakStmt,
    ContinueStmt,
    ForStmt,
    Identifier,
    IfStmt,
    Literal,
    PrintStmt,
    Program,
    ReadStmt,
    UnaryOp,
    VarDecl,
    WhileStmt,
)
from src.errors import Diagnostic, DiagnosticPhase
from src.symbol_table import SymbolTable

NUMERIC_TYPES = {"int", "float"}
ERROR_TYPE = "error"


def is_assignable(target_type: str, value_type: str) -> bool:
    """Verifica compatibilidade de tipos em declarações e atribuições."""
    if value_type == ERROR_TYPE or target_type == ERROR_TYPE:
        return True
    if target_type == value_type:
        return True
    # Promoção implícita segura de inteiro para ponto flutuante
    if target_type == "float" and value_type == "int":
        return True
    return False


class SemanticAnalyzer:
    """Visitante da AST responsável pela análise semântica."""

    def __init__(self) -> None:
        self.symbol_table = SymbolTable()
        self.diagnostics: List[Diagnostic] = []
        self._loop_depth: int = 0

    @property
    def errors(self) -> List[Diagnostic]:
        return [d for d in self.diagnostics if d.is_error]

    @property
    def warnings(self) -> List[Diagnostic]:
        return [d for d in self.diagnostics if not d.is_error]

    def _error(self, message: str, line: int, column: int) -> None:
        self.diagnostics.append(
            Diagnostic(
                phase=DiagnosticPhase.SEMANTIC,
                message=message,
                line=line,
                column=column,
            )
        )

    def _warning(self, message: str, line: int, column: int) -> None:
        self.diagnostics.append(
            Diagnostic(
                phase=DiagnosticPhase.WARNING,
                message=message,
                line=line,
                column=column,
            )
        )

    def analyze(self, ast: Optional[ASTNode]) -> SymbolTable:
        """Executa a análise semântica completa sobre a AST fornecida."""
        self.symbol_table = SymbolTable()
        self.diagnostics = []
        self._loop_depth = 0

        if ast is not None:
            self._visit(ast)
            self._check_unused_symbols()

        return self.symbol_table

    def _check_unused_symbols(self) -> None:
        for sym in self.symbol_table.all_symbols():
            if not sym.used:
                self._warning(
                    f"Variável '{sym.name}' (escopo '{sym.scope_name}') declarada mas nunca utilizada.",
                    sym.line,
                    sym.column,
                )

    def _visit(self, node: Optional[ASTNode]) -> Optional[str]:
        if node is None:
            return None
        method_name = f"_visit_{node.__class__.__name__}"
        visitor = getattr(self, method_name, None)
        if visitor is None:
            raise NotImplementedError(f"Visitante semântico ausente para {node.__class__.__name__}")
        return visitor(node)

    # =========================================================================
    # Comandos e blocos
    # =========================================================================

    def _visit_Program(self, node: Program) -> None:
        for stmt in node.statements:
            self._visit(stmt)

    def _visit_Block(self, node: Block, scope_kind: str = "bloco") -> None:
        self.symbol_table.enter_scope(scope_kind)
        try:
            for stmt in node.statements:
                self._visit(stmt)
        finally:
            self.symbol_table.exit_scope()

    def _visit_VarDecl(self, node: VarDecl) -> None:
        init_type: Optional[str] = None
        if node.initializer is not None:
            init_type = self._visit(node.initializer)

        existing = self.symbol_table.declare(
            name=node.name,
            sym_type=node.var_type,
            line=node.line,
            column=node.column,
            initialized=node.initializer is not None,
        )
        if existing is not None:
            self._error(
                f"Redeclaração da variável '{node.name}' no escopo '{self.symbol_table.current_scope.name}' "
                f"(já declarada na linha {existing.line}, coluna {existing.column}).",
                node.line,
                node.column,
            )
            return

        node.symbol = self.symbol_table.current_scope.lookup_local(node.name)
        if init_type is not None and not is_assignable(node.var_type, init_type):
            self._error(
                f"Incompatibilidade de tipos na inicialização de '{node.name}': "
                f"esperado '{node.var_type}', obtido '{init_type}'.",
                node.line,
                node.column,
            )

    def _visit_Assign(self, node: Assign) -> None:
        expr_type = self._visit(node.value) if node.value is not None else ERROR_TYPE
        symbol = self.symbol_table.lookup(node.name)
        if symbol is None:
            self._error(
                f"Variável '{node.name}' utilizada em atribuição não foi declarada.",
                node.line,
                node.column,
            )
            return
        node.symbol = symbol

        if expr_type is not None and not is_assignable(symbol.sym_type, expr_type):
            self._error(
                f"Incompatibilidade de tipos na atribuição para '{node.name}': "
                f"variável é '{symbol.sym_type}', mas recebeu '{expr_type}'.",
                node.line,
                node.column,
            )
        symbol.initialized = True

    def _visit_IfStmt(self, node: IfStmt) -> None:
        cond_type = self._visit(node.condition)
        if cond_type not in ("bool", ERROR_TYPE):
            self._error(
                f"Condição do comando 'if' deve ser do tipo 'bool', mas obteve '{cond_type}'.",
                node.condition.line if node.condition else node.line,
                node.condition.column if node.condition else node.column,
            )

        if node.then_branch is not None:
            self._visit_Block(node.then_branch, scope_kind="if")

        if node.else_branch is not None:
            if isinstance(node.else_branch, Block):
                self._visit_Block(node.else_branch, scope_kind="else")
            else:
                self._visit(node.else_branch)

    def _visit_WhileStmt(self, node: WhileStmt) -> None:
        cond_type = self._visit(node.condition)
        if cond_type not in ("bool", ERROR_TYPE):
            self._error(
                f"Condição do laço 'while' deve ser do tipo 'bool', mas obteve '{cond_type}'.",
                node.condition.line if node.condition else node.line,
                node.condition.column if node.condition else node.column,
            )

        self._loop_depth += 1
        try:
            if node.body is not None:
                self._visit_Block(node.body, scope_kind="while")
        finally:
            self._loop_depth -= 1

    def _visit_ForStmt(self, node: ForStmt) -> None:
        # O escopo do 'for' envolve inicialização, condição, atualização e corpo
        self.symbol_table.enter_scope("for")
        self._loop_depth += 1
        try:
            if node.init is not None:
                self._visit(node.init)
            if node.condition is not None:
                cond_type = self._visit(node.condition)
                if cond_type not in ("bool", ERROR_TYPE):
                    self._error(
                        f"Condição do laço 'for' deve ser do tipo 'bool', mas obteve '{cond_type}'.",
                        node.condition.line,
                        node.condition.column,
                    )
            if node.update is not None:
                self._visit(node.update)
            if node.body is not None:
                for stmt in node.body.statements:
                    self._visit(stmt)
        finally:
            self._loop_depth -= 1
            self.symbol_table.exit_scope()

    def _visit_PrintStmt(self, node: PrintStmt) -> None:
        if node.expression is not None:
            self._visit(node.expression)

    def _visit_ReadStmt(self, node: ReadStmt) -> None:
        symbol = self.symbol_table.lookup(node.name)
        if symbol is None:
            self._error(
                f"Variável '{node.name}' em 'read' não foi declarada.",
                node.line,
                node.column,
            )
            return
        node.symbol = symbol
        symbol.initialized = True

    def _visit_BreakStmt(self, node: BreakStmt) -> None:
        if self._loop_depth <= 0:
            self._error(
                "Comando 'break' só pode ser utilizado dentro de laços 'while' ou 'for'.",
                node.line,
                node.column,
            )

    def _visit_ContinueStmt(self, node: ContinueStmt) -> None:
        if self._loop_depth <= 0:
            self._error(
                "Comando 'continue' só pode ser utilizado dentro de laços 'while' ou 'for'.",
                node.line,
                node.column,
            )

    # =========================================================================
    # Expressões
    # =========================================================================

    def _visit_Literal(self, node: Literal) -> str:
        return node.literal_type

    def _visit_Identifier(self, node: Identifier) -> str:
        symbol = self.symbol_table.lookup(node.name)
        if symbol is None:
            self._error(
                f"Variável '{node.name}' não foi declarada neste escopo.",
                node.line,
                node.column,
            )
            node.inferred_type = ERROR_TYPE
            return ERROR_TYPE

        node.symbol = symbol
        symbol.used = True
        if not symbol.initialized:
            self._warning(
                f"Variável '{node.name}' utilizada antes de ser inicializada.",
                node.line,
                node.column,
            )
        node.inferred_type = symbol.sym_type
        return symbol.sym_type

    def _visit_UnaryOp(self, node: UnaryOp) -> str:
        operand_type = self._visit(node.operand) or ERROR_TYPE
        if operand_type == ERROR_TYPE:
            node.inferred_type = ERROR_TYPE
            return ERROR_TYPE

        if node.operator == "!":
            if operand_type != "bool":
                self._error(
                    f"Operador lógico '!' exige operando 'bool', mas recebeu '{operand_type}'.",
                    node.line,
                    node.column,
                )
                node.inferred_type = ERROR_TYPE
                return ERROR_TYPE
            node.inferred_type = "bool"
            return "bool"

        if node.operator == "-":
            if operand_type not in NUMERIC_TYPES:
                self._error(
                    f"Operador unário '-' exige operando numérico ('int' ou 'float'), mas recebeu '{operand_type}'.",
                    node.line,
                    node.column,
                )
                node.inferred_type = ERROR_TYPE
                return ERROR_TYPE
            node.inferred_type = operand_type
            return operand_type

        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

    def _visit_BinaryOp(self, node: BinaryOp) -> str:
        left_type = self._visit(node.left) or ERROR_TYPE
        right_type = self._visit(node.right) or ERROR_TYPE

        if left_type == ERROR_TYPE or right_type == ERROR_TYPE:
            node.inferred_type = ERROR_TYPE
            return ERROR_TYPE

        op = node.operator

        # Soma ou concatenação de strings
        if op == "+":
            if left_type == "string" and right_type == "string":
                node.inferred_type = "string"
                return "string"
            if left_type in NUMERIC_TYPES and right_type in NUMERIC_TYPES:
                res = "float" if "float" in (left_type, right_type) else "int"
                node.inferred_type = res
                return res
            self._error(
                f"Operador '+' incompatível com operandos '{left_type}' e '{right_type}'.",
                node.line,
                node.column,
            )
            node.inferred_type = ERROR_TYPE
            return ERROR_TYPE

        # Subtração, multiplicação e divisão
        if op in ("-", "*", "/"):
            if left_type not in NUMERIC_TYPES or right_type not in NUMERIC_TYPES:
                self._error(
                    f"Operador aritmético '{op}' exige operandos numéricos, mas recebeu '{left_type}' e '{right_type}'.",
                    node.line,
                    node.column,
                )
                node.inferred_type = ERROR_TYPE
                return ERROR_TYPE

            if op == "/" and isinstance(node.right, Literal) and node.right.value == 0:
                self._error(
                    "Divisão por zero literal detectada.",
                    node.right.line,
                    node.right.column,
                )

            res = "float" if "float" in (left_type, right_type) else "int"
            node.inferred_type = res
            return res

        # Resto da divisão inteira
        if op == "%":
            if left_type != "int" or right_type != "int":
                self._error(
                    f"Operador '%' exige operandos 'int', mas recebeu '{left_type}' e '{right_type}'.",
                    node.line,
                    node.column,
                )
                node.inferred_type = ERROR_TYPE
                return ERROR_TYPE

            if isinstance(node.right, Literal) and node.right.value == 0:
                self._error(
                    "Operação de módulo por zero literal detectada.",
                    node.right.line,
                    node.right.column,
                )

            node.inferred_type = "int"
            return "int"

        # Operadores relacionais de ordem
        if op in ("<", "<=", ">", ">="):
            if left_type not in NUMERIC_TYPES or right_type not in NUMERIC_TYPES:
                self._error(
                    f"Operador relacional '{op}' exige operandos numéricos, mas recebeu '{left_type}' e '{right_type}'.",
                    node.line,
                    node.column,
                )
                node.inferred_type = ERROR_TYPE
                return ERROR_TYPE
            node.inferred_type = "bool"
            return "bool"

        # Operadores de igualdade
        if op in ("==", "!="):
            compatible = (left_type == right_type) or (
                left_type in NUMERIC_TYPES and right_type in NUMERIC_TYPES
            )
            if not compatible:
                self._error(
                    f"Operador '{op}' não pode comparar tipos incompatíveis '{left_type}' e '{right_type}'.",
                    node.line,
                    node.column,
                )
                node.inferred_type = ERROR_TYPE
                return ERROR_TYPE
            node.inferred_type = "bool"
            return "bool"

        # Operadores lógicos binários
        if op in ("&&", "||"):
            if left_type != "bool" or right_type != "bool":
                self._error(
                    f"Operador lógico '{op}' exige operandos 'bool', mas recebeu '{left_type}' e '{right_type}'.",
                    node.line,
                    node.column,
                )
                node.inferred_type = ERROR_TYPE
                return ERROR_TYPE
            node.inferred_type = "bool"
            return "bool"

        node.inferred_type = ERROR_TYPE
        return ERROR_TYPE

"""Gerador de código: traduz a AST verificada para o bytecode de pilha.

Depende das anotações deixadas pela análise semântica (`inferred_type` nas
expressões e `symbol` nos nós que citam variáveis), então só aceita programas
sem erros. Cada comando deixa a pilha exatamente como a encontrou.
"""

from __future__ import annotations

from typing import List, Optional

from src.analyzer import AnalysisResult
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
from src.bytecode import BytecodeProgram, Instruction, Op

_ARITHMETIC_OPS = {
    ("+", "int"): Op.IADD,
    ("-", "int"): Op.ISUB,
    ("*", "int"): Op.IMUL,
    ("/", "int"): Op.IDIV,
    ("%", "int"): Op.IMOD,
    ("+", "float"): Op.FADD,
    ("-", "float"): Op.FSUB,
    ("*", "float"): Op.FMUL,
    ("/", "float"): Op.FDIV,
    ("+", "string"): Op.CONCAT,
}

_COMPARISON_OPS = {
    "==": Op.EQ,
    "!=": Op.NE,
    "<": Op.LT,
    "<=": Op.LE,
    ">": Op.GT,
    ">=": Op.GE,
}


def compile_program(result: AnalysisResult) -> BytecodeProgram:
    """Compila um programa aprovado pela análise semântica."""
    if not result.success or result.ast is None:
        raise ValueError("Só é possível gerar código para programas sem erros.")
    generator = _CodeGenerator()
    generator.visit(result.ast)
    slots = sorted(result.symbol_table.all_symbols(), key=lambda symbol: symbol.slot)
    return BytecodeProgram(code=generator.code, slots=slots)


def _type_of(node: ASTNode) -> str:
    return node.literal_type if isinstance(node, Literal) else node.inferred_type


class _Loop:
    """Desvios de `break` e `continue` à espera do endereço de destino."""

    def __init__(self) -> None:
        self.breaks: List[int] = []
        self.continues: List[int] = []


class _CodeGenerator:
    def __init__(self) -> None:
        self.code: List[Instruction] = []
        self._loops: List[_Loop] = []

    def _emit(self, op: Op, node: ASTNode, arg=None) -> int:
        """Acrescenta uma instrução e devolve seu endereço."""
        self.code.append(Instruction(op, arg, node.line, node.column))
        return len(self.code) - 1

    def _patch(self, *addresses: int) -> None:
        """Faz os desvios indicados apontarem para a próxima instrução."""
        for address in addresses:
            self.code[address] = self.code[address]._replace(arg=len(self.code))

    def visit(self, node: ASTNode) -> None:
        getattr(self, f"_visit_{node.__class__.__name__}")(node)

    def _visit_as(self, node: ASTNode, target_type: str) -> None:
        """Avalia a expressão e aplica a promoção int -> float quando necessária."""
        self.visit(node)
        if target_type == "float" and _type_of(node) == "int":
            self._emit(Op.I2F, node)

    # =========================================================================
    # Comandos e blocos
    # =========================================================================

    def _visit_Program(self, node: Program) -> None:
        for stmt in node.statements:
            self.visit(stmt)
        self._emit(Op.HALT, node.statements[-1] if node.statements else node)

    def _visit_Block(self, node: Block) -> None:
        for stmt in node.statements:
            self.visit(stmt)

    def _visit_VarDecl(self, node: VarDecl) -> None:
        if node.initializer is None:
            # Em um laço, a variável não pode herdar o valor da iteração anterior
            self._emit(Op.CLEAR, node, node.symbol.slot)
            return
        self._visit_as(node.initializer, node.var_type)
        self._emit(Op.STORE, node, node.symbol.slot)

    def _visit_Assign(self, node: Assign) -> None:
        self._visit_as(node.value, node.symbol.sym_type)
        self._emit(Op.STORE, node, node.symbol.slot)

    def _visit_IfStmt(self, node: IfStmt) -> None:
        self.visit(node.condition)
        skip_then = self._emit(Op.JMPF, node)
        self.visit(node.then_branch)
        if node.else_branch is None:
            self._patch(skip_then)
            return
        skip_else = self._emit(Op.JMP, node)
        self._patch(skip_then)
        self.visit(node.else_branch)
        self._patch(skip_else)

    def _visit_WhileStmt(self, node: WhileStmt) -> None:
        self._loop(node, node.condition, node.body, update=None)

    def _visit_ForStmt(self, node: ForStmt) -> None:
        if node.init is not None:
            self.visit(node.init)
        self._loop(node, node.condition, node.body, node.update)

    def _loop(
        self,
        node: ASTNode,
        condition: Optional[ASTNode],
        body: Block,
        update: Optional[ASTNode],
    ) -> None:
        start = len(self.code)
        loop = _Loop()
        self._loops.append(loop)
        if condition is not None:
            self.visit(condition)
            loop.breaks.append(self._emit(Op.JMPF, node))
        self.visit(body)
        self._patch(*loop.continues)  # `continue` ainda executa a atualização do `for`
        if update is not None:
            self.visit(update)
        self._emit(Op.JMP, node, start)
        self._patch(*loop.breaks)
        self._loops.pop()

    def _visit_BreakStmt(self, node: BreakStmt) -> None:
        self._loops[-1].breaks.append(self._emit(Op.JMP, node))

    def _visit_ContinueStmt(self, node: ContinueStmt) -> None:
        self._loops[-1].continues.append(self._emit(Op.JMP, node))

    def _visit_PrintStmt(self, node: PrintStmt) -> None:
        self.visit(node.expression)
        self._emit(Op.PRINT, node)

    def _visit_ReadStmt(self, node: ReadStmt) -> None:
        self._emit(Op.READ, node, node.symbol.slot)

    # =========================================================================
    # Expressões
    # =========================================================================

    def _visit_Literal(self, node: Literal) -> None:
        self._emit(Op.PUSH, node, node.value)

    def _visit_Identifier(self, node: Identifier) -> None:
        self._emit(Op.LOAD, node, node.symbol.slot)

    def _visit_UnaryOp(self, node: UnaryOp) -> None:
        self.visit(node.operand)
        if node.operator == "!":
            self._emit(Op.NOT, node)
        else:
            self._emit(Op.INEG if node.inferred_type == "int" else Op.FNEG, node)

    def _visit_BinaryOp(self, node: BinaryOp) -> None:
        if node.operator in ("&&", "||"):
            self._short_circuit(node)
            return
        left_type = _type_of(node.left)
        operand_type = "float" if _type_of(node.right) == "float" else left_type
        self._visit_as(node.left, operand_type)
        self._visit_as(node.right, operand_type)
        if node.operator in _COMPARISON_OPS:
            self._emit(_COMPARISON_OPS[node.operator], node)
        else:
            self._emit(_ARITHMETIC_OPS[node.operator, node.inferred_type], node)

    def _short_circuit(self, node: BinaryOp) -> None:
        """`a && b` equivale a `a ? b : false`; `a || b`, a `!a ? b : true`."""
        self.visit(node.left)
        if node.operator == "||":
            self._emit(Op.NOT, node)
        skip_right = self._emit(Op.JMPF, node)
        self.visit(node.right)
        end = self._emit(Op.JMP, node)
        self._patch(skip_right)
        self._emit(Op.PUSH, node, node.operator == "||")
        self._patch(end)

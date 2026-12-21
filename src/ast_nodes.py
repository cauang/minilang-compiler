"""Definição dos nós da Árvore Sintática Abstrata (AST) da MiniLang."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from typing import Any, Dict, List, Optional, Tuple

from src.symbol_table import Symbol


@dataclass
class ASTNode:
    line: int = 0
    column: int = 0

    def label(self) -> str:
        return self.__class__.__name__

    def children(self) -> List[Tuple[str, Any]]:
        return []

    def to_dict(self) -> Dict[str, Any]:
        """Representação estruturada do nó, pronta para serialização em JSON."""
        data: Dict[str, Any] = {"type": self.__class__.__name__}
        for item in fields(self):
            value = getattr(self, item.name)
            if isinstance(value, ASTNode):
                data[item.name] = value.to_dict()
            elif isinstance(value, list):
                data[item.name] = [child.to_dict() for child in value]
            elif item.name != "symbol":
                data[item.name] = value
        return data

    def format_tree(self) -> str:
        lines: List[str] = [self.label()]
        self._build_tree_lines(self.children(), "", lines)
        return "\n".join(lines)

    @classmethod
    def _build_tree_lines(
        cls,
        items: List[Tuple[str, Any]],
        prefix: str,
        lines: List[str],
    ) -> None:
        total = len(items)
        for index, (edge_label, child) in enumerate(items):
            is_last = index == total - 1
            connector = "└── " if is_last else "├── "
            next_prefix = prefix + ("    " if is_last else "│   ")

            if isinstance(child, ASTNode):
                node_title = f"{edge_label}: {child.label()}" if edge_label else child.label()
                lines.append(f"{prefix}{connector}{node_title}")
                cls._build_tree_lines(child.children(), next_prefix, lines)
            elif isinstance(child, list):
                lines.append(f"{prefix}{connector}{edge_label} [{len(child)}]")
                list_items = [("", elem) for elem in child]
                cls._build_tree_lines(list_items, next_prefix, lines)
            else:
                text = f"{edge_label}: {child}" if edge_label else str(child)
                lines.append(f"{prefix}{connector}{text}")


@dataclass
class Program(ASTNode):
    statements: List[ASTNode] = field(default_factory=list)

    def label(self) -> str:
        return f"Program (lin {self.line}, col {self.column})"

    def children(self) -> List[Tuple[str, Any]]:
        return [("", stmt) for stmt in self.statements]


@dataclass
class Block(ASTNode):
    statements: List[ASTNode] = field(default_factory=list)

    def label(self) -> str:
        return f"Block (lin {self.line}, col {self.column})"

    def children(self) -> List[Tuple[str, Any]]:
        return [("", stmt) for stmt in self.statements]


@dataclass
class VarDecl(ASTNode):
    var_type: str = ""
    name: str = ""
    initializer: Optional[ASTNode] = None
    symbol: Optional[Symbol] = None  # preenchido pela análise semântica

    def label(self) -> str:
        return f"VarDecl({self.var_type} {self.name}) [lin {self.line}, col {self.column}]"

    def children(self) -> List[Tuple[str, Any]]:
        if self.initializer is not None:
            return [("init", self.initializer)]
        return []


@dataclass
class Assign(ASTNode):
    name: str = ""
    value: Optional[ASTNode] = None
    symbol: Optional[Symbol] = None  # preenchido pela análise semântica

    def label(self) -> str:
        return f"Assign({self.name}) [lin {self.line}, col {self.column}]"

    def children(self) -> List[Tuple[str, Any]]:
        return [("valor", self.value)] if self.value is not None else []


@dataclass
class IfStmt(ASTNode):
    condition: Optional[ASTNode] = None
    then_branch: Optional[Block] = None
    else_branch: Optional[ASTNode] = None  # Block ou IfStmt (else if)

    def label(self) -> str:
        return f"IfStmt [lin {self.line}, col {self.column}]"

    def children(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = []
        if self.condition is not None:
            items.append(("cond", self.condition))
        if self.then_branch is not None:
            items.append(("then", self.then_branch))
        if self.else_branch is not None:
            items.append(("else", self.else_branch))
        return items


@dataclass
class WhileStmt(ASTNode):
    condition: Optional[ASTNode] = None
    body: Optional[Block] = None

    def label(self) -> str:
        return f"WhileStmt [lin {self.line}, col {self.column}]"

    def children(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = []
        if self.condition is not None:
            items.append(("cond", self.condition))
        if self.body is not None:
            items.append(("body", self.body))
        return items


@dataclass
class ForStmt(ASTNode):
    init: Optional[ASTNode] = None  # VarDecl | Assign | None
    condition: Optional[ASTNode] = None
    update: Optional[ASTNode] = None  # Assign | None
    body: Optional[Block] = None

    def label(self) -> str:
        return f"ForStmt [lin {self.line}, col {self.column}]"

    def children(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = []
        if self.init is not None:
            items.append(("init", self.init))
        if self.condition is not None:
            items.append(("cond", self.condition))
        if self.update is not None:
            items.append(("update", self.update))
        if self.body is not None:
            items.append(("body", self.body))
        return items


@dataclass
class PrintStmt(ASTNode):
    expression: Optional[ASTNode] = None

    def label(self) -> str:
        return f"PrintStmt [lin {self.line}, col {self.column}]"

    def children(self) -> List[Tuple[str, Any]]:
        return [("expr", self.expression)] if self.expression is not None else []


@dataclass
class ReadStmt(ASTNode):
    name: str = ""
    symbol: Optional[Symbol] = None  # preenchido pela análise semântica

    def label(self) -> str:
        return f"ReadStmt({self.name}) [lin {self.line}, col {self.column}]"


@dataclass
class BreakStmt(ASTNode):
    def label(self) -> str:
        return f"BreakStmt [lin {self.line}, col {self.column}]"


@dataclass
class ContinueStmt(ASTNode):
    def label(self) -> str:
        return f"ContinueStmt [lin {self.line}, col {self.column}]"


@dataclass
class BinaryOp(ASTNode):
    operator: str = ""
    left: Optional[ASTNode] = None
    right: Optional[ASTNode] = None
    inferred_type: Optional[str] = None

    def label(self) -> str:
        type_info = f" : {self.inferred_type}" if self.inferred_type else ""
        return f"BinaryOp('{self.operator}'){type_info} [lin {self.line}, col {self.column}]"

    def children(self) -> List[Tuple[str, Any]]:
        items: List[Tuple[str, Any]] = []
        if self.left is not None:
            items.append(("esq", self.left))
        if self.right is not None:
            items.append(("dir", self.right))
        return items


@dataclass
class UnaryOp(ASTNode):
    operator: str = ""
    operand: Optional[ASTNode] = None
    inferred_type: Optional[str] = None

    def label(self) -> str:
        type_info = f" : {self.inferred_type}" if self.inferred_type else ""
        return f"UnaryOp('{self.operator}'){type_info} [lin {self.line}, col {self.column}]"

    def children(self) -> List[Tuple[str, Any]]:
        return [("op", self.operand)] if self.operand is not None else []


@dataclass
class Literal(ASTNode):
    value: Any = None
    literal_type: str = ""

    def label(self) -> str:
        # Notação JSON: strings com escapes em uma única linha e booleanos como na linguagem
        repr_val = json.dumps(self.value, ensure_ascii=False)
        return f"Literal({self.literal_type}: {repr_val}) [lin {self.line}, col {self.column}]"


@dataclass
class Identifier(ASTNode):
    name: str = ""
    inferred_type: Optional[str] = None
    symbol: Optional[Symbol] = None  # preenchido pela análise semântica

    def label(self) -> str:
        type_info = f" : {self.inferred_type}" if self.inferred_type else ""
        return f"Identifier({self.name}){type_info} [lin {self.line}, col {self.column}]"

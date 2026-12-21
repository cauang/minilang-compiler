"""Tabela de Símbolos com suporte a escopos léxicos aninhados."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Symbol:
    name: str
    sym_type: str
    scope_id: int
    scope_name: str
    line: int
    column: int
    slot: int  # posição da variável na memória da máquina virtual
    category: str = "variável"
    initialized: bool = False
    used: bool = False


@dataclass
class Scope:
    scope_id: int
    name: str
    depth: int
    parent: Optional[Scope] = None
    symbols: Dict[str, Symbol] = field(default_factory=dict)

    def declare(self, symbol: Symbol) -> Optional[Symbol]:
        """Insere um símbolo no escopo atual.

        Retorna o símbolo já existente caso haja redeclaração no mesmo escopo;
        retorna None em caso de sucesso.
        """
        existing = self.symbols.get(symbol.name)
        if existing is not None:
            return existing
        self.symbols[symbol.name] = symbol
        return None

    def lookup_local(self, name: str) -> Optional[Symbol]:
        return self.symbols.get(name)

    def lookup(self, name: str) -> Optional[Symbol]:
        scope: Optional[Scope] = self
        while scope is not None:
            found = scope.symbols.get(name)
            if found is not None:
                return found
            scope = scope.parent
        return None


class SymbolTable:
    """Gerencia a pilha de escopos e mantém o registro completo de símbolos."""

    def __init__(self) -> None:
        self._next_scope_id = 1
        self._next_slot = 0
        self.global_scope = Scope(scope_id=0, name="global", depth=0, parent=None)
        self.current_scope: Scope = self.global_scope
        self.all_scopes: List[Scope] = [self.global_scope]

    def enter_scope(self, kind: str) -> Scope:
        scope_id = self._next_scope_id
        self._next_scope_id += 1
        scope_name = f"{kind}#{scope_id}"
        new_scope = Scope(
            scope_id=scope_id,
            name=scope_name,
            depth=self.current_scope.depth + 1,
            parent=self.current_scope,
        )
        self.all_scopes.append(new_scope)
        self.current_scope = new_scope
        return new_scope

    def exit_scope(self) -> None:
        if self.current_scope.parent is not None:
            self.current_scope = self.current_scope.parent

    def declare(
        self,
        name: str,
        sym_type: str,
        line: int,
        column: int,
        initialized: bool = False,
        category: str = "variável",
    ) -> Optional[Symbol]:
        """Declara símbolo no escopo atual; retorna o conflito se já existir."""
        symbol = Symbol(
            name=name,
            sym_type=sym_type,
            scope_id=self.current_scope.scope_id,
            scope_name=self.current_scope.name,
            line=line,
            column=column,
            slot=self._next_slot,
            category=category,
            initialized=initialized,
        )
        existing = self.current_scope.declare(symbol)
        if existing is None:
            self._next_slot += 1
        return existing

    def lookup(self, name: str) -> Optional[Symbol]:
        return self.current_scope.lookup(name)

    def all_symbols(self) -> List[Symbol]:
        symbols: List[Symbol] = []
        for scope in self.all_scopes:
            symbols.extend(scope.symbols.values())
        return symbols

    def format_table(self) -> str:
        symbols = self.all_symbols()
        if not symbols:
            return "(Tabela de símbolos vazia)"

        headers = [
            "Escopo",
            "Prof.",
            "Nome",
            "Tipo",
            "Categoria",
            "Decl. (L:C)",
            "Inicializada",
            "Usada",
        ]
        scope_depth_map = {s.scope_id: s.depth for s in self.all_scopes}
        rows = [
            [
                sym.scope_name,
                str(scope_depth_map[sym.scope_id]),
                sym.name,
                sym.sym_type,
                sym.category,
                f"{sym.line}:{sym.column}",
                "Sim" if sym.initialized else "Não",
                "Sim" if sym.used else "Não",
            ]
            for sym in symbols
        ]

        widths = [max(len(headers[i]), *(len(row[i]) for row in rows)) for i in range(len(headers))]

        def fmt_row(cols: List[str]) -> str:
            return "│ " + " │ ".join(col.ljust(widths[i]) for i, col in enumerate(cols)) + " │"

        top = "┌─" + "─┬─".join("─" * w for w in widths) + "─┐"
        mid = "├─" + "─┼─".join("─" * w for w in widths) + "─┤"
        bot = "└─" + "─┴─".join("─" * w for w in widths) + "─┘"

        lines = [top, fmt_row(headers), mid]
        lines.extend(fmt_row(r) for r in rows)
        lines.append(bot)
        return "\n".join(lines)

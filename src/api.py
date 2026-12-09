"""FastAPI REST interface for the MiniLang lexical, syntax, and semantic analyzer."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from src.analyzer import MiniLangAnalyzer
from src.errors import Diagnostic

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


class AnalyzeRequest(BaseModel):
    source: str = Field(
        ...,
        min_length=1,
        max_length=50000,
        description="Codigo-fonte em MiniLang para analise lexica, sintatica e semantica",
    )
    include_tokens: bool = Field(
        default=True,
        description="Incluir a lista completa de tokens reconhecidos na resposta",
    )


class TokenSchema(BaseModel):
    type: str
    value: Any
    line: int
    column: int


class DiagnosticSchema(BaseModel):
    phase: str
    message: str
    line: int
    column: int


class AnalyzeResponse(BaseModel):
    success: bool
    tokens: list[TokenSchema]
    ast_tree: str | None
    symbol_table: str
    lexical_errors: list[DiagnosticSchema]
    syntax_errors: list[DiagnosticSchema]
    semantic_errors: list[DiagnosticSchema]
    warnings: list[DiagnosticSchema]


class ExampleItem(BaseModel):
    name: str
    source: str


def _serialize_diagnostics(items: list[Diagnostic]) -> list[DiagnosticSchema]:
    return [
        DiagnosticSchema(
            phase=item.phase.value,
            message=item.message,
            line=item.line,
            column=item.column,
        )
        for item in items
    ]


app = FastAPI(
    title="MiniLang Compiler API",
    version="1.0.0",
    description=(
        "Analisador lexico, sintatico (LALR(1)) e semantico para a linguagem MiniLang "
        "em Python + PLY, disponivel via CLI e REST API."
    ),
)

_analyzer = MiniLangAnalyzer(write_tables=False, debug=False)


@app.get("/health", tags=["System"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "minilang-compiler"}


@app.get("/api/v1/examples", response_model=list[ExampleItem], tags=["Examples"])
def list_examples() -> list[ExampleItem]:
    if not EXAMPLES_DIR.is_dir():
        return []
    return [
        ExampleItem(name=path.name, source=path.read_text(encoding="utf-8"))
        for path in sorted(EXAMPLES_DIR.glob("*.ml"))
    ]


@app.post("/api/v1/analyze", response_model=AnalyzeResponse, tags=["Compiler"])
def analyze_code(payload: AnalyzeRequest) -> AnalyzeResponse:
    result = _analyzer.analyze(payload.source)
    tokens = (
        [
            TokenSchema(type=t.type, value=t.value, line=t.line, column=t.column)
            for t in result.tokens
        ]
        if payload.include_tokens
        else []
    )
    return AnalyzeResponse(
        success=result.success,
        tokens=tokens,
        ast_tree=result.ast.format_tree() if result.ast is not None else None,
        symbol_table=result.symbol_table.format_table(),
        lexical_errors=_serialize_diagnostics(result.lexical_errors),
        syntax_errors=_serialize_diagnostics(result.syntax_errors),
        semantic_errors=_serialize_diagnostics(result.semantic_errors),
        warnings=_serialize_diagnostics(result.warnings),
    )

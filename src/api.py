"""FastAPI REST interface for the MiniLang compiler: analysis, bytecode and execution."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from src.analyzer import MiniLangAnalyzer
from src.bytecode import disassemble
from src.codegen import compile_program
from src.errors import Diagnostic
from src.vm import VirtualMachine, VMLimits

PLAYGROUND_HTML = (Path(__file__).resolve().parent / "static" / "index.html").read_text(
    encoding="utf-8"
)
EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"

# Limites para executar código não confiável; ver "Limites" no README
RUN_LIMITS = VMLimits(max_steps=1_000_000, max_output_chars=65_536, max_string_length=4_096)


class AnalyzeRequest(BaseModel):
    source: str = Field(
        ...,
        min_length=1,
        max_length=50000,
        description="Código-fonte em MiniLang",
    )
    include_tokens: bool = Field(
        default=True,
        description="Incluir a lista completa de tokens reconhecidos na resposta",
    )


class RunRequest(BaseModel):
    source: str = Field(..., min_length=1, max_length=50000, description="Código-fonte em MiniLang")
    stdin: str = Field(
        default="",
        max_length=10000,
        description="Entrada do programa: cada read() consome uma linha",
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
    ast: dict[str, Any] | None = Field(description="AST estruturada; nula se não foi construída")
    bytecode: str | None = Field(description="Disassembly; nulo se houver erros")
    symbol_table: str
    lexical_errors: list[DiagnosticSchema]
    syntax_errors: list[DiagnosticSchema]
    semantic_errors: list[DiagnosticSchema]
    warnings: list[DiagnosticSchema]


class RunResponse(BaseModel):
    success: bool
    output: str = Field(description="Tudo o que o programa imprimiu, mesmo que tenha falhado")
    steps: int = Field(description="Instruções executadas")
    errors: list[DiagnosticSchema] = Field(description="Erros de compilação ou de execução")
    warnings: list[DiagnosticSchema]


class ExampleItem(BaseModel):
    name: str
    source: str
    stdin: str = Field(description="Entrada sugerida para executar o exemplo")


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
        "Compilador da linguagem MiniLang: análise léxica, sintática (LALR(1)) e semântica, "
        "geração de bytecode e execução em máquina virtual com limites."
    ),
)

_analyzer = MiniLangAnalyzer()


@app.exception_handler(RequestValidationError)
def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # O padrão do FastAPI devolve a entrada recebida; com um surrogate isolado (válido em
    # JSON, mas não em UTF-8) a própria resposta de erro falharia com 500
    detail = [{key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def playground() -> str:
    return PLAYGROUND_HTML


@app.get("/health", tags=["System"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "minilang-compiler"}


@app.get("/api/v1/examples", response_model=list[ExampleItem], tags=["Examples"])
def list_examples() -> list[ExampleItem]:
    if not EXAMPLES_DIR.is_dir():
        return []
    return [
        ExampleItem(
            name=path.name,
            source=path.read_text(encoding="utf-8"),
            stdin=stdin.read_text(encoding="utf-8") if stdin.is_file() else "",
        )
        for path in sorted(EXAMPLES_DIR.glob("*.ml"))
        for stdin in [path.with_suffix(".in")]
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
        ast=result.ast.to_dict() if result.ast is not None else None,
        bytecode=disassemble(compile_program(result)) if result.success else None,
        symbol_table=result.symbol_table.format_table(),
        lexical_errors=_serialize_diagnostics(result.lexical_errors),
        syntax_errors=_serialize_diagnostics(result.syntax_errors),
        semantic_errors=_serialize_diagnostics(result.semantic_errors),
        warnings=_serialize_diagnostics(result.warnings),
    )


@app.post("/api/v1/run", response_model=RunResponse, tags=["Compiler"])
def run_code(payload: RunRequest) -> RunResponse:
    """Compila e executa o programa em uma VM sem acesso a arquivos, rede ou Python."""
    result = _analyzer.analyze(payload.source)
    warnings = _serialize_diagnostics(result.warnings)
    if not result.success:
        return RunResponse(
            success=False,
            output="",
            steps=0,
            errors=_serialize_diagnostics(result.all_errors),
            warnings=warnings,
        )

    output: list[str] = []
    machine = VirtualMachine(
        compile_program(result), io.StringIO(payload.stdin).readline, output.append, RUN_LIMITS
    )
    execution = machine.run()
    return RunResponse(
        success=execution.success,
        output="".join(output),
        steps=execution.steps,
        errors=_serialize_diagnostics([execution.error] if execution.error else []),
        warnings=warnings,
    )

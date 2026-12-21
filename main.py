#!/usr/bin/env python3
"""Interface de linha de comando do compilador MiniLang: análise, bytecode e execução."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List

from src.analyzer import AnalysisResult, MiniLangAnalyzer
from src.bytecode import disassemble
from src.codegen import compile_program
from src.vm import VirtualMachine

EXIT_INVALID_SOURCE = 1
EXIT_FILE_ERROR = 2
EXIT_RUNTIME_ERROR = 3


def format_tokens(result: AnalysisResult) -> str:
    if not result.tokens:
        return "(Nenhum token encontrado)"
    lines = [f"{'Linha:Col':<10} {'Tipo':<14} {'Valor'}", "-" * 48]
    for tok in result.tokens:
        pos = f"{tok.line}:{tok.column}"
        lines.append(f"{pos:<10} {tok.type:<14} {tok.value!r}")
    return "\n".join(lines)


def print_report(
    filepath: str,
    result: AnalysisResult,
    show_tokens: bool = False,
    show_bytecode: bool = False,
) -> None:
    sep = "=" * 78
    print(sep)
    print(f"ARQUIVO ANALISADO: {filepath}")
    print(sep)

    if show_tokens:
        print("\n[1] TOKENS RECONHECIDOS (ANÁLISE LÉXICA)")
        print("-" * 78)
        print(format_tokens(result))

    print("\n[2] ÁRVORE SINTÁTICA ABSTRATA (AST)")
    print("-" * 78)
    if result.ast is not None:
        print(result.ast.format_tree())
    else:
        print("(AST não pôde ser construída devido a erros sintáticos graves.)")

    print("\n[3] TABELA DE SÍMBOLOS")
    print("-" * 78)
    print(result.symbol_table.format_table())

    print("\n[4] DIAGNÓSTICOS (ERROS E AVISOS)")
    print("-" * 78)
    all_errors = result.all_errors
    if not all_errors and not result.warnings:
        print("Nenhum erro ou aviso encontrado. Código-fonte válido!")
    else:
        for err in all_errors:
            print(err.format(result.source))
            print()
        for warn in result.warnings:
            print(warn.format(result.source))
            print()

    if show_bytecode:
        print("\n[5] BYTECODE")
        print("-" * 78)
        if result.success:
            print(disassemble(compile_program(result)))
        else:
            print("(Bytecode não gerado: o programa contém erros.)")

    print(sep)
    status = (
        "APROVADO (0 erros)"
        if result.success
        else (
            f"REPROVADO ({len(result.lexical_errors)} léxico(s), "
            f"{len(result.syntax_errors)} sintático(s), "
            f"{len(result.semantic_errors)} semântico(s))"
        )
    )
    print(f"RESULTADO FINAL: {status} | Avisos: {len(result.warnings)}")
    print(sep)


def run_program(result: AnalysisResult) -> int:
    """Executa o programa: a saída vai para stdout e os diagnósticos para stderr."""
    for diagnostic in [*result.all_errors, *result.warnings]:
        print(diagnostic.format(result.source), file=sys.stderr)
    if not result.success:
        return EXIT_INVALID_SOURCE

    machine = VirtualMachine(compile_program(result), sys.stdin.readline, sys.stdout.write)
    execution = machine.run()
    if execution.error is not None:
        sys.stdout.flush()
        print(execution.error.format(result.source), file=sys.stderr)
        return EXIT_RUNTIME_ERROR
    return 0


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compilador da MiniLang: análise, geração de bytecode e execução."
    )
    parser.add_argument(
        "files",
        nargs="+",
        help="Caminho(s) para arquivo(s) fonte .ml a serem analisados.",
    )
    parser.add_argument(
        "--tokens",
        action="store_true",
        help="Exibe também a lista completa de tokens reconhecidos na fase léxica.",
    )
    parser.add_argument(
        "--bytecode",
        action="store_true",
        help="Exibe também o bytecode gerado para programas sem erros.",
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="Executa o programa e mostra apenas a saída dele, sem o relatório de análise.",
    )
    args = parser.parse_args(argv)
    if args.run and (args.tokens or args.bytecode):
        parser.error("--run não pode ser combinado com --tokens ou --bytecode")

    analyzer = MiniLangAnalyzer()
    exit_code = 0

    for file_arg in args.files:
        path = Path(file_arg)
        if not path.is_file():
            print(f"Erro: arquivo não encontrado -> {file_arg}", file=sys.stderr)
            exit_code = max(exit_code, EXIT_FILE_ERROR)
            continue
        try:
            source = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"Erro: não foi possível ler {file_arg} -> {exc}", file=sys.stderr)
            exit_code = max(exit_code, EXIT_FILE_ERROR)
            continue

        result = analyzer.analyze(source)
        if args.run:
            exit_code = max(exit_code, run_program(result))
            continue
        print_report(str(path), result, show_tokens=args.tokens, show_bytecode=args.bytecode)
        if not result.success:
            exit_code = max(exit_code, EXIT_INVALID_SOURCE)

    return exit_code


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None

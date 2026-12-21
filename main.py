#!/usr/bin/env python3
"""Interface CLI executável do Analisador Léxico, Sintático e Semântico da MiniLang."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List

from src.analyzer import AnalysisResult, MiniLangAnalyzer


def format_tokens(result: AnalysisResult) -> str:
    if not result.tokens:
        return "(Nenhum token encontrado)"
    lines = [f"{'Linha:Col':<10} {'Tipo':<14} {'Valor'}", "-" * 48]
    for tok in result.tokens:
        pos = f"{tok.line}:{tok.column}"
        lines.append(f"{pos:<10} {tok.type:<14} {tok.value!r}")
    return "\n".join(lines)


def print_report(filepath: str, result: AnalysisResult, show_tokens: bool = False) -> None:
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


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analisador Léxico, Sintático e Semântico da MiniLang (Python + PLY)."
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
    args = parser.parse_args(argv)

    analyzer = MiniLangAnalyzer()
    exit_code = 0

    for file_arg in args.files:
        path = Path(file_arg)
        if not path.is_file():
            print(f"Erro: arquivo não encontrado -> {file_arg}", file=sys.stderr)
            exit_code = 2
            continue
        source = path.read_text(encoding="utf-8")
        result = analyzer.analyze(source)
        print_report(str(path), result, show_tokens=args.tokens)
        if not result.success:
            exit_code = 1

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

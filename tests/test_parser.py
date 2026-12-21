"""Testes do parser: precedência, associatividade, recuperação de erros e limites."""

import pytest

from src.analyzer import MAX_AST_DEPTH, MiniLangAnalyzer
from src.ast_nodes import BinaryOp, Identifier, IfStmt, Literal, UnaryOp
from src.parser import MiniLangParser


@pytest.fixture(scope="module")
def parser() -> MiniLangParser:
    return MiniLangParser()


def shape(node) -> str:
    """Escreve a expressão com todos os parênteses explícitos."""
    if isinstance(node, BinaryOp):
        return f"({shape(node.left)} {node.operator} {shape(node.right)})"
    if isinstance(node, UnaryOp):
        return f"({node.operator}{shape(node.operand)})"
    if isinstance(node, Literal):
        return str(node.value)
    assert isinstance(node, Identifier)
    return node.name


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("a - b - c", "((a - b) - c)"),
        ("a / b * c % d", "(((a / b) * c) % d)"),
        ("a + b * -c", "(a + (b * (-c)))"),
        ("(a + b) * c", "((a + b) * c)"),
        ("- -a", "(-(-a))"),
        ("!a == b", "((!a) == b)"),
        ("a + 1 < b * 2", "((a + 1) < (b * 2))"),
        ("a < b == c > d", "((a < b) == (c > d))"),
        ("a || b && c || d", "((a || (b && c)) || d)"),
        ("a && b == c", "(a && (b == c))"),
    ],
)
def test_expression_shape(parser, source, expected):
    ast = parser.parse(f"x = {source};")
    assert parser.errors == []
    assert shape(ast.statements[0].value) == expected


def test_else_if_chain_nests_in_else_branch(parser):
    ast = parser.parse("if (a) {} else if (b) {} else {}")
    outer = ast.statements[0]
    assert isinstance(outer.else_branch, IfStmt)
    assert outer.else_branch.else_branch is not None


def test_empty_program(parser):
    assert parser.parse("").statements == []
    assert parser.errors == []


def test_recovery_reports_every_bad_statement(parser):
    ast = parser.parse("int a = ;\nint b = 1;\nb = * 2;\nprint(b);")
    assert [error.line for error in parser.errors] == [1, 3]
    assert len(ast.statements) == 2


def test_unexpected_end_of_file_points_past_last_character(parser):
    assert parser.parse("int x = 1;\nprint(x)\n\n") is None
    (error,) = parser.errors
    assert "Fim inesperado" in error.message
    assert (error.line, error.column) == (2, 9)


def test_error_message_uses_language_spelling(parser):
    parser.parse("int true;")
    assert "'true'" in parser.errors[0].message


@pytest.mark.parametrize(
    "source",
    [
        "int x = " + "-" * 20_000 + "1;",
        "int x = " + "1 + " * 10_000 + "1;",
        "{" * 20_000 + "}" * 20_000,
        "if (true) {} else " * 2_000 + "{}",
    ],
    ids=["unary", "binary-chain", "blocks", "else-if"],
)
def test_deeply_nested_source_is_a_diagnostic(source):
    result = MiniLangAnalyzer().analyze(source)
    assert result.ast is None
    (error,) = result.all_errors
    assert "aninhado demais" in error.message


def test_depth_limit_boundary():
    # Program -> VarDecl -> n operadores -> literal
    operators = MAX_AST_DEPTH - 3
    analyzer = MiniLangAnalyzer()
    assert analyzer.analyze(f"int x = {'-' * operators}1;").success
    assert not analyzer.analyze(f"int x = {'-' * (operators + 1)}1;").success

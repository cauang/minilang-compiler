"""Testes das regras semânticas: tipos, escopos, avisos e controle de fluxo."""

import pytest

from src.analyzer import MiniLangAnalyzer

ANALYZER = MiniLangAnalyzer()


def errors(source: str) -> list[str]:
    return [error.message for error in ANALYZER.analyze(source).semantic_errors]


@pytest.mark.parametrize(
    ("statement", "message"),
    [
        ('"a" + 1', "Operador '+' incompatível"),
        ("true + true", "Operador '+' incompatível"),
        ('"a" * 2', "Operador aritmético '*' exige"),
        ("1.5 % 2", "Operador '%' exige operandos 'int'"),
        ("5 % 0", "módulo por zero literal"),
        ("5 / 0", "Divisão por zero literal"),
        ("5 / 0.0", "Divisão por zero literal"),
        ('"a" < "b"', "Operador relacional '<' exige"),
        ("1 == true", "não pode comparar tipos incompatíveis"),
        ("1 && true", "Operador lógico '&&' exige"),
        ("!1", "Operador lógico '!' exige"),
        ("-true", "Operador unário '-' exige"),
    ],
)
def test_operator_type_errors(statement, message):
    (error,) = errors(f"print({statement});")
    assert message in error


def test_error_type_does_not_cascade():
    assert len(errors("int x = -(ausente + 1) * 2; bool b = !(ausente2 && true);")) == 2


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("int x; x = 1.5;", "Incompatibilidade de tipos na atribuição"),
        ("bool b = 1;", "Incompatibilidade de tipos na inicialização"),
        ("read(x);", "em 'read' não foi declarada"),
        ("if (1) {}", "Condição do comando 'if'"),
        ("while (1.0) {}", "Condição do laço 'while'"),
        ('for (; "x";) {}', "Condição do laço 'for'"),
        ("for (int i = 0;;) { int i = 1; }", "Redeclaração da variável 'i'"),
        ("int x = x;", "Variável 'x' não foi declarada"),
        ("if (true) { break; }", "Comando 'break' só pode"),
        ("while (false) {} continue;", "Comando 'continue' só pode"),
    ],
)
def test_statement_errors(source, message):
    (error,) = errors(source)
    assert message in error


def test_int_is_accepted_where_float_is_expected():
    assert errors("float x = 1; x = 2; print(x == 2);") == []


def test_break_is_allowed_in_blocks_nested_in_loops():
    assert errors("while (true) { if (true) { { break; } } }") == []


def test_initializer_sees_the_outer_variable():
    assert errors("int x = 1; { int x = x + 1; print(x); }") == []


def test_read_initializes_variable():
    assert ANALYZER.analyze("int x; read(x); print(x);").warnings == []

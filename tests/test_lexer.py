"""Testes do analisador léxico: tokens, posições, literais e erros."""

import pytest

from src.errors import Diagnostic, DiagnosticPhase
from src.lexer import INT_MAX, MiniLangLexer


@pytest.fixture
def lexer() -> MiniLangLexer:
    return MiniLangLexer()


def types(lexer: MiniLangLexer, source: str) -> list[str]:
    return [tok.type for tok in lexer.tokenize(source)]


def test_longest_operator_wins(lexer):
    assert types(lexer, "== = <= < != ! && ||") == [
        *("EQ", "ASSIGN", "LE", "LT", "NEQ", "NOT", "AND", "OR")
    ]


def test_keywords_are_not_prefix_matched(lexer):
    assert types(lexer, "if iff int inteiro") == ["IF", "ID", "INT", "ID"]


def test_line_and_column_after_comments(lexer):
    tokens = lexer.tokenize("/* a\nb */ int x; // fim\n  x")
    assert [(t.type, t.line, t.column) for t in tokens] == [
        ("INT", 2, 6),
        ("ID", 2, 10),
        ("SEMI", 2, 11),
        ("ID", 3, 3),
    ]


def test_string_escapes(lexer):
    (token,) = lexer.tokenize(r'"a\n\t\"\\ // /* fim"')
    assert token.value == 'a\n\t"\\ // /* fim'


def test_state_is_reset_between_runs(lexer):
    lexer.tokenize("@\n\n@")
    (token,) = lexer.tokenize("x")
    assert (token.line, lexer.errors) == (1, [])


def test_int_literal_limits(lexer):
    assert lexer.tokenize(str(INT_MAX))[0].value == INT_MAX
    assert lexer.tokenize("0" * 5000 + "7")[0].value == 7
    assert lexer.errors == []


@pytest.mark.parametrize("literal", [str(INT_MAX + 1), "9" * 5000, "9" * 400 + ".0"])
def test_out_of_range_literals_are_lexical_errors(lexer, literal):
    lexer.tokenize(f"x = {literal};")
    (error,) = lexer.errors
    assert error.phase == DiagnosticPhase.LEXICAL
    assert "fora do intervalo" in error.message
    assert (error.line, error.column) == (1, 5)


def test_only_ascii_digits_form_numbers(lexer):
    assert lexer.tokenize("٣") == []
    assert "Caractere inválido" in lexer.errors[0].message


def test_caret_is_aligned_with_tabs_and_ignores_exotic_line_separators():
    source = '"\u2028"\r\n\t@\r\n'
    text = Diagnostic(DiagnosticPhase.LEXICAL, "msg", 2, 2).format(source)
    assert text.splitlines()[1:] == ["       2 | \t@", "         | \t^"]

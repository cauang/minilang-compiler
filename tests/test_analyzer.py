"""Suíte de testes automatizados para o analisador MiniLang (PLY)."""

from __future__ import annotations

import contextlib
import io
import unittest
from pathlib import Path

from src.analyzer import MiniLangAnalyzer
from src.errors import DiagnosticPhase
from src.parser import MiniLangParser

ROOT_DIR = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = ROOT_DIR / "examples"


class TestMiniLangAnalyzer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.analyzer = MiniLangAnalyzer(write_tables=False)

    def test_grammar_has_no_lalr_conflicts(self) -> None:
        """Verifica se a gramática LALR(1) gerada pelo PLY tem zero conflitos."""
        stderr_buf = io.StringIO()
        with contextlib.redirect_stderr(stderr_buf):
            parser_obj = MiniLangParser(write_tables=False, debug=False)
        self.assertIsNotNone(parser_obj.parser)
        self.assertEqual(
            stderr_buf.getvalue(), "", f"Avisos/conflitos PLY: {stderr_buf.getvalue()}"
        )

    def test_valid_complete_example(self) -> None:
        source = (EXAMPLES_DIR / "valido_completo.ml").read_text(encoding="utf-8")
        result = self.analyzer.analyze(source)
        self.assertTrue(result.success, f"Erros inesperados: {result.all_errors}")
        self.assertEqual(result.warnings, [])
        self.assertIsNotNone(result.ast)
        # Escopo global + escopos internos criados
        self.assertGreaterEqual(len(result.symbol_table.all_scopes), 5)

    def test_valid_scopes_example(self) -> None:
        source = (EXAMPLES_DIR / "valido_escopos.ml").read_text(encoding="utf-8")
        result = self.analyzer.analyze(source)
        self.assertTrue(result.success, f"Erros inesperados: {result.all_errors}")
        self.assertEqual(result.warnings, [])
        names = [s.name for s in result.symbol_table.all_symbols()]
        # 'x' aparece duas vezes: global e sombra no escopo do if
        self.assertEqual(names.count("x"), 2)

    def test_lexical_errors_with_line_and_column(self) -> None:
        source = (EXAMPLES_DIR / "invalido_lexico.ml").read_text(encoding="utf-8")
        result = self.analyzer.analyze(source)
        self.assertFalse(result.success)
        self.assertGreaterEqual(len(result.lexical_errors), 4)
        positions = [(e.line, e.column) for e in result.lexical_errors]
        self.assertIn((2, 16), positions)  # '@'
        self.assertIn((3, 15), positions)  # '$'
        self.assertIn((4, 19), positions)  # string não fechada
        self.assertIn((6, 1), positions)  # comentário não fechado

    def test_syntax_errors_detected(self) -> None:
        source = (EXAMPLES_DIR / "invalido_sintatico.ml").read_text(encoding="utf-8")
        result = self.analyzer.analyze(source)
        self.assertFalse(result.success)
        self.assertGreaterEqual(len(result.syntax_errors), 2)
        for err in result.syntax_errors:
            self.assertEqual(err.phase, DiagnosticPhase.SYNTAX)
            self.assertGreaterEqual(err.line, 1)
            self.assertGreaterEqual(err.column, 1)

    def test_semantic_errors_example(self) -> None:
        source = (EXAMPLES_DIR / "invalido_semantico.ml").read_text(encoding="utf-8")
        result = self.analyzer.analyze(source)
        self.assertFalse(result.success)
        self.assertEqual(len(result.lexical_errors), 0)
        self.assertEqual(len(result.syntax_errors), 0)
        self.assertGreaterEqual(len(result.semantic_errors), 12)

        messages = "\n".join(e.message for e in result.semantic_errors)
        self.assertIn("Redeclaração da variável 'x'", messages)
        self.assertIn("Incompatibilidade de tipos na inicialização de 'inteiro'", messages)
        self.assertIn("Incompatibilidade de tipos na inicialização de 'truncado'", messages)
        self.assertIn("Variável 'y' utilizada em atribuição não foi declarada", messages)
        self.assertIn("Variável 'naoExiste' não foi declarada", messages)
        self.assertIn("Condição do comando 'if' deve ser do tipo 'bool'", messages)
        self.assertIn("Variável 'interno' não foi declarada", messages)
        self.assertIn("Condição do laço 'while' deve ser do tipo 'bool'", messages)
        self.assertIn("Operador '%' exige operandos 'int'", messages)
        self.assertIn("Operador aritmético '-' exige operandos numéricos", messages)
        self.assertIn("Operador lógico '&&' exige operandos 'bool'", messages)
        self.assertIn("Divisão por zero literal", messages)
        self.assertIn("Comando 'break' só pode ser utilizado dentro de laços", messages)

    def test_precedence_and_associativity_in_ast(self) -> None:
        """Garante que 1 + 2 * 3 constrói BinaryOp('+', 1, BinaryOp('*', 2, 3))."""
        source = "int r = 1 + 2 * 3; print(r);"
        result = self.analyzer.analyze(source)
        self.assertTrue(result.success)
        tree = result.ast.format_tree()
        self.assertIn("BinaryOp('+') : int", tree)
        self.assertIn("BinaryOp('*') : int", tree)
        self.assertLess(tree.index("BinaryOp('+')"), tree.index("BinaryOp('*')"))

    def test_uninitialized_and_unused_warnings(self) -> None:
        source = "int a;\nint b = a + 1;\n"
        result = self.analyzer.analyze(source)
        self.assertTrue(result.success)
        self.assertEqual(len(result.warnings), 2)
        msgs = "\n".join(w.message for w in result.warnings)
        self.assertIn("utilizada antes de ser inicializada", msgs)
        self.assertIn("nunca utilizada", msgs)

    def test_for_scope_isolation(self) -> None:
        source = """
        for (int i = 0; i < 3; i = i + 1) {
            print(i);
        }
        print(i);
        """
        result = self.analyzer.analyze(source)
        self.assertFalse(result.success)
        self.assertEqual(len(result.semantic_errors), 1)
        self.assertIn("Variável 'i' não foi declarada", result.semantic_errors[0].message)

    def test_continue_outside_loop(self) -> None:
        source = "continue;"
        result = self.analyzer.analyze(source)
        self.assertFalse(result.success)
        self.assertIn("continue", result.semantic_errors[0].message)


if __name__ == "__main__":
    unittest.main()

"""Especificação do analisador sintático da MiniLang usando PLY (ply.yacc).

No ecossistema Python/PLY, este módulo cumpre o papel equivalente a um
arquivo `.cup` / `.y`, definindo a gramática livre de contexto (GLC) nas
docstrings das produções, construindo a Árvore Sintática Abstrata (AST)
e tratando erros sintáticos com linha e coluna.
"""

from __future__ import annotations

from typing import List, Optional

import ply.yacc as yacc

from src.ast_nodes import (
    Assign,
    ASTNode,
    BinaryOp,
    Block,
    BreakStmt,
    ContinueStmt,
    ForStmt,
    Identifier,
    IfStmt,
    Literal,
    PrintStmt,
    Program,
    ReadStmt,
    UnaryOp,
    VarDecl,
    WhileStmt,
)
from src.errors import Diagnostic, DiagnosticPhase
from src.lexer import MiniLangLexer, find_column, tokens


class MiniLangParser:
    """Analisador sintático LALR(1) gerado pelo PLY (ply.yacc)."""

    tokens = tokens
    start = "program"

    def __init__(self) -> None:
        self.lexer_wrapper = MiniLangLexer()
        self.source: str = ""
        self.errors: List[Diagnostic] = []
        # As tabelas LALR(1) são geradas em memória (poucos milissegundos): nada é
        # gravado em disco, então o pacote roda em sistema de arquivos somente leitura.
        self.parser = yacc.yacc(module=self, write_tables=False, debug=False)

    def _col(self, p: yacc.YaccProduction, index: int) -> int:
        return find_column(self.source, p.lexpos(index))

    # =========================================================================
    # Programa e lista de comandos
    # =========================================================================

    def p_program(self, p: yacc.YaccProduction) -> None:
        "program : stmt_list"
        stmts = p[1]
        line = stmts[0].line if stmts else 1
        col = stmts[0].column if stmts else 1
        p[0] = Program(statements=stmts, line=line, column=col)

    def p_stmt_list_append(self, p: yacc.YaccProduction) -> None:
        "stmt_list : stmt_list stmt"
        if p[2] is not None:
            p[1].append(p[2])
        p[0] = p[1]

    def p_stmt_list_empty(self, p: yacc.YaccProduction) -> None:
        "stmt_list : empty"
        p[0] = []

    def p_stmt_simple(self, p: yacc.YaccProduction) -> None:
        """stmt : var_decl SEMI
        | assign_expr SEMI
        | print_stmt SEMI
        | read_stmt SEMI"""
        p[0] = p[1]

    def p_stmt_compound(self, p: yacc.YaccProduction) -> None:
        """stmt : if_stmt
        | while_stmt
        | for_stmt
        | block"""
        p[0] = p[1]

    def p_stmt_break(self, p: yacc.YaccProduction) -> None:
        "stmt : BREAK SEMI"
        p[0] = BreakStmt(line=p.lineno(1), column=self._col(p, 1))

    def p_stmt_continue(self, p: yacc.YaccProduction) -> None:
        "stmt : CONTINUE SEMI"
        p[0] = ContinueStmt(line=p.lineno(1), column=self._col(p, 1))

    def p_stmt_error_recovery(self, p: yacc.YaccProduction) -> None:
        "stmt : error SEMI"
        # Recuperação em modo pânico até o próximo ';'
        p[0] = None

    def p_block(self, p: yacc.YaccProduction) -> None:
        "block : LBRACE stmt_list RBRACE"
        p[0] = Block(statements=p[2], line=p.lineno(1), column=self._col(p, 1))

    # =========================================================================
    # Declarações e atribuições
    # =========================================================================

    def p_var_decl_uninit(self, p: yacc.YaccProduction) -> None:
        "var_decl : type_spec ID"
        p[0] = VarDecl(
            var_type=p[1],
            name=p[2],
            initializer=None,
            line=p.lineno(2),
            column=self._col(p, 2),
        )

    def p_var_decl_init(self, p: yacc.YaccProduction) -> None:
        "var_decl : type_spec ID ASSIGN expr"
        p[0] = VarDecl(
            var_type=p[1],
            name=p[2],
            initializer=p[4],
            line=p.lineno(2),
            column=self._col(p, 2),
        )

    def p_type_spec(self, p: yacc.YaccProduction) -> None:
        """type_spec : INT
        | FLOAT
        | BOOL
        | STRING"""
        p[0] = p[1]

    def p_assign_expr(self, p: yacc.YaccProduction) -> None:
        "assign_expr : ID ASSIGN expr"
        p[0] = Assign(
            name=p[1],
            value=p[3],
            line=p.lineno(1),
            column=self._col(p, 1),
        )

    # =========================================================================
    # Estruturas condicionais e de repetição
    # =========================================================================

    def p_if_stmt_simple(self, p: yacc.YaccProduction) -> None:
        "if_stmt : IF LPAREN expr RPAREN block"
        p[0] = IfStmt(
            condition=p[3],
            then_branch=p[5],
            else_branch=None,
            line=p.lineno(1),
            column=self._col(p, 1),
        )

    def p_if_stmt_else(self, p: yacc.YaccProduction) -> None:
        """if_stmt : IF LPAREN expr RPAREN block ELSE block
        | IF LPAREN expr RPAREN block ELSE if_stmt"""
        p[0] = IfStmt(
            condition=p[3],
            then_branch=p[5],
            else_branch=p[7],
            line=p.lineno(1),
            column=self._col(p, 1),
        )

    def p_while_stmt(self, p: yacc.YaccProduction) -> None:
        "while_stmt : WHILE LPAREN expr RPAREN block"
        p[0] = WhileStmt(
            condition=p[3],
            body=p[5],
            line=p.lineno(1),
            column=self._col(p, 1),
        )

    def p_for_stmt(self, p: yacc.YaccProduction) -> None:
        "for_stmt : FOR LPAREN for_init SEMI for_cond SEMI for_update RPAREN block"
        p[0] = ForStmt(
            init=p[3],
            condition=p[5],
            update=p[7],
            body=p[9],
            line=p.lineno(1),
            column=self._col(p, 1),
        )

    def p_for_init(self, p: yacc.YaccProduction) -> None:
        """for_init : var_decl
        | assign_expr
        | empty"""
        p[0] = p[1]

    def p_for_cond(self, p: yacc.YaccProduction) -> None:
        """for_cond : expr
        | empty"""
        p[0] = p[1]

    def p_for_update(self, p: yacc.YaccProduction) -> None:
        """for_update : assign_expr
        | empty"""
        p[0] = p[1]

    # =========================================================================
    # Entrada e saída
    # =========================================================================

    def p_print_stmt(self, p: yacc.YaccProduction) -> None:
        "print_stmt : PRINT LPAREN expr RPAREN"
        p[0] = PrintStmt(expression=p[3], line=p.lineno(1), column=self._col(p, 1))

    def p_read_stmt(self, p: yacc.YaccProduction) -> None:
        "read_stmt : READ LPAREN ID RPAREN"
        p[0] = ReadStmt(name=p[3], line=p.lineno(3), column=self._col(p, 3))

    # =========================================================================
    # Expressões (gramática estratificada por precedência e associatividade)
    # =========================================================================

    def p_expr(self, p: yacc.YaccProduction) -> None:
        "expr : logic_or"
        p[0] = p[1]

    def p_logic_or_bin(self, p: yacc.YaccProduction) -> None:
        "logic_or : logic_or OR logic_and"
        p[0] = BinaryOp(
            operator="||",
            left=p[1],
            right=p[3],
            line=p.lineno(2),
            column=self._col(p, 2),
        )

    def p_logic_or_pass(self, p: yacc.YaccProduction) -> None:
        "logic_or : logic_and"
        p[0] = p[1]

    def p_logic_and_bin(self, p: yacc.YaccProduction) -> None:
        "logic_and : logic_and AND equality"
        p[0] = BinaryOp(
            operator="&&",
            left=p[1],
            right=p[3],
            line=p.lineno(2),
            column=self._col(p, 2),
        )

    def p_logic_and_pass(self, p: yacc.YaccProduction) -> None:
        "logic_and : equality"
        p[0] = p[1]

    def p_equality_bin(self, p: yacc.YaccProduction) -> None:
        """equality : equality EQ relational
        | equality NEQ relational"""
        p[0] = BinaryOp(
            operator=p[2],
            left=p[1],
            right=p[3],
            line=p.lineno(2),
            column=self._col(p, 2),
        )

    def p_equality_pass(self, p: yacc.YaccProduction) -> None:
        "equality : relational"
        p[0] = p[1]

    def p_relational_bin(self, p: yacc.YaccProduction) -> None:
        """relational : relational LT additive
        | relational LE additive
        | relational GT additive
        | relational GE additive"""
        p[0] = BinaryOp(
            operator=p[2],
            left=p[1],
            right=p[3],
            line=p.lineno(2),
            column=self._col(p, 2),
        )

    def p_relational_pass(self, p: yacc.YaccProduction) -> None:
        "relational : additive"
        p[0] = p[1]

    def p_additive_bin(self, p: yacc.YaccProduction) -> None:
        """additive : additive PLUS multiplicative
        | additive MINUS multiplicative"""
        p[0] = BinaryOp(
            operator=p[2],
            left=p[1],
            right=p[3],
            line=p.lineno(2),
            column=self._col(p, 2),
        )

    def p_additive_pass(self, p: yacc.YaccProduction) -> None:
        "additive : multiplicative"
        p[0] = p[1]

    def p_multiplicative_bin(self, p: yacc.YaccProduction) -> None:
        """multiplicative : multiplicative TIMES unary
        | multiplicative DIVIDE unary
        | multiplicative MOD unary"""
        p[0] = BinaryOp(
            operator=p[2],
            left=p[1],
            right=p[3],
            line=p.lineno(2),
            column=self._col(p, 2),
        )

    def p_multiplicative_pass(self, p: yacc.YaccProduction) -> None:
        "multiplicative : unary"
        p[0] = p[1]

    def p_unary_op(self, p: yacc.YaccProduction) -> None:
        """unary : NOT unary
        | MINUS unary"""
        p[0] = UnaryOp(
            operator=p[1],
            operand=p[2],
            line=p.lineno(1),
            column=self._col(p, 1),
        )

    def p_unary_pass(self, p: yacc.YaccProduction) -> None:
        "unary : primary"
        p[0] = p[1]

    def p_primary_int(self, p: yacc.YaccProduction) -> None:
        "primary : INT_LIT"
        p[0] = Literal(value=p[1], literal_type="int", line=p.lineno(1), column=self._col(p, 1))

    def p_primary_float(self, p: yacc.YaccProduction) -> None:
        "primary : FLOAT_LIT"
        p[0] = Literal(value=p[1], literal_type="float", line=p.lineno(1), column=self._col(p, 1))

    def p_primary_string(self, p: yacc.YaccProduction) -> None:
        "primary : STRING_LIT"
        p[0] = Literal(value=p[1], literal_type="string", line=p.lineno(1), column=self._col(p, 1))

    def p_primary_bool(self, p: yacc.YaccProduction) -> None:
        """primary : TRUE
        | FALSE"""
        p[0] = Literal(value=p[1], literal_type="bool", line=p.lineno(1), column=self._col(p, 1))

    def p_primary_id(self, p: yacc.YaccProduction) -> None:
        "primary : ID"
        p[0] = Identifier(name=p[1], line=p.lineno(1), column=self._col(p, 1))

    def p_primary_group(self, p: yacc.YaccProduction) -> None:
        "primary : LPAREN expr RPAREN"
        p[0] = p[2]

    def p_empty(self, p: yacc.YaccProduction) -> None:
        "empty :"
        p[0] = None

    # =========================================================================
    # Tratamento de erros sintáticos
    # =========================================================================

    def p_error(self, tok) -> None:
        if tok is not None:
            col = find_column(self.source, tok.lexpos)
            # TRUE/FALSE carregam bool do Python; a mensagem mostra a grafia da linguagem
            lexeme = tok.type.lower() if tok.type in ("TRUE", "FALSE") else tok.value
            self.errors.append(
                Diagnostic(
                    phase=DiagnosticPhase.SYNTAX,
                    message=f"Token inesperado '{lexeme}' (tipo {tok.type}).",
                    line=tok.lineno,
                    column=col,
                )
            )
        else:
            lines = self.source.rstrip().split("\n")
            eof_line = len(lines)
            eof_col = len(lines[-1]) + 1
            self.errors.append(
                Diagnostic(
                    phase=DiagnosticPhase.SYNTAX,
                    message="Fim inesperado do arquivo (EOF): possível ';' ou '}' ausente.",
                    line=eof_line,
                    column=eof_col,
                )
            )

    def parse(self, source: str) -> Optional[ASTNode]:
        """Executa análise léxica + sintática e retorna a raiz da AST."""
        self.source = source
        self.errors = []
        self.lexer_wrapper.reset(source)
        return self.parser.parse(source, lexer=self.lexer_wrapper.lexer, tracking=True)

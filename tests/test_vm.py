"""Testes do back-end: geração de código, semântica de execução e limites da VM."""

import io

import pytest

from src.analyzer import MiniLangAnalyzer
from src.bytecode import Op, disassemble
from src.codegen import compile_program
from src.errors import DiagnosticPhase
from src.lexer import INT_MAX
from src.vm import ExecutionResult, VirtualMachine, VMLimits

ANALYZER = MiniLangAnalyzer()


def build(source: str):
    result = ANALYZER.analyze(source)
    assert result.success, result.all_errors
    return compile_program(result)


def execute(source: str, stdin: str = "", limits: VMLimits | None = None):
    output: list[str] = []
    machine = VirtualMachine(build(source), io.StringIO(stdin).readline, output.append, limits)
    execution = machine.run()
    return "".join(output).splitlines(), execution


def run_ok(source: str, stdin: str = "") -> list[str]:
    output, execution = execute(source, stdin)
    assert execution.error is None
    return output


def run_error(source: str, stdin: str = "", limits: VMLimits | None = None) -> ExecutionResult:
    _, execution = execute(source, stdin, limits)
    assert execution.error is not None
    assert execution.error.phase == DiagnosticPhase.RUNTIME
    return execution


def evaluate(expression: str) -> str:
    (line,) = run_ok(f"print({expression});")
    return line


# =============================================================================
# Expressões
# =============================================================================


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("7 / 2", "3"),
        ("-7 / 2", "-3"),
        ("7 / -2", "-3"),
        ("-7 % 3", "-1"),
        ("7 % -3", "1"),
        ("7 / 2.0", "3.5"),
        ("1 + 2 * 3 - 4", "3"),
        ("2 * 3.0", "6.0"),
        ("1 / 2 + 0.5", "0.5"),  # a divisão int acontece antes da promoção
        ("1 == 1.0", "true"),
        ("3 > 2.5", "true"),
        ("2 >= 3", "false"),
        ('"a" + "b" == "ab"', "true"),
        ("true != false", "true"),
        ("!(1 < 2)", "false"),
        ("- -5", "5"),
        ("-1.5", "-1.5"),
    ],
)
def test_expressions(expression, expected):
    assert evaluate(expression) == expected


def test_declaration_and_assignment_promote_int_to_float():
    assert run_ok("float x = 1; print(x); x = 2; print(x / 4);") == ["1.0", "0.5"]


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("false && 1 / zero == 0", "false"),
        ("true || 1 / zero == 0", "true"),
        ("true && false", "false"),
        ("false || true", "true"),
        ("true || false && false", "true"),
    ],
)
def test_logical_operators_short_circuit(expression, expected):
    assert run_ok(f"int zero = 0; print({expression});") == [expected]


def test_right_operand_runs_when_needed():
    error = run_error("int zero = 0;\nprint(true && 1 / zero == 0);").error
    assert (error.message, error.line, error.column) == ("Divisão por zero.", 2, 17)


# =============================================================================
# Escopos e fluxo de controle
# =============================================================================


def test_shadowing_restores_outer_variable():
    source = """
    int x = 1;
    { int x = x + 10; print(x); { string x = "fundo"; print(x); } print(x); }
    print(x);
    """
    assert run_ok(source) == ["11", "fundo", "11", "1"]


def test_block_assignment_reaches_outer_variable():
    assert run_ok("int x = 1; if (true) { x = 2; } print(x);") == ["2"]


def test_else_if_chain():
    source = """
    for (int i = 0; i < 3; i = i + 1) {
        if (i == 0) { print("zero"); } else if (i == 1) { print("um"); } else { print("n"); }
    }
    """
    assert run_ok(source) == ["zero", "um", "n"]


def test_continue_runs_for_update_and_break_leaves_only_inner_loop():
    source = """
    for (int i = 0; i < 3; i = i + 1) {
        for (int j = 0; j < 5; j = j + 1) {
            if (j == 1) { continue; }
            if (j == 3) { break; }
            print(i * 10 + j);
        }
    }
    """
    assert run_ok(source) == ["0", "2", "10", "12", "20", "22"]


def test_continue_in_while_reevaluates_condition():
    source = "int i = 0; while (i < 4) { i = i + 1; if (i % 2 == 0) { continue; } print(i); }"
    assert run_ok(source) == ["1", "3"]


def test_for_with_empty_header():
    assert run_ok("int i = 0; for (;;) { i = i + 1; if (i == 3) { break; } } print(i);") == ["3"]


def test_empty_program_halts():
    assert run_ok("") == []


# =============================================================================
# Entrada e saída
# =============================================================================


def test_read_converts_to_the_static_type():
    source = """
    int i; float f; bool b; string s;
    read(i); read(f); read(b); read(s);
    print(i + 1); print(f); print(!b); print(s + "|");
    """
    stdin = f" -{INT_MAX + 1} \r\n2\ntrue\n  com espaços \n"
    assert run_ok(source, stdin) == [str(-INT_MAX), "2.0", "false", "  com espaços |"]


@pytest.mark.parametrize(
    ("var_type", "line"),
    [
        ("int", "1.5"),
        ("int", "abc"),
        ("int", ""),
        ("int", "1_000"),
        ("int", str(INT_MAX + 1)),
        ("int", "9" * 5000),
        ("float", "nan"),
        ("float", "inf"),
        ("float", "1e999"),
        ("bool", "1"),
    ],
)
def test_invalid_input_is_a_runtime_error(var_type, line):
    error = run_error(f"{var_type} x;\nread(x);", stdin=line + "\n").error
    assert f"esperado '{var_type}'" in error.message
    assert (error.line, error.column) == (2, 6)


def test_end_of_input():
    assert "Fim da entrada" in run_error("string s; read(s);").error.message


# =============================================================================
# Erros de execução
# =============================================================================


@pytest.mark.parametrize(
    ("statement", "message"),
    [
        ("print(1 / zero);", "Divisão por zero."),
        ("print(1.0 / zero);", "Divisão por zero."),
        ("print(1 % zero);", "Módulo por zero."),
        (f"print({INT_MAX} + 1);", "Estouro de inteiro"),
        (f"print(-{INT_MAX} - 2);", "Estouro de inteiro"),
        (f"print((-{INT_MAX} - 1) / -1);", "Estouro de inteiro"),
        (f"print(-(-{INT_MAX} - 1));", "Estouro de inteiro"),
        (f"print({'9' * 300}.0 * {'9' * 300}.0);", "Estouro de ponto flutuante"),
    ],
)
def test_arithmetic_faults(statement, message):
    execution = run_error(f"int zero = 0;\n\n{statement}")
    assert message in execution.error.message
    assert execution.error.line == 3


def test_smallest_int_modulo_minus_one_is_zero():
    assert evaluate(f"(-{INT_MAX} - 1) % -1") == "0"


def test_uninitialized_variable():
    error = run_error("int a;\nif (false) { a = 1; }\nprint(a);").error
    assert "'a' lida antes de receber um valor" in error.message
    assert (error.line, error.column) == (3, 7)


def test_declaration_in_loop_does_not_keep_previous_value():
    source = """
    for (int i = 0; i < 2; i = i + 1) {
        int a;
        if (i == 0) { a = 7; }
        print(a);
    }
    """
    output, execution = execute(source)
    assert output == ["7"]
    assert "'a' lida antes" in execution.error.message


# =============================================================================
# Limites
# =============================================================================


def test_step_limit_stops_infinite_loop():
    execution = run_error("while (true) {}", limits=VMLimits(max_steps=1000))
    assert execution.steps == 1000
    assert "1000 passos" in execution.error.message


def test_step_limit_equal_to_program_length_is_enough():
    steps = len(build("print(1);").code)
    _, execution = execute("print(1);", limits=VMLimits(max_steps=steps))
    assert execution.success and execution.steps == steps


def test_output_limit():
    limits = VMLimits(max_output_chars=10)
    output, execution = execute('while (true) { print("abc"); }', limits=limits)
    assert output == ["abc", "abc"]
    assert "Saída excede" in execution.error.message


@pytest.mark.parametrize("limits", [None, VMLimits(max_string_length=64)])
def test_exponential_string_growth(limits):
    source = 'string s = "x"; while (true) { s = s + s; }'
    assert "String excede" in run_error(source, limits=limits).error.message


def test_input_line_respects_string_limit():
    execution = run_error("string s; read(s);", "x" * 65, VMLimits(max_string_length=64))
    assert "String excede" in execution.error.message


# =============================================================================
# Bytecode
# =============================================================================


def test_invalid_program_is_not_compiled():
    with pytest.raises(ValueError):
        compile_program(ANALYZER.analyze("print(x);"))


def test_promotion_is_explicit_in_bytecode():
    ops = [instruction.op for instruction in build("print(1 + 2.0);").code]
    assert ops == [Op.PUSH, Op.I2F, Op.PUSH, Op.FADD, Op.PRINT, Op.HALT]


def test_disassembly():
    source = 'int x = 1;\nwhile (x < 3) {\n  x = x + 1;\n}\nprint("a\\n");'
    assert disassemble(build(source)).splitlines() == [
        "End.  Linha  Instrução",
        "0000  1      PUSH    1",
        "0001  1      STORE   0       ; int x (global)",
        "0002  2      LOAD    0       ; int x (global)",
        "0003  2      PUSH    3",
        "0004  2      LT",
        "0005  2      JMPF    0011",
        "0006  3      LOAD    0       ; int x (global)",
        "0007  3      PUSH    1",
        "0008  3      IADD",
        "0009  3      STORE   0       ; int x (global)",
        "0010  2      JMP     0002",
        '0011  5      PUSH    "a\\n"',
        "0012  5      PRINT",
        "0013  5      HALT",
    ]

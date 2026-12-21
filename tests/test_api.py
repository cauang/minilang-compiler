import pytest
from fastapi.testclient import TestClient

from src.analyzer import MAX_AST_DEPTH
from src.api import RUN_LIMITS, app

client = TestClient(app)


def test_health_and_examples():
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    examples = client.get("/api/v1/examples")
    assert examples.status_code == 200
    items = examples.json()
    assert len(items) >= 5
    assert any(item["name"] == "valido_completo.ml" for item in items)


def test_analyze_valid_minilang_source():
    source = """
    int x = 10;
    float y = x + 2.5;
    print(y);
    """
    resp = client.post("/api/v1/analyze", json={"source": source})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["lexical_errors"] == []
    assert data["syntax_errors"] == []
    assert data["semantic_errors"] == []
    assert data["ast_tree"] is not None
    assert len(data["tokens"]) > 0


def test_analyze_reports_semantic_errors():
    source = """
    int x = "texto";
    print(nao_declarada);
    """
    resp = client.post("/api/v1/analyze", json={"source": source, "include_tokens": False})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is False
    assert data["tokens"] == []
    assert len(data["semantic_errors"]) >= 2


def analyze(source: str) -> dict:
    resp = client.post("/api/v1/analyze", json={"source": source})
    assert resp.status_code == 200
    return resp.json()


def run(source: str, stdin: str = "") -> dict:
    resp = client.post("/api/v1/run", json={"source": source, "stdin": stdin})
    assert resp.status_code == 200
    return resp.json()


def test_analyze_returns_structured_ast_and_bytecode():
    data = analyze("float x = 1 + 2;")
    assert data["ast"] == {
        "type": "Program",
        "line": 1,
        "column": 7,
        "statements": [
            {
                "type": "VarDecl",
                "line": 1,
                "column": 7,
                "var_type": "float",
                "name": "x",
                "initializer": {
                    "type": "BinaryOp",
                    "line": 1,
                    "column": 13,
                    "operator": "+",
                    "left": {
                        "type": "Literal",
                        "line": 1,
                        "column": 11,
                        "value": 1,
                        "literal_type": "int",
                    },
                    "right": {
                        "type": "Literal",
                        "line": 1,
                        "column": 15,
                        "value": 2,
                        "literal_type": "int",
                    },
                    "inferred_type": "int",
                },
            }
        ],
    }
    assert "I2F" in data["bytecode"]


def test_invalid_source_has_no_bytecode():
    data = analyze("print(x);")
    assert data["ast"]["type"] == "Program"
    assert data["bytecode"] is None


@pytest.mark.parametrize("item", client.get("/api/v1/examples").json(), ids=lambda i: i["name"])
def test_examples_run_with_suggested_input(item):
    assert run(item["source"], item["stdin"])["success"] is item["name"].startswith(
        ("valido", "fatorial", "fibonacci", "primos")
    )


def test_run_uses_request_input():
    data = run("int x; read(x); print(x * 2);", "21\n")
    assert data["success"] is True
    assert data["output"] == "42\n"
    assert data["errors"] == []
    assert data["steps"] == 7


def test_run_reports_compile_errors():
    data = run("print(x);")
    assert (data["success"], data["output"], data["steps"]) == (False, "", 0)
    assert data["errors"][0]["phase"] == "ERRO SEMÂNTICO"


def test_run_keeps_output_printed_before_the_failure():
    data = run("int z = 0;\nprint(1);\nprint(1 / z);")
    assert data["output"] == "1\n"
    assert data["errors"] == [
        {"phase": "ERRO DE EXECUÇÃO", "message": "Divisão por zero.", "line": 3, "column": 9}
    ]


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("while (true) {}", "passos de execução"),
        ("for (;;) { print(1.5); }", "Saída excede"),
        ('string s = "x"; while (true) { s = s + s; }', "String excede"),
        ("int x = 2; while (true) { x = x * x; }", "Estouro de inteiro"),
        ("int x = " + "9" * 5000 + ";", "fora do intervalo de 64 bits"),
        ("int x = " + "-" * 40_000 + "1;", "aninhado demais"),
        ("int x = " + "(" * 40_000, "Fim inesperado"),
    ],
    ids=["loop", "output", "string", "int", "literal", "nesting", "parentheses"],
)
def test_run_contains_hostile_programs(source, message):
    data = run(source)
    assert data["success"] is False
    assert message in data["errors"][0]["message"]
    assert len(data["output"]) <= RUN_LIMITS.max_output_chars


def test_deepest_accepted_ast_is_serializable():
    # Program + blocos aninhados: cada bloco ocupa dois níveis no JSON
    source = "{" * (MAX_AST_DEPTH - 1) + "}" * (MAX_AST_DEPTH - 1)
    assert analyze(source)["success"] is True


def test_excessive_nesting_is_a_diagnostic():
    data = analyze("{" * 5000 + "}" * 5000)
    assert data["success"] is False
    assert data["ast"] is None and data["ast_tree"] is None
    assert "aninhado demais" in data["syntax_errors"][0]["message"]


@pytest.mark.parametrize(
    "body",
    [
        b'{"source": ""}',
        b'{"source": "' + b"x" * 50_001 + b'"}',
        b'{"source": "print(1);", "stdin": "' + b"x" * 10_001 + b'"}',
        b'{"source": "\\ud800"}',
        b"{",
    ],
    ids=["empty", "long-source", "long-stdin", "surrogate", "malformed"],
)
def test_invalid_requests_are_rejected_without_echo(body):
    resp = client.post("/api/v1/run", content=body, headers={"content-type": "application/json"})
    assert resp.status_code == 422
    assert len(resp.content) < 500


def test_playground_is_self_contained():
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    assert "://" not in resp.text  # nenhum recurso externo
    assert "innerHTML" not in resp.text

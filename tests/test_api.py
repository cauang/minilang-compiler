from fastapi.testclient import TestClient

from src.api import app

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

"""O analisador é compartilhado pelas threads da API: resultados não podem se misturar."""

import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.analyzer import MiniLangAnalyzer


@pytest.fixture
def frequent_thread_switches():
    previous = sys.getswitchinterval()
    sys.setswitchinterval(1e-5)
    yield
    sys.setswitchinterval(previous)


def test_shared_analyzer_is_thread_safe(frequent_thread_switches):
    analyzer = MiniLangAnalyzer()
    # Cada fonte tem nomes e quantidade de erros próprios
    sources = [
        f"int v{i} = {i};\n" + f"print(v{i});\n" * 20 + "print(ausente);\n" * i for i in range(8)
    ]

    def observe(source: str) -> tuple:
        result = analyzer.analyze(source)
        return result.ast.format_tree(), result.semantic_errors, result.tokens

    expected = [observe(source) for source in sources]
    with ThreadPoolExecutor(max_workers=8) as pool:
        observed = list(pool.map(observe, sources * 10))
    assert observed == expected * 10

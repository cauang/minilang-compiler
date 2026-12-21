"""Testes da CLI, incluindo os testes golden que executam os exemplos."""

import io
from pathlib import Path

import pytest

from main import main

ROOT_DIR = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = ROOT_DIR / "examples"
GOLDEN_FILES = sorted((ROOT_DIR / "tests" / "golden").glob("*.out"))


@pytest.fixture
def write_source(tmp_path):
    def write(source: str) -> str:
        path = tmp_path / "programa.ml"
        path.write_text(source, encoding="utf-8")
        return str(path)

    return write


def test_every_valid_example_has_a_golden_file(capsys):
    valid = {path.stem for path in EXAMPLES_DIR.glob("*.ml") if main([str(path)]) == 0}
    assert valid == {path.stem for path in GOLDEN_FILES}


@pytest.mark.parametrize("golden", GOLDEN_FILES, ids=lambda path: path.stem)
def test_example_output(golden, capsys, monkeypatch):
    stdin = EXAMPLES_DIR / f"{golden.stem}.in"
    text = stdin.read_text(encoding="utf-8") if stdin.exists() else ""
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    assert main(["--run", str(EXAMPLES_DIR / f"{golden.stem}.ml")]) == 0
    captured = capsys.readouterr()
    assert captured.out == golden.read_text(encoding="utf-8")
    assert captured.err == ""


def test_report_sections(write_source, capsys):
    path = write_source("print(1);")
    assert main([path]) == 0
    report = capsys.readouterr().out
    assert "[2] ÁRVORE" in report and "APROVADO" in report
    assert "[1] TOKENS" not in report and "[5] BYTECODE" not in report

    assert main([path, "--tokens", "--bytecode"]) == 0
    report = capsys.readouterr().out
    assert "INT_LIT" in report and "HALT" in report


def test_bytecode_of_invalid_program(write_source, capsys):
    assert main([write_source("print(x);"), "--bytecode"]) == 1
    assert "Bytecode não gerado" in capsys.readouterr().out


def test_run_reports_compile_errors_on_stderr(write_source, capsys):
    assert main([write_source("print(x);"), "--run"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "ERRO SEMÂNTICO" in captured.err


def test_run_reports_runtime_errors_after_partial_output(write_source, capsys):
    assert main([write_source("int z = 0;\nprint(1);\nprint(1 / z);"), "--run"]) == 3
    captured = capsys.readouterr()
    assert captured.out == "1\n"
    assert "[ERRO DE EXECUÇÃO] Linha 3, Coluna 9: Divisão por zero." in captured.err


def test_unreadable_files(tmp_path, capsys):
    binary = tmp_path / "binario.ml"
    binary.write_bytes(b"\xff\xfe\x00")
    assert main([str(tmp_path / "ausente.ml"), str(binary)]) == 2
    err = capsys.readouterr().err
    assert "não encontrado" in err and "não foi possível ler" in err


def test_run_rejects_report_flags(write_source, capsys):
    with pytest.raises(SystemExit) as exc_info:
        main([write_source("print(1);"), "--run", "--tokens"])
    assert exc_info.value.code == 2

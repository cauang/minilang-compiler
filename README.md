# MiniLang Compiler (Python + PLY + FastAPI)

Analisador lexico, sintatico (LALR(1)) e semantico completo para a linguagem **MiniLang** (`.ml`), implementado em Python com **PLY (Python Lex-Yacc)** e exposto tanto via **CLI** quanto via **API REST em FastAPI**.

## Pipeline do Compilador

```mermaid
flowchart LR
    SRC[Codigo .ml] --> LEX[Analise Lexica - Tokens]
    LEX --> PAR[Parser LALR 1 - AST]
    PAR --> SEM[Analise Semantica - Escopos e Tipos]
    SEM --> OUT[AST + Tabela de Simbolos + Diagnosticos]
```

## Recursos implementados

- **Analise lexica (`src/lexer.py`):** reconhecimento de palavras-chave, tipos (`int`, `float`, `string`, `bool`), operadores, comentarios de linha/bloco e rastreamento preciso de linha e coluna.
- **Analise sintatica LALR(1) (`src/parser.py`):** construcao da Arvore Sintatica Abstrata (`src/ast_nodes.py`) para declaracoes, expressoes, `if/else`, `while`, `for`, `break/continue`, `read/print` e recuperacao de erros.
- **Analise semantica (`src/semantic.py`):** tabela de simbolos com escopos aninhados e shadowing (`src/symbol_table.py`), verificacao de tipos com promocao implicita `int -> float`, uso antes de declaracao e validacao de `break/continue` dentro de lacos.
- **Interface CLI e REST API:** uso local por linha de comando (`main.py`) ou servico HTTP com Swagger em FastAPI (`src/api.py`).

## Como rodar

### Instalacao
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Via CLI
```bash
python main.py examples/valido_completo.ml --tokens
```

### Via API REST (FastAPI)
```bash
uvicorn src.api:app --reload
```
Acesse o Swagger em `http://127.0.0.1:8000/docs`.

Exemplo de chamada:
```bash
curl -X POST http://127.0.0.1:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{"source": "int x = 5;\nfloat y = x + 1.5;\nprint(y);"}'
```

### Via Docker
```bash
docker compose up --build
```

## Testes

```bash
pytest -v
```

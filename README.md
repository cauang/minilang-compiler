# MiniLang Compiler

[![CI](https://github.com/cauang/minilang-compiler/actions/workflows/ci.yml/badge.svg)](https://github.com/cauang/minilang-compiler/actions/workflows/ci.yml)

Compilador da **MiniLang**, uma linguagem imperativa pequena com tipagem estática. O front-end usa [PLY](https://github.com/dabeaz/ply) (lexer e parser LALR(1)); o back-end gera bytecode para uma máquina virtual de pilha. Pode ser usado pela linha de comando, por uma API HTTP ou pelo playground no navegador.

O projeto nasceu como trabalho da disciplina de Compiladores. O [relatório técnico](docs/RELATORIO.md) traz a gramática completa e a [referência do bytecode](docs/BYTECODE.md) descreve as instruções e a semântica de execução.

```mermaid
flowchart LR
    SRC[Código .ml] --> LEX[Lexer]
    LEX -->|tokens| PAR["Parser LALR(1)"]
    PAR -->|AST| SEM[Análise semântica]
    SEM -->|AST anotada| GEN[Gerador de código]
    GEN -->|bytecode| VM[Máquina virtual]
    VM --> OUT[Saída]
```

## A linguagem

```c
// Primos até um limite lido da entrada
int limite;
read(limite);

for (int n = 2; n <= limite; n = n + 1) {
    bool primo = true;
    for (int d = 2; d * d <= n; d = d + 1) {
        if (n % d == 0) {
            primo = false;
            break;
        }
    }
    if (primo) {
        print(n);
    }
}
```

- **Tipos:** `int` (64 bits), `float`, `bool` e `string`. A única conversão implícita é `int` para `float`.
- **Operadores:** aritméticos, relacionais, de igualdade e lógicos com curto-circuito; `+` também concatena strings.
- **Controle de fluxo:** `if`/`else if`/`else`, `while`, `for`, `break` e `continue`, sempre com chaves.
- **Escopo:** cada bloco abre um escopo, e uma variável interna pode sombrear a externa.
- **Entrada e saída:** `read(x);` lê uma linha e a converte para o tipo de `x`; `print(expr);` escreve uma linha.

O parser se recupera no próximo `;`, então um erro de sintaxe não esconde os seguintes. Todo erro, inclusive de execução, informa linha e coluna:

```text
[ERRO DE EXECUÇÃO] Linha 10, Coluna 31: Estouro de inteiro: o resultado não cabe em 64 bits.
      10 |         resultado = resultado * i;
         |                               ^
```

## Como usar

Requer Python 3.11 ou mais recente.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Linha de comando

```bash
python main.py examples/primos.ml --run                          # executa
python main.py examples/fatorial.ml --run < examples/fatorial.in # executa com entrada
python main.py examples/primos.ml                                # AST, símbolos e diagnósticos
python main.py examples/primos.ml --tokens --bytecode            # relatório completo
```

Códigos de saída: `0` sucesso, `1` erro de compilação, `2` arquivo ou argumento inválido, `3` erro de execução.

### API e playground

```bash
uvicorn src.api:app        # ou: docker compose up --build
```

O playground fica em `http://127.0.0.1:8000/` e o Swagger em `/docs`.

![Playground com o exemplo primos.ml à esquerda e o bytecode gerado à direita](docs/playground.jpg)

| Rota | Função |
| :--- | :--- |
| `POST /api/v1/analyze` | Tokens, AST (texto e JSON), tabela de símbolos, bytecode e diagnósticos |
| `POST /api/v1/run` | Compila e executa, com a entrada em `stdin` |
| `GET /api/v1/examples` | Programas de `examples/` |
| `GET /health` | Verificação de saúde |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/run \
  -H "Content-Type: application/json" \
  -d '{"source": "int x; read(x); print(x * 2);", "stdin": "21"}'
```

```json
{"success":true,"output":"42\n","steps":7,"errors":[],"warnings":[]}
```

## Decisões de projeto

- **Gramática estratificada:** a precedência está nas próprias produções, sem declarações `precedence` e sem conflitos LALR(1). Um teste garante isso.
- **Nomes resolvidos uma única vez:** a análise semântica anota a AST com tipos e símbolos. O gerador de código só consulta essas anotações, e a VM acessa variáveis por índice.
- **Instruções tipadas:** o tipo dos operandos é conhecido na compilação, então a VM não decide em execução entre soma inteira, soma `float` e concatenação.
- **Falhar em vez de surpreender:** estouro numérico, divisão por zero e leitura de variável sem valor são erros de execução.
- **Tabelas do parser em memória:** gerá-las leva poucos milissegundos, e nada é gravado em disco. O contêiner roda sem root e com sistema de arquivos somente leitura.
- **Um analisador por processo, com lock:** lexer e parser do PLY guardam estado, e a API atende em várias threads. Como a análise só usa CPU, o lock não custa paralelismo real em Python.

## Limites

A API executa código de terceiros. A VM não tem instruções de acesso a arquivos, rede ou Python, e cada execução respeita:

| Recurso | Limite |
| :--- | :--- |
| Código-fonte | 50.000 caracteres |
| Entrada (`stdin`) | 10.000 caracteres |
| Passos da VM | 1.000.000 |
| Saída | 65.536 caracteres |
| String | 4.096 caracteres |
| Profundidade da AST | 100 níveis (vale também na CLI) |

Não há limite de requisições nem autenticação: para expor o serviço na internet, coloque-o atrás de um proxy que cuide disso. O tamanho da resposta de `/analyze` também não é limitado: um código-fonte de 50 mil caracteres montado para isso gera mais de 15 MB, quase tudo na AST.

A linguagem não tem funções, vetores nem conversão explícita de tipos, e o compilador não otimiza o bytecode. A profundidade máxima também vale para expressões longas: uma soma com mais de cerca de 95 parcelas precisa ser dividida.

## Desenvolvimento

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
pytest --cov
```

Os testes golden executam cada exemplo válido e comparam a saída com `tests/golden/`.

## Licença

[MIT](LICENSE)

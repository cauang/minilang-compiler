# Relatório Técnico — Analisador Léxico, Sintático e Semântico com PLY (MiniLang)

**Aluno:** Cauan Gomes dos Santos Barbosa  
**Disciplina:** Compiladores  
**Atividade:** 3. Analisador sintático e semântico com geradores de código  
**Repositório GitHub:** https://github.com/cauang/minilang-compiler  
**Linguagem e Ferramenta Geradora:** Python 3 + **PLY 3.11** (`ply.lex` e `ply.yacc`, equivalentes em Python a Flex/Bison e JFlex/JCup)  
**Mini-linguagem definida:** **MiniLang** (extensão `.ml`)

> A entrega original cobria a análise léxica, sintática e semântica. O back-end (geração de bytecode e máquina virtual) foi acrescentado depois e está resumido na seção 5.3; a referência completa está em [BYTECODE.md](BYTECODE.md).

---

## 1. Visão Geral da MiniLang

A **MiniLang** é uma mini-linguagem imperativa com tipagem estática e escopo léxico em blocos, projetada para cobrir os principais construtos estudados em compiladores:

- **Tipos primitivos:** `int`, `float`, `bool`, `string`;
- **Declaração de variáveis** com inicialização opcional (`int x = 10;`, `float media;`);
- **Atribuição** (`x = x + 1;`);
- **Expressões aritméticas** (`+`, `-`, `*`, `/`, `%`, unário `-`, parênteses), **relacionais** (`==`, `!=`, `<`, `<=`, `>`, `>=`) e **lógicas** (`&&`, `||`, `!`);
- **Estruturas condicionais:** `if (...) { ... }`, `else if (...) { ... }` e `else { ... }`;
- **Estruturas de repetição:** `while (...) { ... }` e `for (init; cond; update) { ... }`, com suporte a `break;` e `continue;`;
- **Entrada e saída:** `read(id);` e `print(expr);`;
- **Blocos aninhados** (`{ ... }`) com escopo léxico hierárquico e sombreamento (*shadowing*) controlado;
- **Comentários** de linha (`// ...`) e de bloco (`/* ... */`).

---

## 2. Especificação Formal da Gramática Livre de Contexto (GLC)

### 2.1 Definição Formal

A gramática da MiniLang é definida pela quádrupla $G = (V, T, P, S)$, onde:

- **Símbolo inicial ($S$):** `program`
- **Conjunto de não-terminais ($V$):**
  `{ program, stmt_list, stmt, block, var_decl, type_spec, assign_expr, if_stmt, while_stmt, for_stmt, for_init, for_cond, for_update, print_stmt, read_stmt, expr, logic_or, logic_and, equality, relational, additive, multiplicative, unary, primary, empty }`
- **Conjunto de terminais ($T$):**
  - Palavras reservadas: `INT`, `FLOAT`, `BOOL`, `STRING`, `IF`, `ELSE`, `WHILE`, `FOR`, `PRINT`, `READ`, `BREAK`, `CONTINUE`, `TRUE`, `FALSE`
  - Identificadores e literais: `ID`, `INT_LIT`, `FLOAT_LIT`, `STRING_LIT`
  - Operadores: `PLUS` (`+`), `MINUS` (`-`), `TIMES` (`*`), `DIVIDE` (`/`), `MOD` (`%`), `EQ` (`==`), `NEQ` (`!=`), `LT` (`<`), `LE` (`<=`), `GT` (`>`), `GE` (`>=`), `AND` (`&&`), `OR` (`||`), `NOT` (`!`), `ASSIGN` (`=`)
  - Delimitadores: `LPAREN` (`(`), `RPAREN` (`)`), `LBRACE` (`{`), `RBRACE` (`}`), `SEMI` (`;`)

### 2.2 Regras de Produção ($P$) em Notação BNF

```bnf
<program>        ::= <stmt_list>

<stmt_list>      ::= <stmt_list> <stmt>
                   | ε

<stmt>           ::= <var_decl> ";"
                   | <assign_expr> ";"
                   | <print_stmt> ";"
                   | <read_stmt> ";"
                   | "break" ";"
                   | "continue" ";"
                   | <if_stmt>
                   | <while_stmt>
                   | <for_stmt>
                   | <block>

<block>          ::= "{" <stmt_list> "}"

<var_decl>       ::= <type_spec> ID
                   | <type_spec> ID "=" <expr>

<type_spec>      ::= "int" | "float" | "bool" | "string"

<assign_expr>    ::= ID "=" <expr>

<if_stmt>        ::= "if" "(" <expr> ")" <block>
                   | "if" "(" <expr> ")" <block> "else" <block>
                   | "if" "(" <expr> ")" <block> "else" <if_stmt>

<while_stmt>     ::= "while" "(" <expr> ")" <block>

<for_stmt>       ::= "for" "(" <for_init> ";" <for_cond> ";" <for_update> ")" <block>

<for_init>       ::= <var_decl> | <assign_expr> | ε
<for_cond>       ::= <expr> | ε
<for_update>     ::= <assign_expr> | ε

<print_stmt>     ::= "print" "(" <expr> ")"
<read_stmt>      ::= "read" "(" ID ")"

<expr>           ::= <logic_or>

<logic_or>       ::= <logic_or> "||" <logic_and>
                   | <logic_and>

<logic_and>      ::= <logic_and> "&&" <equality>
                   | <equality>

<equality>       ::= <equality> "==" <relational>
                   | <equality> "!=" <relational>
                   | <relational>

<relational>     ::= <relational> "<"  <additive>
                   | <relational> "<=" <additive>
                   | <relational> ">"  <additive>
                   | <relational> ">=" <additive>
                   | <additive>

<additive>       ::= <additive> "+" <multiplicative>
                   | <additive> "-" <multiplicative>
                   | <multiplicative>

<multiplicative> ::= <multiplicative> "*" <unary>
                   | <multiplicative> "/" <unary>
                   | <multiplicative> "%" <unary>
                   | <unary>

<unary>          ::= "!" <unary>
                   | "-" <unary>
                   | <primary>

<primary>        ::= INT_LIT
                   | FLOAT_LIT
                   | STRING_LIT
                   | "true"
                   | "false"
                   | ID
                   | "(" <expr> ")"
```

> **Nota sobre recuperação de erros:** no parser PLY (`src/parser.py`), também existe a produção auxiliar `<stmt> ::= error ";"` para sincronização em modo pânico, permitindo que o analisador descarte tokens até o próximo `;` e continue detectando erros subsequentes no mesmo arquivo.

### 2.3 Precedência, Associatividade e Ausência de Conflitos LALR(1)

A gramática foi escrita de forma **estratificada** (do menor para o maior nível de precedência), garantindo ausência total de ambiguidade diretamente nas produções:

| Prioridade | Nível na Gramática | Operadores | Associatividade |
| :---: | :--- | :--- | :--- |
| 1 (menor) | `logic_or` | `\|\|` | Esquerda |
| 2 | `logic_and` | `&&` | Esquerda |
| 3 | `equality` | `==`, `!=` | Esquerda |
| 4 | `relational` | `<`, `<=`, `>`, `>=` | Esquerda |
| 5 | `additive` | `+`, `-` | Esquerda |
| 6 | `multiplicative` | `*`, `/`, `%` | Esquerda |
| 7 | `unary` | `!`, `-` (unário) | Direita |
| 8 (maior) | `primary` | literais, `ID`, `(expr)` | — |

Além disso, exigir blocos `{ ... }` no corpo de `if`, `else`, `while` e `for` elimina o clássico conflito *dangling else*. Na geração das tabelas LALR(1) pelo `ply.yacc`, foram verificados **0 conflitos shift/reduce e 0 conflitos reduce/reduce** (validado automaticamente pelo teste unitário `test_grammar_has_no_lalr_conflicts`).

---

## 3. Tabela de Símbolos e Regras Semânticas

### 3.1 Estrutura da Tabela de Símbolos (`src/symbol_table.py`)

A Tabela de Símbolos utiliza uma **árvore/pilha de escopos léxicos** (`Scope`), onde cada escopo aponta para o seu escopo pai (`parent`), começando no escopo `global` (profundidade 0). Todos os escopos criados durante a análise (`if#1`, `else#2`, `while#3`, `for#4`, `bloco#5`) são preservados em `all_scopes` para exibição completa ao final da execução.

Cada entrada (`Symbol`) armazena:

| Atributo | Descrição |
| :--- | :--- |
| `scope_name` / `scope_id` | Identificação do escopo onde o símbolo foi declarado |
| `depth` | Profundidade de aninhamento (`0` para global, `1+` para blocos internos) |
| `name` | Nome do identificador |
| `sym_type` | Tipo estático (`int`, `float`, `bool`, `string`) |
| `category` | Categoria sintática/semântica (`variável`) |
| `line` / `column` | Posição exata da declaração no código-fonte |
| `slot` | Índice da variável na memória da máquina virtual |
| `initialized` | Indica se recebeu valor (na declaração, em atribuição ou via `read`) |
| `used` | Indica se foi lida em alguma expressão |

**Resolução de nomes:**
- `declare()` consulta apenas o **escopo atual** (`lookup_local`): se o nome já existir no mesmo escopo, reporta erro semântico de **redeclaração**. Se existir apenas em um escopo ancestral, permite **sombreamento (*shadowing*)**.
- `lookup()` percorre a cadeia do escopo atual até `global`. Ao sair de um bloco (`exit_scope()`), suas variáveis deixam de ser visíveis.

### 3.2 Regras Semânticas Implementadas (`src/semantic.py`)

1. **Controle de Escopo e Declaração:**
   - Proibição de redeclaração da mesma variável no mesmo escopo.
   - Variáveis usadas em expressões, atribuições ou `read(...)` devem estar declaradas em algum escopo visível.
   - Variáveis declaradas no cabeçalho de `for (int i = 0; ...)` pertencem ao escopo do próprio `for` e não vazam para fora do laço.
   - Na inicialização (`int x = expr;`), `expr` é avaliada antes da inserção de `x` no escopo atual, evitando autorreferência indevida.

2. **Compatibilidade de Tipos em Declaração e Atribuição:**
   - Tipos idênticos são sempre compatíveis (`int <- int`, `float <- float`, `bool <- bool`, `string <- string`).
   - Promoção implícita segura permitida: `float <- int`.
   - Conversões com perda de precisão ou entre tipos distintos (ex.: `int <- float`, `int <- string`, `bool <- int`) geram **Erro Semântico**.

3. **Tipagem de Operadores:**

| Operador | Operandos aceitos | Tipo resultante | Observação |
| :--- | :--- | :--- | :--- |
| `+` | `int`/`float` com `int`/`float` | `float` se houver `float`, senão `int` | Soma numérica |
| `+` | `string` com `string` | `string` | Concatenação |
| `-`, `*`, `/` | `int`/`float` com `int`/`float` | `float` se houver `float`, senão `int` | `/` detecta divisão por `0` literal |
| `%` | `int` com `int` | `int` | Detecta módulo por `0` literal |
| `<`, `<=`, `>`, `>=` | `int`/`float` com `int`/`float` | `bool` | Comparação de ordem |
| `==`, `!=` | Mesmo tipo ou ambos numéricos | `bool` | Igualdade |
| `&&`, `\|\|` | `bool` com `bool` | `bool` | Lógica binária |
| `!` | `bool` | `bool` | Negação lógica |
| `-` (unário) | `int` ou `float` | Mesmo tipo do operando | Inversão de sinal |

4. **Condições e Controle de Fluxo:**
   - Expressões condicionais de `if`, `while` e `for` devem ter tipo `bool`.
   - Comandos `break;` e `continue;` só são permitidos quando a profundidade de laço (`_loop_depth`) é maior que zero.

5. **Propagação de Tipo de Erro (`error`) e Avisos Semânticos:**
   - Quando uma subexpressão falha, seu tipo é marcado como `error` para evitar cascata de falsos erros nos operadores pais.
   - O analisador também emite **Avisos Semânticos** (sem reprovar a compilação) para variáveis utilizadas antes de inicialização e variáveis declaradas mas nunca utilizadas.

---

## 4. Arquivos de Especificação dos Geradores (PLY)

No ecossistema Python/PLY, as especificações equivalentes aos arquivos `.flex` (JFlex) e `.cup` (JCup) residem nos módulos Python interpretados pelos geradores `ply.lex` e `ply.yacc`:

### 4.1 Especificação Léxica — `src/lexer.py` (equivalente a `.flex`)

- Define o dicionário `RESERVED` e a lista `tokens` compartilhada com o parser.
- Especifica expressões regulares para operadores compostos (`==`, `!=`, `<=`, `>=`, `&&`, `||`), literais (`FLOAT_LIT` precedendo `INT_LIT`, `STRING_LIT` com escapes), identificadores (`[A-Za-z_][A-Za-z0-9_]*`) e comentários (`//...` e `/*...*/`).
- Calcula a coluna exata (base 1) via `find_column(source, lexpos)` a partir da última quebra de linha.
- Detecta e reporta 4 classes de erros léxicos com recuperação contínua:
  1. Caracteres inválidos (`t_error`, avançando 1 caractere com `skip(1)`);
  2. Strings não fechadas antes da quebra de linha ou EOF (`t_STRING_UNCLOSED`);
  3. Comentários de bloco `/*` não fechados até o EOF (`t_COMMENT_BLOCK_UNCLOSED`);
  4. Literais numéricos fora do intervalo do tipo (`int` de 64 bits e `float` de precisão dupla).

### 4.2 Especificação Sintática — `src/parser.py` (equivalente a `.cup`)

- Declara a classe `MiniLangParser` com `tokens`, símbolo inicial `start = "program"` e cada regra `p_*` contendo a produção GLC na docstring e a ação semântica de criação do nó da AST correspondente (com linha e coluna via `p.lineno(i)` e `p.lexpos(i)`).
- Usa `yacc.yacc(module=self, ...)` para gerar o autômato LALR(1) em memória, sem gravar `parsetab.py`.
- Implementa `p_error(tok)` para reportar token inesperado ou fim inesperado de arquivo (EOF) com linha e coluna, em conjunto com `p_stmt_error_recovery` (`stmt : error SEMI`).
- Árvores com mais de 100 níveis são rejeitadas com um erro sintático (`src/analyzer.py`), porque as fases seguintes percorrem a AST recursivamente.

---

## 5. Implementação e Configuração do Analisador Integrado

### 5.1 Arquitetura do Pipeline

```text
Código-Fonte (.ml)
       │
       ▼
[1] MiniLangLexer (src/lexer.py — ply.lex)
       │  Tokens + Erros Léxicos (linha, coluna)
       ▼
[2] MiniLangParser (src/parser.py — ply.yacc)
       │  Árvore Sintática Abstrata (src/ast_nodes.py) + Erros Sintáticos
       ▼
[3] SemanticAnalyzer (src/semantic.py) ◄──► SymbolTable (src/symbol_table.py)
       │  AST Tipada + Tabela de Símbolos + Erros/Avisos Semânticos
       ▼
[4] Relatório CLI (main.py + src/errors.py)
       │  Somente programas sem erros
       ▼
[5] Gerador de código (src/codegen.py)
       │  Bytecode de pilha (src/bytecode.py)
       ▼
[6] Máquina virtual (src/vm.py)
```

### 5.2 Configuração e Execução

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt

# Execução básica
.venv/bin/python main.py examples/valido_escopos.ml

# Execução exibindo também a lista de tokens
.venv/bin/python main.py examples/valido_escopos.ml --tokens

# Execução do programa
.venv/bin/python main.py examples/primos.ml --run

# Suíte de testes
.venv/bin/pytest
```

O executável `main.py` retorna código de saída `0` quando o arquivo é válido (0 erros), `1` quando há erros léxicos, sintáticos ou semânticos, `2` quando o arquivo não pode ser lido e `3` quando a execução com `--run` falha.

### 5.3 Back-end

A análise semântica anota cada expressão com o tipo inferido e cada uso de variável com o símbolo resolvido. O gerador de código usa essas anotações para emitir instruções tipadas (`IADD`, `FADD`, `CONCAT`), tornar explícita a promoção `int -> float` (`I2F`) e endereçar variáveis por slot, de modo que o sombreamento já está resolvido antes da execução. `&&` e `||` viram desvios e só avaliam o operando da direita quando necessário.

A máquina virtual detecta o que a análise estática não consegue garantir: divisão por zero com divisor não literal, estouro numérico, leitura de variável sem valor e entrada inválida em `read`. Todos são reportados com linha e coluna.

---

## 6. Exemplos de Execução — Código Válido (AST e Tabela de Símbolos)

### 6.1 Código de Entrada (`examples/valido_escopos.ml`)

```c
// Exemplo enxuto para demonstração da AST e Tabela de Símbolos
int x = 10;
float taxa = 1.5;
bool valido = x > 0 && !(x == 5);

if (valido) {
    int x = 20;          // shadowing válido no escopo do if
    float total = x * taxa;
    print(total);
} else {
    print(x);
}

while (x > 0) {
    x = x - 1;
}
```

### 6.2 Saída Real Obtida (`.venv/bin/python main.py examples/valido_escopos.ml`)

```text
==============================================================================
ARQUIVO ANALISADO: examples/valido_escopos.ml
==============================================================================

[2] ÁRVORE SINTÁTICA ABSTRATA (AST)
------------------------------------------------------------------------------
Program (lin 2, col 5)
├── VarDecl(int x) [lin 2, col 5]
│   └── init: Literal(int: 10) [lin 2, col 9]
├── VarDecl(float taxa) [lin 3, col 7]
│   └── init: Literal(float: 1.5) [lin 3, col 14]
├── VarDecl(bool valido) [lin 4, col 6]
│   └── init: BinaryOp('&&') : bool [lin 4, col 21]
│       ├── esq: BinaryOp('>') : bool [lin 4, col 17]
│       │   ├── esq: Identifier(x) : int [lin 4, col 15]
│       │   └── dir: Literal(int: 0) [lin 4, col 19]
│       └── dir: UnaryOp('!') : bool [lin 4, col 24]
│           └── op: BinaryOp('==') : bool [lin 4, col 28]
│               ├── esq: Identifier(x) : int [lin 4, col 26]
│               └── dir: Literal(int: 5) [lin 4, col 31]
├── IfStmt [lin 6, col 1]
│   ├── cond: Identifier(valido) : bool [lin 6, col 5]
│   ├── then: Block (lin 6, col 13)
│   │   ├── VarDecl(int x) [lin 7, col 9]
│   │   │   └── init: Literal(int: 20) [lin 7, col 13]
│   │   ├── VarDecl(float total) [lin 8, col 11]
│   │   │   └── init: BinaryOp('*') : float [lin 8, col 21]
│   │   │       ├── esq: Identifier(x) : int [lin 8, col 19]
│   │   │       └── dir: Identifier(taxa) : float [lin 8, col 23]
│   │   └── PrintStmt [lin 9, col 5]
│   │       └── expr: Identifier(total) : float [lin 9, col 11]
│   └── else: Block (lin 10, col 8)
│       └── PrintStmt [lin 11, col 5]
│           └── expr: Identifier(x) : int [lin 11, col 11]
└── WhileStmt [lin 14, col 1]
    ├── cond: BinaryOp('>') : bool [lin 14, col 10]
    │   ├── esq: Identifier(x) : int [lin 14, col 8]
    │   └── dir: Literal(int: 0) [lin 14, col 12]
    └── body: Block (lin 14, col 15)
        └── Assign(x) [lin 15, col 5]
            └── valor: BinaryOp('-') : int [lin 15, col 11]
                ├── esq: Identifier(x) : int [lin 15, col 9]
                └── dir: Literal(int: 1) [lin 15, col 13]

[3] TABELA DE SÍMBOLOS
------------------------------------------------------------------------------
┌────────┬───────┬────────┬───────┬───────────┬─────────────┬──────────────┬───────┐
│ Escopo │ Prof. │ Nome   │ Tipo  │ Categoria │ Decl. (L:C) │ Inicializada │ Usada │
├────────┼───────┼────────┼───────┼───────────┼─────────────┼──────────────┼───────┤
│ global │ 0     │ x      │ int   │ variável  │ 2:5         │ Sim          │ Sim   │
│ global │ 0     │ taxa   │ float │ variável  │ 3:7         │ Sim          │ Sim   │
│ global │ 0     │ valido │ bool  │ variável  │ 4:6         │ Sim          │ Sim   │
│ if#1   │ 1     │ x      │ int   │ variável  │ 7:9         │ Sim          │ Sim   │
│ if#1   │ 1     │ total  │ float │ variável  │ 8:11        │ Sim          │ Sim   │
└────────┴───────┴────────┴───────┴───────────┴─────────────┴──────────────┴───────┘

[4] DIAGNÓSTICOS (ERROS E AVISOS)
------------------------------------------------------------------------------
Nenhum erro ou aviso encontrado. Código-fonte válido!
==============================================================================
RESULTADO FINAL: APROVADO (0 erros) | Avisos: 0
==============================================================================
```

Observa-se na AST anotada que `x * taxa` (linha 8) promove automaticamente o resultado de `int * float` para `float`, e na Tabela de Símbolos a variável `x` no escopo `if#1` (profundidade 1) sombreia corretamente a variável `x` do escopo `global` (profundidade 0).

---

## 7. Testes com Códigos Válidos e Inválidos

### 7.1 Caso Inválido — Erros Léxicos (`examples/invalido_lexico.ml`)

```c
// Exemplo contendo erros léxicos com linha e coluna
int valor = 10 @ 2;
float preco = $99.5;
string saudacao = "Ola mundo sem fechar
print(valor);
/* Comentário de bloco aberto sem fechamento
```

**Diagnósticos reportados:**

```text
[ERRO LÉXICO] Linha 2, Coluna 16: Caractere inválido '@'.
       2 | int valor = 10 @ 2;
         |                ^

[ERRO LÉXICO] Linha 3, Coluna 15: Caractere inválido '$'.
       3 | float preco = $99.5;
         |               ^

[ERRO LÉXICO] Linha 4, Coluna 19: Literal string não fechado (aspas '"' ausentes).
       4 | string saudacao = "Ola mundo sem fechar
         |                   ^

[ERRO LÉXICO] Linha 6, Coluna 1: Comentário de bloco '/*' não foi fechado antes do fim do arquivo.
       6 | /* Comentário de bloco aberto sem fechamento
         | ^

[ERRO SINTÁTICO] Linha 2, Coluna 18: Token inesperado '2' (tipo INT_LIT).
       2 | int valor = 10 @ 2;
         |                  ^

[ERRO SINTÁTICO] Linha 5, Coluna 1: Token inesperado 'print' (tipo PRINT).
       5 | print(valor);
         | ^

RESULTADO FINAL: REPROVADO (4 léxico(s), 2 sintático(s), 0 semântico(s)) | Avisos: 1
```

### 7.2 Caso Inválido — Erros Sintáticos (`examples/invalido_sintatico.ml`)

```c
// Exemplo contendo erros sintáticos
int a = 10
int b = (a + 5;
if (a > 0) {
    print(a);
}
int c = 1 + * 2;
```

**Diagnósticos reportados:**

```text
[ERRO SINTÁTICO] Linha 3, Coluna 1: Token inesperado 'int' (tipo INT).
       3 | int b = (a + 5;
         | ^

[ERRO SINTÁTICO] Linha 7, Coluna 13: Token inesperado '*' (tipo TIMES).
       7 | int c = 1 + * 2;
         |             ^

[ERRO SEMÂNTICO] Linha 4, Coluna 5: Variável 'a' não foi declarada neste escopo.
       4 | if (a > 0) {
         |     ^

[ERRO SEMÂNTICO] Linha 5, Coluna 11: Variável 'a' não foi declarada neste escopo.
       5 |     print(a);
         |           ^

RESULTADO FINAL: REPROVADO (0 léxico(s), 2 sintático(s), 2 semântico(s)) | Avisos: 0
```

Nota-se a recuperação em modo pânico (`stmt : error SEMI`): após falhar na linha 2–3 (ponto e vírgula ausente), o parser sincronizou no `;`, reconheceu normalmente o bloco `if (a > 0) { print(a); }` e ainda identificou o segundo erro sintático na linha 7 (`1 + * 2`).

### 7.3 Caso Inválido — Erros Semânticos (`examples/invalido_semantico.ml`)

```c
// Exemplo contendo múltiplos erros semânticos
int x = 10;
int x = 20;                    // erro: redeclaração no mesmo escopo
int inteiro = "texto";         // erro: tipo incompatível (string -> int)
int truncado = 3.14;           // erro: perda de precisão (float -> int)

y = x + 1;                     // erro: variável 'y' não declarada
int z = naoExiste + 5;         // erro: variável 'naoExiste' não declarada

if (x + 1) {                   // erro: condição de 'if' não é bool
    int interno = 42;
    print(interno);
}
print(interno);                // erro: 'interno' fora de escopo

while ("sempre") {             // erro: condição de 'while' não é bool
    float r = 10.0 % 2;        // erro: '%' exige int
    print(r);
}

int erroOp = "abc" - 1;        // erro: '-' exige operandos numéricos
bool erroLog = x && true;      // erro: '&&' exige operandos bool
int divZero = x / 0;           // erro: divisão por zero literal

break;                         // erro: 'break' fora de laço
```

**Diagnósticos reportados (0 erros léxicos, 0 erros sintáticos, 13 erros semânticos):**

```text
[ERRO SEMÂNTICO] Linha 3, Coluna 5: Redeclaração da variável 'x' no escopo 'global' (já declarada na linha 2, coluna 5).
[ERRO SEMÂNTICO] Linha 4, Coluna 5: Incompatibilidade de tipos na inicialização de 'inteiro': esperado 'int', obtido 'string'.
[ERRO SEMÂNTICO] Linha 5, Coluna 5: Incompatibilidade de tipos na inicialização de 'truncado': esperado 'int', obtido 'float'.
[ERRO SEMÂNTICO] Linha 7, Coluna 1: Variável 'y' utilizada em atribuição não foi declarada.
[ERRO SEMÂNTICO] Linha 8, Coluna 9: Variável 'naoExiste' não foi declarada neste escopo.
[ERRO SEMÂNTICO] Linha 10, Coluna 7: Condição do comando 'if' deve ser do tipo 'bool', mas obteve 'int'.
[ERRO SEMÂNTICO] Linha 14, Coluna 7: Variável 'interno' não foi declarada neste escopo.
[ERRO SEMÂNTICO] Linha 16, Coluna 8: Condição do laço 'while' deve ser do tipo 'bool', mas obteve 'string'.
[ERRO SEMÂNTICO] Linha 17, Coluna 20: Operador '%' exige operandos 'int', mas recebeu 'float' e 'int'.
[ERRO SEMÂNTICO] Linha 21, Coluna 20: Operador aritmético '-' exige operandos numéricos, mas recebeu 'string' e 'int'.
[ERRO SEMÂNTICO] Linha 22, Coluna 18: Operador lógico '&&' exige operandos 'bool', mas recebeu 'int' e 'bool'.
[ERRO SEMÂNTICO] Linha 23, Coluna 19: Divisão por zero literal detectada.
[ERRO SEMÂNTICO] Linha 25, Coluna 1: Comando 'break' só pode ser utilizado dentro de laços 'while' ou 'for'.
```

### 7.4 Suíte de Testes Automatizados

Os 10 testes da entrega original, em `tests/test_analyzer.py`, cobrem:
1. Ausência de conflitos LALR(1) na geração da tabela do PLY (`test_grammar_has_no_lalr_conflicts`);
2. Programa completo válido com todos os recursos da linguagem (`test_valid_complete_example`);
3. Controle de escopos aninhados e *shadowing* (`test_valid_scopes_example`);
4. Erros léxicos com verificação exata de `(linha, coluna)` (`test_lexical_errors_with_line_and_column`);
5. Erros sintáticos e recuperação (`test_syntax_errors_detected`);
6. Todas as regras semânticas de erro (`test_semantic_errors_example`);
7. Precedência e associatividade na AST (`test_precedence_and_associativity_in_ast`);
8. Avisos de variável não inicializada e variável não utilizada (`test_uninitialized_and_unused_warnings`);
9. Isolamento do escopo de declaração do laço `for` (`test_for_scope_isolation`);
10. Rejeição de `continue` fora de laço (`test_continue_outside_loop`).

Os demais módulos em `tests/` cobrem lexer, parser, regras semânticas, bytecode e máquina virtual, CLI, API e uso concorrente do analisador.

---

## 8. Conclusão

A integração de `ply.lex` e `ply.yacc` com uma Árvore Sintática Abstrata tipada e uma Tabela de Símbolos hierárquica permitiu implementar todo o front-end de análise da MiniLang de forma modular, extensível e livre de conflitos LALR(1). O sistema demonstra na prática o papel da gramática livre de contexto na construção estrutural do programa e a atuação da análise semântica na garantia de consistência de escopos, tipos e fluxo de controle, fornecendo diagnósticos precisos com linha e coluna. O back-end acrescentado depois reaproveita a AST anotada para gerar bytecode e executar os programas aprovados.

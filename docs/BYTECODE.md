# Bytecode e máquina virtual da MiniLang

O gerador (`src/codegen.py`) percorre a AST verificada e emite instruções para uma máquina de pilha (`src/vm.py`). Para ver o resultado: `python main.py programa.ml --bytecode`.

## Modelo de execução

- **Código:** lista de instruções com no máximo um operando. O endereço é o índice na lista.
- **Pilha de operandos:** guarda valores intermediários. Fica vazia entre um comando e outro.
- **Slots:** memória das variáveis. Cada declaração do programa recebe um slot próprio, por isso variáveis de mesmo nome em escopos diferentes não se confundem e não há busca por nome em execução.
- **Posição:** cada instrução guarda a linha e a coluna de origem, usadas nos erros de execução.

## Instruções

Na coluna "Pilha", o topo fica à direita.

| Instrução | Operando | Pilha (antes → depois) | Efeito |
| :--- | :--- | :--- | :--- |
| `PUSH` | valor | → v | Empilha uma constante |
| `LOAD` | slot | → v | Empilha a variável; erro se não inicializada |
| `STORE` | slot | v → | Grava o topo na variável |
| `CLEAR` | slot | → | Marca a variável como não inicializada |
| `I2F` | | int → float | Promoção implícita de `int` para `float` |
| `IADD` `ISUB` `IMUL` `IDIV` `IMOD` | | a b → r | Aritmética inteira |
| `FADD` `FSUB` `FMUL` `FDIV` | | a b → r | Aritmética de ponto flutuante |
| `INEG` `FNEG` | | a → r | Troca de sinal |
| `CONCAT` | | a b → r | Concatenação de strings |
| `EQ` `NE` `LT` `LE` `GT` `GE` | | a b → bool | Comparação |
| `NOT` | | bool → bool | Negação lógica |
| `JMP` | endereço | → | Desvio incondicional |
| `JMPF` | endereço | bool → | Desvia se o topo for `false` |
| `READ` | slot | → | Lê uma linha da entrada e grava na variável |
| `PRINT` | | v → | Escreve o valor e uma quebra de linha |
| `HALT` | | → | Encerra o programa |

`&&` e `||` não têm instrução própria: viram desvios, de modo que o operando da direita só é avaliado quando necessário. `a && b` é compilado assim:

```text
      <a>
      JMPF  F
      <b>
      JMP   fim
F:    PUSH  false
fim:
```

Em um `for`, `continue` desvia para a atualização e `break` para a primeira instrução depois do laço.

## Semântica de execução

| Tema | Regra |
| :--- | :--- |
| `int` | 64 bits com sinal; estouro é erro de execução |
| `float` | IEEE 754 de precisão dupla; resultado infinito é erro de execução |
| `int / int` | Trunca em direção a zero: `-7 / 2` é `-3` |
| `%` | Resto com o sinal do dividendo: `-7 % 3` é `-1` |
| Divisão ou módulo por zero | Erro de execução, também para `float` |
| Promoção | O operando `int` vira `float` antes da operação; `1 / 2 + 0.5` é `0.5`, porque a divisão é inteira |
| Variável sem valor | A leitura é erro de execução; uma declaração sem valor dentro de um laço volta a ficar vazia a cada iteração |
| `print` | Uma linha por chamada; `bool` sai como `true` ou `false` |
| `read` | Consome uma linha e a converte para o tipo da variável; em `string`, a linha inteira |
| `string` | Até 1.000.000 de caracteres (4.096 na API) |

Os erros de execução interrompem o programa e informam linha e coluna. O que já foi impresso é mantido.

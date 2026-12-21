// Imprime 15 termos da sequência de Fibonacci e a razão entre os dois termos seguintes
int anterior = 0;
int atual = 1;

for (int i = 1; i <= 15; i = i + 1) {
    print(anterior);
    int proximo = anterior + atual;
    anterior = atual;
    atual = proximo;
}

float maior = atual;  // promoção int -> float: sem ela a divisão seria inteira
print("Razão entre os dois termos seguintes:");
print(maior / anterior);

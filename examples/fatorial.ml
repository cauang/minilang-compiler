// Lê 'n' e imprime n!; a partir de 21 o resultado não cabe em um int de 64 bits
int n;
read(n);

if (n < 0) {
    print("Fatorial não definido para números negativos");
} else {
    int resultado = 1;
    for (int i = 2; i <= n; i = i + 1) {
        resultado = resultado * i;
    }
    print(resultado);
}

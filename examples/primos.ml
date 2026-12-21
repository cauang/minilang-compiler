// Imprime os números primos até 'limite' por divisão sucessiva
int limite = 50;

for (int n = 2; n <= limite; n = n + 1) {
    bool primo = true;
    for (int d = 2; d * d <= n; d = d + 1) {
        if (n % d == 0) {
            primo = false;
            break;
        }
    }
    if (!primo) {
        continue;
    }
    print(n);
}

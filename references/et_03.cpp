#include <iostream>
#include <iomanip>
using namespace std;
int main() {
    float n, p, t;
    cin >> n >> p >> t;
    for (int i = 0; i < t; i++) {
        n += n * p / 100;
    }
    cout << fixed << setprecision(2) << n;
}
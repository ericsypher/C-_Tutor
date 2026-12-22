#include <iostream>
#include <unordered_set>
using namespace std;

int main() {
    int n;
    cin >> n;

    unordered_set<int> seen;
    seen.reserve(n * 2 + 1);
    int filled = 0;
    for (int i = 0; i < n; i++) {
        int v;
        if (cin >> v) {
            seen.insert(v);
            filled++;
        }
    }

    // если чисел введено меньше n, считаем только реально введённые
    cout << (int)seen.size();
    return 0;
}
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, m;
    cin >> n >> m;
    vector<int> a;
    int x;
    for (int i = 0; i < n * m; i++) {
        if (!(cin >> x)) break;
        a.push_back(x);
    }

    int cnt = 0;
    int N = (int)a.size();
    vector<char> paired(N, 0);

    for (int i = 0; i < N; i++) {
        if (paired[i]) continue;
        cnt++;                       // выбор первой картинки пары
        for (int j = i + 1; j < N; j++) {
            if (paired[j]) continue;
            cnt++;                   // перебор: открыл очередную картинку
            if (a[i] == a[j]) {
                cnt += 2;            // зачёркивание пары (2 действия)
                paired[i] = 1;
                paired[j] = 1;
                break;
            }
        }
    }
    cout << cnt;
    return 0;
}
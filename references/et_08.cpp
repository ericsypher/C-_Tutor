#include <bits/stdc++.h>
using namespace std;
int main() {
    string password;
    int n;
    cin >> password >> n;
    vector<string> words(n);
    for (int i = 0; i < n; ++i)
        cin >> words[i];
    vector<tuple<string, int, int>> groups;
    groups.reserve(n);
    for (int idx = 0; idx < n; ++idx) {
        const string& w = words[idx];
        string common;
        int cnt = 0;
        int len = min(password.size(), w.size());
        for (int i = 0; i < len; ++i) {
            if (password[i] == w[i]) {
                common += password[i];
                ++cnt;
            }
        }
        groups.emplace_back(common, cnt, idx);
    }
    stable_sort(groups.begin(), groups.end(),
                [](const auto& a, const auto& b) {
                    return get<1>(a) > get<1>(b);
                });
    for (const auto& [letters, cnt, idx] : groups)
        cout << letters << cnt;
    cout << '\n';
    return 0;
}
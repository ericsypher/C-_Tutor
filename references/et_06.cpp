#include <iostream>
#include <iomanip>
#include <sstream>
#include <string>
using namespace std;

int main() {
    string line;
    getline(cin, line);

    stringstream ss(line);
    string lastTime = "";
    int lastStop = 0;

    string t;
    int st = 0;
    while (ss >> t) {
        if (!(ss >> st)) break;
        lastTime = t;
        lastStop = st;
    }

    if (lastTime.empty()) {
        cout << "00:00";
        return 0;
    }

    size_t cpos = lastTime.find(':');
    int h = 0, m = 0;
    if (cpos != string::npos) {
        h = stoi(lastTime.substr(0, cpos));
        m = stoi(lastTime.substr(cpos + 1));
    }

    int total = h * 60 + m + lastStop;
    int hh = (total / 60) % 24;
    int mm = total % 60;

    cout << setw(2) << setfill('0') << hh << ':'
         << setw(2) << setfill('0') << mm;
    return 0;
}
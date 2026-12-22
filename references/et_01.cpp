#include <iostream>
#include <stdio.h>
using namespace std;
int main() {
    string s;
    cin >> s; 
    int sim[256] = {0}; 
    double kol, ver;
    kol = s.length(); 
    for (int i = 0; i < kol; i++) 
    {
        char c = s[i]; 
        sim[c]++; 
    }
    double max_ver = 0.0; 
    for (int i = 0; i < 256; i++) {
        if (sim[i] > 0) { 
            ver = sim[i] / kol; 
            if (ver > max_ver) {
                max_ver = ver; 
            }
        }
    }
    printf ("%.2f",max_ver);
    return 0;
}
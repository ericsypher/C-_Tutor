#include <iostream>
using namespace std;
int main() {
	int n, a, b, c, d, vs;
    cin >> n;
	a = n / 100 ;
	d = n % 100 ;
	b = d / 10 ;
	c = d % 10 ;
	if ((a == c && b == a + 1)||(a == c && b == a - 1) || (a == b && b == c))
    {cout << n;}
    else { vs = a + b + c;
        a = vs / 3;
        if (vs % 3 == 0) {cout << a  * 100 + a * 10 + a;}
        else {if (vs % 3 == 1)  {cout << a  * 100 + (a + 1) * 10 + a;}
        else {if (vs % 3 == 2)  {cout << (a + 1)  * 100 + a  * 10 + (a + 1);}}}}
    return 0;
}
#include <iostream>
#include <string>
using namespace std;
int main(){
	string mas[5];
	for (int i = 0; i < 5; ++i)	cin >> mas[i];
	string p[10] ={
		"1111\n1001\n1001\n1001\n1111",
		"0001\n0001\n0001\n0001\n0001",
		"1111\n0001\n1111\n1000\n1111",
		"1111\n0001\n1111\n0001\n1111",
		"1001\n1001\n1111\n0001\n0001",
		"1111\n1000\n1111\n0001\n1111",
		"1111\n1000\n1111\n1001\n1111",
		"1111\n0001\n0001\n0001\n0001",
		"1111\n1001\n1111\n1001\n1111",
		"1111\n1001\n1111\n1000\n1111"
	};
	for (int i = 0; i < 10; ++i){
		if (mas[0] + "\n" + mas[1] + "\n" + mas[2] + "\n" + mas[3] + "\n" + mas[4] == p[i]){
			cout << i;
			return 0;
		}
	}
	cout << 9;
}
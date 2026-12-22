#include <iostream>
#include <cmath>
using namespace std;
int main(){
	int n;
	cin >> n;
	int* arr = new int[n];
	for (int i = 0; i < n; i++){
		cin >> arr[i];
	}
	int max=arr[0], min=arr[0];
	for (int i = 0; i < n; i++){
		if (arr[i] > max){
			max = arr[i];
		}
		if (arr[i] < min){
			min = arr[i];
		}
	}
	int res = (max+min)/2;
	if (max - res == res - min){
		cout << res;
	}
	else{
		cout << 0;
	}
}
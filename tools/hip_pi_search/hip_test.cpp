#include <hip/hip_runtime.h>
#include <cstdio>

__global__ void addk(int* a, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < n) a[i] += 1;
}

int main() {
    int cnt = 0;
    hipError_t e = hipGetDeviceCount(&cnt);
    printf("hipGetDeviceCount: %d err=%d (%s)\n", cnt, (int)e, hipGetErrorString(e));
    if (cnt == 0) return 1;
    hipDeviceProp_t prop;
    hipGetDeviceProperties(&prop, 0);
    printf("device: %s, gcnArchName=%s, totalGlobalMem=%.2f GB\n",
           prop.name, prop.gcnArchName, prop.totalGlobalMem / 1e9);

    int n = 1024;
    int* d; hipMalloc(&d, n * sizeof(int));
    int h[1024]; for (int i = 0; i < n; i++) h[i] = i;
    hipMemcpy(d, h, n * sizeof(int), hipMemcpyHostToDevice);
    addk<<<(n + 255) / 256, 256>>>(d, n);
    hipDeviceSynchronize();
    hipMemcpy(h, d, n * sizeof(int), hipMemcpyDeviceToHost);
    printf("result[0]=%d result[1023]=%d (ожидалось 1 и 1024)\n", h[0], h[1023]);
    hipFree(d);
    return 0;
}

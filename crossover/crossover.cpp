// C++ side of the array-scan vs hash-lookup crossover experiment (compile: c++ -O2 -std=c++17 crossover.cpp -o crossover)
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <numeric>
#include <random>
#include <unordered_map>
#include <vector>
static volatile long sink;
int main(int argc, char** argv) {
    const unsigned SEED = 20260823; const int REPEATS = 21, WARMUPS = 3;
    std::vector<int> grid = {1,2,3,4,6,8,12,16,24,32,48,64,96,128,192,256,512,1024,4096,16384,65536};
    FILE* f = fopen(argc > 1 ? argv[1] : "out_cpp.csv", "w");
    fprintf(f, "language,structure,mode,n,queries,repeat,ns_per_query\n");
    for (int n : grid) {
        std::mt19937 rng(SEED + n); std::vector<int> v(n); std::iota(v.begin(), v.end(), 0); std::shuffle(v.begin(), v.end(), rng);
        std::unordered_map<int,int> m; for (int x : v) m.emplace(x, x);
        int Q = std::max(200, std::min(20000, 2000000 / n));
        std::vector<int> hit(Q), miss(Q);
        for (int i = 0; i < Q; ++i) { hit[i] = v[rng() % n]; miss[i] = n + i; }
        for (int mode = 0; mode < 2; ++mode) {
            const std::vector<int>& qs = mode == 0 ? hit : miss; long want = mode == 0 ? Q : 0;
            for (int s = 0; s < 2; ++s) {
                for (int r = 0; r < WARMUPS + REPEATS; ++r) {
                    long c = 0; auto t0 = std::chrono::steady_clock::now();
                    if (s == 0) { for (int q : qs) c += (std::find(v.begin(), v.end(), q) != v.end()); }
                    else        { for (int q : qs) c += (m.find(q) != m.end()); }
                    auto t1 = std::chrono::steady_clock::now(); sink = c;
                    if (c != want) { fprintf(stderr, "correctness failure\n"); return 1; }
                    if (r >= WARMUPS) fprintf(f, "cpp,%s,%s,%d,%d,%d,%.4f\n", s == 0 ? "array" : "hash", mode == 0 ? "hit" : "miss", n, Q, r - WARMUPS,
                        std::chrono::duration<double, std::nano>(t1 - t0).count() / Q);
                }
            }
        }
    }
    fclose(f); return 0;
}

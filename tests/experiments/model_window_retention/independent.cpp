// Enumerate the independent 6! x 6! row orders for two fixed panels.
#include <algorithm>
#include <array>
#include <iostream>

using Six = std::array<int, 6>;
using Program = std::array<int, 12>;

int main() {
    int labels[12], gram[12][12];
    for (int &label : labels)
        if (!(std::cin >> label) || label < 0 || label > 2) return 1;
    for (auto &row : gram)
        for (auto &entry : row)
            if (!(std::cin >> entry) || entry < -16448 || entry > 16448) return 1;
    auto best = [](const int *s) {
        int i = (s[1] > s[0]);
        return s[2] > s[i] ? 2 : i;
    };
    int count[2][7][7] = {}, same[2][7][7] = {};
    Six p{0, 1, 2, 3, 4, 5};
    do {
        Six q{0, 1, 2, 3, 4, 5};
        do {
            for (int variant : {0, 1}) {
                Program order;
                for (int i = 0; i < 6; ++i) {
                    order[variant ? (2 * i) : i] = p[i];
                    order[variant ? (2 * i + 1) : (6 + i)] = q[i] + 6;
                }
                int scores[12][3] = {};
                for (int pass = 0; pass < 6; ++pass)
                    for (int i : order) {
                        int j = best(scores[i]);
                        int y = labels[i];
                        if (j == y) continue;
                        for (int r = 0; r < 12; ++r) {
                            scores[r][j] -= gram[i][r];
                            scores[r][y] += gram[i][r];
                        }
                    }
                int hits[2] = {};
                for (int i = 0; i < 12; ++i)
                    hits[i / 6] += best(scores[i]) == labels[i];
                ++count[variant][hits[0]][hits[1]];
                if (p == q) ++same[variant][hits[0]][hits[1]];
            }
        } while (std::next_permutation(q.begin(), q.end()));
    } while (std::next_permutation(p.begin(), p.end()));
    for (int v : {0, 1})
        for (int i = 0; i <= 6; ++i)
            for (int j = 0; j <= 6; ++j)
                if (count[v][i][j])
                    std::cout << v << ' ' << i << ' ' << j << ' ' << count[v][i][j]
                              << ' ' << same[v][i][j] << '\n';
}

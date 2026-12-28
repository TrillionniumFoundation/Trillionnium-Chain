"""A queueing calculation for compatible arrivals only. Excludes all service time."""
from math import exp, expm1, fsum, isfinite


def upper_tail(k, x):
    if not 1 <= k <= 15 or not isfinite(x) or x < 0:
        raise ValueError("domain")
    if k == 1:
        return -expm1(-x)
    # Direct positive upper-tail series avoids subtracting almost equal
    # numbers at low offered load. The lower finite sum is stable above k.
    p = exp(-x)
    if x >= k:
        acc = [p]
        for i in range(1, k):
            p *= x / i
            acc.append(p)
        return 1 - fsum(acc)
    for i in range(1, k + 1):
        p *= x / i
    terms = [p]
    i = k
    while p > 0:
        i += 1
        p *= x / i
        terms.append(p)
        if p < 1e-16 * terms[0]:
            break
    return fsum(terms)


def stats(rate, size, timeout):
    if not (type(size) is int and 1 <= size <= 16 and isfinite(rate) and rate > 0
            and isfinite(timeout) and timeout >= 0):
        raise ValueError("domain")
    tails = [upper_tail(k, rate*timeout) for k in range(1, size)]
    mean = 1 + fsum(tails)
    head = fsum(tails) / rate
    wait = fsum((i+1)*s for i, s in enumerate(tails)) / (rate*mean)
    return mean, tails[-1] if tails else 1.0, head, wait


if __name__ == "__main__":
    print("rate batch_limit expected_size full_probability head_seconds mean_seconds")
    for rate in (1, 10, 100, 500):
        for limit in (8, 16):
            print(rate, limit, *[f"{v:.7g}" for v in stats(rate, limit, 0.1)])

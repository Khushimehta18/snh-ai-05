"""Spike 4 (throwaway): Beta-Bernoulli per-bucket confidence update on SIMULATED outcomes."""
import random
from fractions import Fraction

def post_mean(a, b, k, n):
    return (a + k) / (a + b + n)

# closed-form check with exact arithmetic
for a, b, k, n in [(1, 1, 0, 0), (1, 1, 3, 5), (2, 2, 40, 50), (1, 1, 5, 5)]:
    exact = Fraction(a + k, a + b + n)
    assert abs(post_mean(a, b, k, n) - float(exact)) < 1e-12
print("posterior mean matches exact fraction on 4 cases")

# behaviour at small n: true rate 0.8, prior Beta(1,1), seed fixed
rng = random.Random(7)
outs = [1 if rng.random() < 0.8 else 0 for _ in range(50)]
for n in (0, 5, 50):
    print(f"n={n:2d} k={sum(outs[:n]):2d} posterior mean={post_mean(1,1,sum(outs[:n]),n):.3f} (true 0.8, prior mean 0.5)")

# simulated decision set: raw score claims 0.9 in bucket A and 0.6 in bucket B; real correct rates are 0.7 and 0.65
rng = random.Random(11)
def make(n):
    rows = []
    for _ in range(n):
        bucket = rng.choice("AB")
        claimed = 0.9 if bucket == "A" else 0.6
        true_p = 0.7 if bucket == "A" else 0.65
        rows.append((bucket, claimed, 1 if rng.random() < true_p else 0))
    return rows
train, test = make(100), make(100)   # calibrate on train, report on held-out test
counts = {b: [sum(y for bb, _, y in train if bb == b), sum(1 for bb, _, _ in train if bb == b)] for b in "AB"}
print("train counts (k,n):", counts)
recal = {b: post_mean(1, 1, k, n) for b, (k, n) in counts.items()}
print("recalibrated:", {b: round(v, 3) for b, v in recal.items()})

def brier(ps, ys): return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys)
def ece(ps, ys, m=5):
    tot = 0.0
    for i in range(m):
        idx = [j for j, p in enumerate(ps) if (p >= i / m and (p < (i + 1) / m or (i == m - 1 and p <= 1)))]
        if idx:
            conf = sum(ps[j] for j in idx) / len(idx); acc = sum(ys[j] for j in idx) / len(idx)
            tot += len(idx) / len(ps) * abs(conf - acc)
    return tot
ys = [y for _, _, y in test]
raw = [c for _, c, _ in test]; cal = [recal[b] for b, _, _ in test]
base = sum(y for _, _, y in train) / len(train)
print(f"held-out n={len(test)} (SIMULATED)")
print(f"  raw claimed  : Brier {brier(raw, ys):.4f}  ECE(5 bins) {ece(raw, ys):.4f}")
print(f"  recalibrated : Brier {brier(cal, ys):.4f}  ECE(5 bins) {ece(cal, ys):.4f}")
print(f"  base rate {base:.2f}: Brier {brier([base]*len(ys), ys):.4f}")
print("  reliability (recalibrated): bin -> (count, mean conf, accuracy)")
m = 5
for i in range(m):
    idx = [j for j, p in enumerate(cal) if (p >= i / m and p < (i + 1) / m) or (i == m - 1 and p == 1)]
    if idx: print(f"   [{i/m:.1f},{(i+1)/m:.1f}) -> ({len(idx)}, {sum(cal[j] for j in idx)/len(idx):.3f}, {sum(ys[j] for j in idx)/len(idx):.3f})")
assert brier(cal, ys) < brier(raw, ys)
print("SPIKE4 PASS (results are simulated; bucket-level ECE on 100 points is noisy)")

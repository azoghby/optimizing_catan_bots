"""Estimate confirmation from the two public bundles, in proposer order."""
from math import exp


def features(original, counter):
    a, b = original[:5], original[5:10]
    x, y = counter[:5], counter[5:10]
    add = [max(0, i-j) for i,j in zip(x+y, a+b)]
    drop = [max(0, i-j) for i,j in zip(a+b, x+y)]
    return [1, sum(a), sum(b), sum(add[:5]), sum(add[5:]), sum(drop[:5]), sum(drop[5:]),
            int(sum(x) > sum(y)), int(sum(x) < sum(y)), int(sum(x) == sum(y) == 1),
            *x, *y, *add, *drop]


WEIGHTS = (
    -0.915842, 0.088158, 0.303458, -0.533464, -0.507854,
    -0.0745, -0.382378, -0.295053, 0.253735, 0.100029,
    0.062541, -0.086879, 0.207148, -0.05196, -0.501656,
    -0.17954, 0.07699, -0.406777, 0.256017, 0.43129,
    0.105568, -0.093657, -0.034617, -0.519647, 0.008888,
    -0.24679, -0.192395, 0.038407, -0.342228, 0.235152,
    -0.079576, -0.100302, 0.006767, 0.190257, -0.091647,
    -0.046886, -0.04675, -0.324639, -0.026401, 0.062298,
)


def confirmation(original, counter):
    score = sum(a*b for a,b in zip(features(tuple(original), tuple(counter)), WEIGHTS, strict=True))
    return 1/(1+exp(-score))

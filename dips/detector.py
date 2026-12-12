"""The detector sees only center timestamps (s) and measured normalized flux."""
from itertools import accumulate
from statistics import median
from math import sqrt
import sys, json

def find(t, y):
    mid = median(y)
    sigma = max(1.e-5, 1.4826 * median(abs(x-mid) for x in y))
    dt = (t[-1]-t[0])/(len(t)-1)
    sums = list(accumulate((mid-x for x in y), initial=0))
    best, center = 0, None
    for width in (0.08,0.15,0.23,0.30,0.60,1.2,1.8,2.2,2.6):
        k = max(2,round(width/dt))
        scale = sigma*sqrt(k)
        for i in range(len(t)+1-k):
            depth_sum = sums[i+k]-sums[i]
            if depth_sum > max(0.18*k, scale*max(best,6)):
                best, center = depth_sum/scale, (t[i]+t[i+k-1])/2
    return center

if __name__ == '__main__':
    for row in sys.stdin:
        t,y = json.loads(row)
        print(json.dumps(find(t,y)))

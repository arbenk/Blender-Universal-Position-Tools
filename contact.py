"""沿指定轴计算两组三角面从外侧接近时的首次接触。"""


def bounds(tri):
    x, y, z = zip(*tri)
    return min(x), max(x), min(y), max(y), min(z), max(z)


def tree(items):
    cols = list(zip(*(box for box, _ in items)))
    box = tuple((min if i % 2 == 0 else max)(c) for i, c in enumerate(cols))
    if len(items) <= 6:
        return box, items, ()
    k = 0 if box[1]-box[0] >= box[3]-box[2] else 2
    items.sort(key=lambda t: t[0][k]+t[0][k+1])
    mid = len(items)//2
    return box, (), (tree(items[:mid]), tree(items[mid:]))


def gaps(a, b):
    # 投影重叠区域上的高度差是线性的，极值出现在原顶点或边交点。
    for points, face, sign in ((a,b,1), (b,a,-1)):
        (x,y,z), p, q = face
        u,v = p[0]-x, p[1]-y
        r,s = q[0]-x, q[1]-y
        det = u*s-v*r
        if det:
            for i,j,h in points:
                m = ((i-x)*s-(j-y)*r)/det
                n = ((j-y)*u-(i-x)*v)/det
                if min(m,n,1-m-n) >= -1e-10:
                    yield sign*(h-z-m*(p[2]-z)-n*(q[2]-z))
    for k, (x,y,z) in enumerate(a):
        p = a[k-1]
        u,v = p[0]-x,p[1]-y
        for l, (i,j,h) in enumerate(b):
            q = b[l-1]
            r,s = q[0]-i,q[1]-j
            det = u*s-v*r
            if det:
                m = ((i-x)*s-(j-y)*r)/det
                n = ((i-x)*v-(j-y)*u)/det
                if 0 <= m <= 1 and 0 <= n <= 1:
                    yield z+m*(p[2]-z)-h-n*(q[2]-h)


def contact(source, target, *, forward=False):
    best = float('inf')

    def relevant(a,b):
        return ((not forward or a[5] >= b[4]) and a[4]-b[5] < best and a[0] <= b[1] and b[0] <= a[1]
                and a[2] <= b[3] and b[2] <= a[3])

    def visit(a,b):
        nonlocal best
        if not relevant(a[0], b[0]):
            return
        if a[2] or b[2]:
            pairs = [(i,j) for i in a[2] or (a,) for j in b[2] or (b,)]
            for i,j in sorted(pairs, key=lambda pair: pair[0][0][4]-pair[1][0][5]):
                visit(i,j)
        else:
            for ab,at in a[1]:
                for bb,bt in b[1]:
                    if relevant(ab,bb):
                        distances = list(gaps(at, bt))
                        if not distances:
                            continue
                        # 同一对三角形的可接触位移构成连续区间。
                        # 排除整个区间都在后方的面，跨过零表示已经相交。
                        if forward and max(distances) < 0:
                            continue
                        gap = min(distances)
                        best = min(best, max(0, gap) if forward else gap)

    visit(tree([(bounds(t),t) for t in source]), tree([(bounds(t),t) for t in target]))
    return None if best == float('inf') else best

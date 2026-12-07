"""Paired aggregation of counts with common exposure in each series."""
from statistics import mean, median
from math import comb

def compare(records, k=3):
    """Rows are (series_id, eligible_points, baseline_count, candidate_count)."""
    rows = list(records)
    if not rows or len({r[0] for r in rows}) != len(rows):
        raise ValueError("A nonempty collection of distinct series is required")
    if any(n <= 0 or not (0 <= a <= n and 0 <= b <= n) for _,n,a,b in rows):
        raise ValueError("Invalid exposure or count")
    total = sum(n for _,n,_,_ in rows)
    before = [100*a/n for _,n,a,b in rows]
    after = [100*b/n for _,n,a,b in rows]
    changes = [b-a for a,b in zip(before,after)]
    counts = [b-a for _,n,a,b in rows]
    plus = sum(x>0 for x in counts)
    minus = sum(x<0 for x in counts)
    votes = plus + minus
    tail = sum(comb(votes,j) for j in range(min(plus,minus)+1))
    winners = [i for i in sorted(range(len(rows)),key=lambda i:counts[i]) if counts[i]<0][:k]
    removed = -sum(x for x in counts if x<0)
    gross_top = -sum(counts[i] for i in winners)
    return dict(series=len(rows), exposure=total,
        macro_before=mean(before),macro_after=mean(after),
        pooled_before=100*sum(r[2] for r in rows)/total,pooled_after=100*sum(r[3] for r in rows)/total,
        pooled_delta=100*sum(counts)/total,macro_delta=mean(changes),median_delta=median(changes),
        increased=plus,decreased=minus,tied=len(rows)-votes,sign_p=min(1.,2*tail/2**votes),
        top_reducers=[rows[i][0] for i in winners],top_removed=gross_top,
        gross_removed=removed,top_fraction_of_gross=gross_top/removed if removed else None,
        net=sum(counts))

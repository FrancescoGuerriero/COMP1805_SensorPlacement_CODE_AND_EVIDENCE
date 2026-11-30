"""Exact worst-case expected coverage in a total-variation / L1 probability ball.

For a finite set of *simulated* failure scenarios, minimize q @ coverage
subject to q>=0, sum(q)=1, ||q-p0||_1 <= radius (0 <= radius <= 2).

An optimal solution transfers probability mass from high-coverage events to
low-coverage events. This finite-dimensional transportation algorithm avoids
an LP solve at every candidate evaluation; it does not estimate real-world
failure probabilities or provide a guarantee for unseen event types.
"""
from __future__ import annotations
from math import fsum, isfinite
from .minimax_risk import normalized_weights


def worst_case_l1(values, reference_weights, radius: float):
    """Return (minimum expected coverage, adversarial probabilities).

    The L1 radius is the total absolute change in scenario probabilities.
    Moving mass m from one event to another costs L1 distance 2*m.
    """
    vals=tuple(float(v) for v in values)
    p0=normalized_weights(reference_weights)
    if len(vals)!=len(p0) or any(not isfinite(v) or v<0 or v>1+1e-10 for v in vals):
        raise ValueError('Coverage vector incompatible with probability vector')
    if not isfinite(radius) or radius<0 or radius>2:
        raise ValueError('L1 radius must be finite in [0,2]')
    # Max-min expected coverage puts extra mass on the lowest scores.
    q=list(p0)
    senders=sorted(range(len(vals)),key=lambda i:(-vals[i],i))
    receivers=sorted(range(len(vals)),key=lambda i:(vals[i],i))
    i=j=0
    remaining=radius/2
    eps=1e-12
    while remaining>eps and i<len(vals) and j<len(vals):
        donor=senders[i];receiver=receivers[j]
        if vals[donor] <= vals[receiver]+eps:break
        # Only export mass originally held at donor and only import mass
        # up to the receiver's remaining unit-probability capacity.
        donor_left=q[donor]
        receiver_left=1-q[receiver]
        delta=min(donor_left,receiver_left,remaining)
        if delta<=eps:
            if donor_left<=eps:i+=1
            if receiver_left<=eps:j+=1
            continue
        q[donor]-=delta;q[receiver]+=delta;remaining-=delta
        if q[donor]<=eps:i+=1
        if 1-q[receiver]<=eps:j+=1
    out=tuple(max(0.0,float(x)) for x in q)
    if abs(fsum(out)-1)>1e-9 or fsum(abs(x-y) for x,y in zip(out,p0))>radius+1e-9:
        raise AssertionError('Worst-case distribution violates the uncertainty set')
    return fsum(v*w for v,w in zip(vals,out)),out

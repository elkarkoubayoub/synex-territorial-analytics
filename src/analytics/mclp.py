"""Optimisation de couverture et contrôles indépendants des solutions."""

from time import perf_counter

import numpy as np
from scipy.optimize import Bounds,LinearConstraint,milp
from scipy.sparse import csr_matrix,hstack,identity,vstack


def optimiser(accessible, weights, baseline, provinces, p, budget, objectif, floor=None):
    accessible=np.asarray(accessible,bool)
    weights=np.asarray(weights,float)
    provinces=np.asarray(provinces)
    base=np.asarray(baseline,bool)
    candidates=accessible.shape[1]
    if not (0<=p<=budget and p<=candidates):
        raise ValueError("Nombre de sites incompatible avec le budget ou les candidats.")
    uncovered=(~base)&accessible.any(axis=1)
    mat=csr_matrix(accessible[uncovered].astype(float))
    ids=np.flatnonzero(uncovered)
    n=len(ids)
    block=identity(n,format='csr')
    main=hstack([-mat,block,np.zeros((n,1))])
    exact=np.r_[np.ones(candidates),np.zeros(n+1)]
    controls=[main,csr_matrix(exact),csr_matrix(exact)]
    upper=[*np.zeros(n),p,budget]
    lower=[*np.full(n,-np.inf),p,-np.inf]
    for province in sorted(set(provinces)):
        eligible=provinces==province
        denom=weights[eligible].sum()
        if denom<=0:
            continue
        covered_weight=weights[eligible&base].sum()
        y=np.where(eligible[ids],100*weights[ids]/denom,0)
        if objectif=="maximin":
            controls.append(csr_matrix(np.r_[np.zeros(candidates),-y,1]))
            upper.append(100*covered_weight/denom)
            lower.append(-np.inf)
        if floor is not None:
            controls.append(csr_matrix(np.r_[np.zeros(candidates),y,0]))
            lower.append(100*(float(floor)-covered_weight/denom))
            upper.append(np.inf)
    integrality=np.r_[np.ones(candidates+n),0]
    bound=Bounds(np.zeros(candidates+n+1),np.r_[np.ones(candidates+n),100.])
    gain=np.r_[np.zeros(candidates),-weights[ids],0]
    start=perf_counter()
    def solve(vector):
        limits=LinearConstraint(vstack(controls).tocsc(),lower,upper)
        result=milp(vector,integrality=integrality,bounds=bound,constraints=limits,
                    options={"mip_rel_gap":1e-10,"time_limit":18.})
        if not result.success and result.status!=2 and (result.status!=1 or result.x is None):
            result=milp(vector,integrality=integrality,bounds=bound,constraints=limits,
                        options={"mip_rel_gap":1e-10,"time_limit":25.,"presolve":False})
        return result
    fair_gap=0.0
    fair_status="optimal"
    if objectif=="maximin":
        fair=solve(np.r_[np.zeros(candidates+n),-1])
        if not fair.success and (fair.status!=1 or fair.x is None):
            raise ValueError(f"Maximin : {fair.message}")
        fair_gap=float(fair.mip_gap or 0)
        fair_status="optimal" if fair.success else "incumbent à la limite de temps"
        mark=np.zeros(candidates+n+1)
        mark[-1]=1
        controls.append(csr_matrix(mark))
        lower.append(fair.x[-1]-1e-6)
        upper.append(np.inf)
    model=solve(gain)
    if not model.success and (model.status!=1 or model.x is None):
        raise ValueError(f"MCLP : {model.message}")
    chosen=np.flatnonzero(model.x[:candidates]>.5)
    covered=base|np.any(accessible[:,chosen],axis=1)
    actual_net=int(weights[covered&~base].sum())
    if len(chosen)!=p or abs(actual_net+float(model.fun))>=.5:
        raise ValueError(f"{objectif}, p={p}, sites={chosen}, gain recomputé={actual_net}, objectif={-model.fun}, gap={model.mip_gap}")
    rates=[float(weights[covered&(provinces==province)].sum()/weights[provinces==province].sum())
           for province in sorted(set(provinces)) if weights[provinces==province].sum()>0]
    if objectif=="maximin":
        assert min(rates)>=fair.x[-1]/100-1e-7
    if floor is not None:
        assert min(rates)>=floor-1e-7
    return dict(selected=chosen,covered=covered,actual_net=actual_net,solver_gain=int(round(-model.fun)),
                gap=max(float(model.mip_gap or 0),fair_gap),gap_gain=float(model.mip_gap or 0),gap_equite=fair_gap,minimum=min(rates),maximum=max(rates),runtime=perf_counter()-start,
                status=f"équité : {fair_status} · gain : {model.message}")


def certifier_maximin(accessible,weights,baseline,provinces,p,max_combinations=2_000_000):
    """Certifier le maximin par énumération après élimination des sites dominés.

    Avec des poids non négatifs, absorber l'ensemble d'un site ne dégrade aucun
    taux provincial. Si le site remplaçant est déjà sélectionné, un autre site
    peut remplir le budget sans réduire la couverture.
    """
    from itertools import combinations,islice
    from math import comb

    a=np.asarray(accessible,bool)
    weights=np.asarray(weights,int)
    base=np.asarray(baseline,bool)
    provinces=np.asarray(provinces)
    cols={}
    for j,column in enumerate(a.T):
        mask=frozenset(np.flatnonzero(column&~base))
        cols.setdefault(mask,j)
    useful=[index for mask,index in cols.items() if not any(mask<other for other in cols)]
    if len(useful)<p:
        useful.extend(i for i in range(a.shape[1]) if i not in useful)
        useful=useful[:p]
    count=comb(len(useful),p)
    if count>max_combinations:
        return None
    start=perf_counter()
    names=sorted(set(provinces))
    denom=np.array([weights[provinces==province].sum() for province in names])
    old=np.array([weights[(provinces==province)&base].sum() for province in names])
    chunks=[]; lookup=[]; offsets=[]; cursor=0
    bit=np.unpackbits(np.arange(256,dtype="uint8")[:,None],axis=1)
    for province in names:
        rows=(provinces==province)&~base
        packed=np.packbits(a[rows][:,useful].T,axis=1)
        ws=weights[rows]
        width=packed.shape[1]
        lut=np.pad(ws,(0,width*8-len(ws))).reshape(width,8) @ bit.T
        chunks.append(packed)
        offsets.append(cursor)
        lookup.append(lut)
        cursor+=width
    masks=np.concatenate(chunks,axis=1)
    lookup=np.concatenate(lookup,axis=0)
    combinations_iter=combinations(range(len(useful)),p)
    best=None
    remaining=[packed.shape[1] for packed in chunks]
    while batch:=list(islice(combinations_iter,2048)):
        idx=np.array(batch)
        covered=np.bitwise_or.reduce(masks[idx],axis=1)
        byte_gain=lookup[np.arange(cursor),covered]
        gain=np.column_stack([byte_gain[:,offset:offset+size].sum(axis=1) for offset,size in zip(offsets,remaining)])
        fairness=((gain+old)/denom).min(axis=1)
        totals=gain.sum(axis=1)
        choice=np.lexsort((totals,fairness))[-1]
        proposed=(float(fairness[choice]),int(totals[choice]))
        if best is None or proposed>best:
            best=proposed
            chosen=np.asarray(useful)[idx[choice]]
    covered=base|np.any(a[:,chosen],axis=1)
    actual=int(weights[covered&~base].sum())
    assert best[1]==actual and len(chosen)==p
    rates=[weights[covered&(provinces==pn)].sum()/d for pn,d in zip(names,denom)]
    return dict(selected=chosen,covered=covered,actual_net=actual,solver_gain=actual,gap=0.,gap_gain=0.,gap_equite=0.,
                minimum=float(min(rates)),maximum=float(max(rates)),runtime=perf_counter()-start,
                status=f"Maximin certifié par énumération exhaustive après dominance : {count} combinaisons")

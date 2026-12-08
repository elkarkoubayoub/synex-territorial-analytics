"""Sélection et stabilité d'une typologie communale standardisée."""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


def fit_typologie(data, n_init, seed):
    scaler=StandardScaler().fit(data)
    transformed=scaler.transform(data)
    measures=[]
    models={}
    with threadpool_limits(limits=1):
        for k in range(2,min(10,len(data)-1)+1):
            model=KMeans(n_clusters=k,n_init=n_init,random_state=seed).fit(transformed)
            labels=model.labels_
            sizes=np.bincount(labels,minlength=k)
            if len(set(labels))<2:
                continue
            models[k]=model
            measures.append(dict(k=k,inertie=float(model.inertia_),silhouette=float(silhouette_score(transformed,labels)),
                                 davies_bouldin=float(davies_bouldin_score(transformed,labels)),
                                 calinski_harabasz=float(calinski_harabasz_score(transformed,labels)),
                                 min_classe=int(sizes.min())))
    metrics=pd.DataFrame(measures)
    improvement=(-metrics.inertie.diff()/metrics.inertie.shift()).fillna(1)
    admissible=metrics[metrics.min_classe.ge(3)].copy()
    if admissible.empty:
        raise ValueError("Aucun k avec au moins trois communes par classe.")
    score=admissible.silhouette.rank(ascending=False,method="min")
    score+=admissible.davies_bouldin.rank(method="min")+.5*admissible.calinski_harabasz.rank(ascending=False,method="min")
    elbow=int(metrics.loc[improvement.lt(.15),"k"].min()) if improvement.lt(.15).any() else int(metrics.k.max())
    score+=.5*(admissible.k-elbow).abs()
    best=int(admissible.loc[score.idxmin(),"k"])
    return best,scaler,models[best],metrics,models


def stabilite(matrix, labels, k, n_init, seed, n=30):
    result=[]
    rng=np.random.default_rng(seed)
    with threadpool_limits(limits=1):
        for i in range(n):
            random=seed+i+1
            alternate=KMeans(n_clusters=k,n_init=n_init,random_state=random).fit_predict(matrix)
            sample=rng.choice(len(matrix),size=int(.8*len(matrix)),replace=True)
            model=KMeans(n_clusters=k,n_init=n_init,random_state=random).fit(matrix[sample])
            result.append((random,adjusted_rand_score(labels,alternate),adjusted_rand_score(labels,model.predict(matrix))))
    return pd.DataFrame(result,columns=["graine","ari_graine","ari_bootstrap_80pct"])


def vif(data):
    arr=np.asarray(data,float)
    result=[]
    for j in range(arr.shape[1]):
        y=arr[:,j]
        x=np.delete(arr,j,axis=1)
        x=np.column_stack([np.ones(len(x)),x])
        coeff=np.linalg.lstsq(x,y,rcond=None)[0]
        total=np.square(y-y.mean()).sum()
        residual=np.square(y-x@coeff).sum()
        result.append(float(total/residual) if residual>1e-12 else np.nan)
    return pd.Series(result,index=data.columns,name="VIF")

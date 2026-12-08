import numpy as np

def calculer_indicateurs(df, seuil=30):
    assert not df.code_douar.duplicated().any()
    v = df[df.statut_trajet.eq('CALCULE')]
    p = df.population.sum(); c = v.population.sum()
    e = v.loc[v.minutes_reseau > seuil,'population'].sum()
    return dict(population_totale=p,population_couverte=c,population_eloignee=e,
        population_indeterminee=p-c, temps_moyen=(v.minutes_reseau*v.population).sum()/c if c else np.nan,
        taux_eloignement=100*e/c if c else np.nan,couverture=100*c/p if p else np.nan,
        douars_calcules=len(v),douars_total=len(df),part_individuelle=100*v.loc[v['mode'].eq('DOUAR'),'population'].sum()/c if c else np.nan)

def format_valeur(v, unite=''):
    return f'{v:.1f} {unite}' if np.isfinite(v) else 'N/D'

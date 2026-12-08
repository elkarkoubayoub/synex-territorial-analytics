from pathlib import Path
import pandas as pd
import numpy as np
import streamlit as st
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / 'fiable_20261203'
SERVICES = {'Primaire':'primaire','Collège':'college','Lycée':'lycee','Hôpitaux et cliniques OSM':'sante','Cliniques OSM':'clinique_osm'}
@st.cache_data
def load_data():
    t = pd.read_csv(DATA_DIR / 'trajets_hybrides_fiable.csv', dtype={'code_douar':str,'code_commune':str})
    t = t.rename(columns={'province':'province_origine'})
    t['minutes_reseau'] = pd.to_numeric(t['minutes_reseau'], errors='coerce')
    t['population'] = pd.to_numeric(t['population'], errors='raise')
    assert not t.duplicated(['code_douar','service']).any()
    assert t.population.notna().all() and (t.population >= 0).all()
    t['statut_trajet'] = np.where(t['mode'].isin(['DOUAR','COMMUNE']) & np.isfinite(t.minutes_reseau) & (t.minutes_reseau >= 0),'CALCULE','NON_CALCULE')
    d = t[t.service == 'primaire'].copy()
    d['province'] = d['province_origine']
    return {'douars':d,'trajets':t}

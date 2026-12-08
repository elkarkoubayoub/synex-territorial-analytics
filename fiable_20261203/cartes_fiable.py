"""Cartes HTML autonomes de l'accessibilité calculée."""
from html import escape
import json

import numpy as np
from shapely import get_parts


def map_html(path, title, routes, destinations, boundaries, labels, projection):
    left, bottom, right, top = boundaries.total_bounds
    width, height = right-left+10000, top-bottom+10000
    shapes = []
    for geometry in boundaries.geometry.simplify(80, preserve_topology=True):
        for part in get_parts(geometry):
            rings = [part.exterior, *part.interiors]
            svg_path = " ".join("M "+" L ".join(f"{x-left+5000:.0f},{top-y+5000:.0f}" for x,y in ring.coords)+" Z"
                                for ring in rings)
            shapes.append(f'<path d="{svg_path}" fill-rule="evenodd"/>')
    markers = []
    individual = routes[routes["mode"].eq("DOUAR")]
    for row in individual.itertuples(index=False):
        markers.append(dict(k=row.code_douar,s=row.service,m=row.mode,p=row.province,
                            x=row.longitude_origine,y=row.latitude_origine,n=row.douar_ar,
                            d=f"{row.minutes_reseau:.2f} min · {row.distance_reseau_km:.2f} km · {row.nom_etab} · {row.source_origine} · {row.source_temps}",c=1))
    communes = routes[routes["mode"].eq("COMMUNE")]
    for (code,service), group in communes.groupby(["code_commune","service"],sort=True):
        row = next(group.itertuples(index=False))
        if len(group[["longitude_origine","latitude_origine","noeud_origine","id_etab","minutes_reseau","distance_reseau_km"]].drop_duplicates()) != 1:
            raise ValueError(f"Trajets communaux discordants pour {code}/{service}")
        markers.append(dict(k=code,s=service,m=row.mode,p=row.province,x=row.longitude_origine,y=row.latitude_origine,
                            n=row.commune_ar,d=f"{len(group)} douars · {row.minutes_reseau:.2f} min · {row.distance_reseau_km:.2f} km · {row.nom_etab} · {row.source_origine}",c=len(group)))
    for row in destinations.itertuples(index=False):
        markers.append(dict(k=row.id_etab,s=row.service,m="ETABLISSEMENT",p=row.province_etab,x=row.longitude_etab,
                            y=row.latitude_etab,n=row.nom_etab,d=f"{row.categorie_etab} · {row.source_destination}",c=0))
    coords = np.asarray([(p["x"],p["y"]) for p in markers])
    if len(coords):
        x,y = projection.transform(coords[:,0],coords[:,1])
        for point,east,north in zip(markers,x,y):
            point.update(x=round(east-left+5000),y=round(top-north+5000))
    payload = json.dumps(markers,ensure_ascii=False,allow_nan=False).replace("<","\\u003c")
    options = "".join(f'<option value="{escape(k)}">{escape(v)}</option>' for k,v in labels.items())
    provinces = "".join(f'<option>{escape(x)}</option>' for x in sorted(routes.province.unique()))
    template = """<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<style>
body{margin:1rem auto;padding:0 1rem;max-width:1240px;font:16px system-ui;color:#173247;background:#f6f9fb}
h1{margin-bottom:.5rem}select,button{font:inherit;margin:.25rem;padding:.4rem}#controls{margin:.6rem 0}
svg{width:100%;height:68vh;background:#eaf2f6;border:1px solid #ccdbe0;touch-action:none}
path{fill:#f8f3e7;stroke:#78919a;stroke-width:720} circle{cursor:pointer;stroke:#fff;stroke-width:230}
#detail{background:white;padding:.6rem;min-height:1.6em}circle:focus{stroke:#182638;outline:none}
</style><h1>{{TITLE}}</h1>
<div id="controls"><label>Service <select id="service">{{SERVICES}}</select></label>
<label>Province <select id="province"><option value="">Toutes</option>{{PROVINCES}}</select></label>
<label>Origine ou point <select id="mode"><option value="">Tous</option><option value="DOUAR">Douar</option><option value="COMMUNE">Commune</option><option value="ETABLISSEMENT">Établissement</option></select></label>
<button id="plus" aria-label="Agrandir">+</button><button id="moins" aria-label="Réduire">−</button><button id="reset">Vue régionale</button></div>
<p>Douar en bleu · Commune en orange · Établissement en vert. Sélectionnez un point. Les cas sans trajet figurent dans le CSV.</p>
<div id="detail" aria-live="polite"></div>
<svg id="map" viewBox="0 0 {{WIDTH}} {{HEIGHT}}" aria-label="Carte régionale des origines et destinations">
{{SHAPES}}<g id="markers"></g></svg>
<p>© OpenStreetMap contributors, ODbL. Temps et distances estimés sur le réseau routier.</p>
<script type="application/json" id="data">{{DATA}}</script>
<script>
const get=id=>document.getElementById(id), map=get('map');
const data=JSON.parse(get('data').textContent);
const paint={DOUAR:'#1769a9',COMMUNE:'#b5580f',ETABLISSEMENT:'#20835c'};
const radius={DOUAR:780,COMMUNE:1350,ETABLISSEMENT:520};
const initial=[0,0,{{WIDTH}},{{HEIGHT}}];let view=[...initial], drag;
function render(){
 const shown=data.filter(p=>p.s===get('service').value && (!get('province').value||p.p===get('province').value) && (!get('mode').value||p.m===get('mode').value));
 const layer=get('markers');layer.replaceChildren();
 get('detail').textContent=shown.length+' point(s) affiché(s).';
 for(const p of shown){
  const dot=document.createElementNS(map.namespaceURI,'circle');
  for(const [k,v] of Object.entries({cx:p.x,cy:p.y,r:radius[p.m]*view[2]/initial[2],fill:paint[p.m],tabindex:0,'aria-label':p.n}))dot.setAttribute(k,v);
  const show=()=>get('detail').textContent=p.n+' · '+p.p+' · '+p.d;
  dot.addEventListener('click',show);dot.addEventListener('keydown',e=>{if(e.key==='Enter')show();});layer.append(dot);
 }
}
const apply=()=>{map.setAttribute('viewBox',view.join(' '));render();};
function zoom(f){view=[view[0]+view[2]*(1-f)/2,view[1]+view[3]*(1-f)/2,view[2]*f,view[3]*f];apply();}
for(const filter of ['service','province','mode'])get(filter).addEventListener('change',render);
get('plus').onclick=()=>zoom(.65);get('moins').onclick=()=>zoom(1/.65);get('reset').onclick=()=>{view=[...initial];apply();};
map.addEventListener('pointerdown',e=>{if(e.target.tagName!=='circle'){drag=[e.clientX,e.clientY];map.setPointerCapture(e.pointerId);}});
map.addEventListener('pointermove',e=>{if(!drag)return;const scale=map.getScreenCTM().a;view[0]-=(e.clientX-drag[0])/scale;view[1]-=(e.clientY-drag[1])/scale;drag=[e.clientX,e.clientY];map.setAttribute('viewBox',view.join(' '));});
for(const e of ['pointerup','pointercancel'])map.addEventListener(e,()=>drag=null);
render();
</script></html>"""
    replacements = dict(TITLE=escape(title),SERVICES=options,PROVINCES=provinces,WIDTH=str(round(width)),
                        HEIGHT=str(round(height)),SHAPES="".join(shapes),DATA=payload)
    for key,value in replacements.items():
        template = template.replace("{{"+key+"}}",value)
    path.write_text(template,encoding="utf-8")
    return markers

"""Paso 08. Contraste de hipótesis.

  H.E.1 (precisión):   McNemar C2 frente a C1 sobre el acierto por incidente (n = 300). Estadístico asintótico
                       sin corrección de continuidad; si b + c < 25, versión mid-p (Fagerland et al., 2013).
                       Tamaño del efecto: razón b/c y diferencia de F1 macro con IC 95 % por bootstrap pareado.
  H.E.2 (eficiencia):  Wilcoxon de rangos con signo sobre d = t(C2) - t(C0) en los 40 incidentes de C0;
                       tamaño del efecto: correlación biserial de rangos r = (W+ - W-) / (W+ + W-).
                       Secundaria (descriptiva): C2 frente a C1 en los 300 incidentes.
  H.E.3 (trazabilidad): McNemar C2 frente a C1 sobre la decisión trazable (criterios 1 a 3). Secundaria:
                       criterios 1 a 4 en los incidentes auditados.
  Corrección de Holm sobre los tres valores p principales. Todas las pruebas son bilaterales; la dirección del
  efecto se decide con el signo de b - c o de la mediana de las diferencias.
  Sensibilidad: por corrida individual, sin incidentes escalados y con bootstrap por conglomerados (organización).
  Confiabilidad: kappa de Cohen entre analistas (C0) y entre revisores (auditoría).
"""
import numpy as np
import pandas as pd
from scipy.stats import binom, chi2, wilcoxon
from sklearn.metrics import cohen_kappa_score, f1_score
from statsmodels.stats.multitest import multipletests

from comunes import Bitacora, cargar_config, guardar_json, leer_json, ruta

CLASES = ['TruePositive', 'BenignPositive', 'FalsePositive']


def mcnemar(a2, a1):
    """a2, a1: aciertos (0/1) pareados de C2 y C1. b = solo C2 acierta; c = solo C1 acierta."""
    a2, a1 = np.asarray(a2), np.asarray(a1)
    b, c = int(((a2 == 1) & (a1 == 0)).sum()), int(((a2 == 0) & (a1 == 1)).sum())
    n = b + c
    if n == 0:
        return {'b': b, 'c': c, 'estadistico': 0.0, 'p': 1.0, 'metodo': 'sin pares discordantes', 'razon_bc': None}
    if n < 25:
        k = min(b, c)
        p = min(1.0, 2 * (binom.cdf(k, n, 0.5) - 0.5 * binom.pmf(k, n, 0.5)))
        est, met = None, 'mid-p'
    else:
        est = (b - c) ** 2 / n
        p, met = float(chi2.sf(est, 1)), 'asintótico sin corrección'
    return {'b': b, 'c': c, 'estadistico': est, 'p': p, 'metodo': met, 'razon_bc': round(b / c, 3) if c else None}


def wilcoxon_rb(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    valid = ~np.isnan(x) & ~np.isnan(y)
    x, y = x[valid], y[valid]
    d = x - y
    d = d[d != 0]
    from scipy.stats import rankdata
    r = rankdata(np.abs(d))
    wp, wm = r[d > 0].sum(), r[d < 0].sum()
    res = wilcoxon(x, y, zero_method='wilcox')
    return {'n': len(d), 'W': float(res.statistic), 'p': float(res.pvalue), 'r_rb': round((wp - wm) / (wp + wm), 3),
            'mediana_dif_s': float(np.median(x - y))}


def boot_dif(df2, df1, fun, B, seed, grupos=None):
    rng = np.random.default_rng(seed)
    ids = df2.incidente.values
    out = []
    if grupos is None:
        for _ in range(B):
            s = rng.integers(0, len(ids), len(ids))
            out.append(fun(df2.iloc[s]) - fun(df1.iloc[s]))
    else:
        g = grupos.values
        uniq = np.unique(g)
        idx = {u: np.where(g == u)[0] for u in uniq}
        for _ in range(B):
            s = np.concatenate([idx[u] for u in rng.choice(uniq, len(uniq))])
            out.append(fun(df2.iloc[s]) - fun(df1.iloc[s]))
    return [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)]


f1m = lambda d: f1_score(d.clase_real, d.clase_asignada, labels=CLASES, average='macro', zero_division=0)
acc = lambda d: (d.clase_real == d.clase_asignada).mean()
td = lambda d: d.trazable.mean()


def main():
    cfg = cargar_config()
    e = cfg['estadistica']
    b = Bitacora('08_analisis_estadistico')
    agg = pd.read_csv(ruta('results', 'metricas', 'registro_incidente.csv'))
    reg = pd.read_csv(ruta('results', 'metricas', 'registro_observacion.csv'))
    mu = pd.read_csv(ruta('data', 'processed', 'muestra.csv'))
    org = dict(zip(mu.incidente, mu.OrgId))
    c1 = agg[agg.condicion == 'C1'].set_index('incidente')
    c2 = agg[agg.condicion == 'C2'].set_index('incidente')
    comunes = c1.index.intersection(c2.index)
    c1, c2 = c1.loc[comunes].reset_index(), c2.loc[comunes].reset_index()
    res = {}

    b.paso('H.E.1: McNemar sobre el acierto, C2 frente a C1', 'Respuesta binaria y pareada por incidente.')
    res['HE1'] = mcnemar(c2.acierto, c1.acierto)
    res['HE1'].update({'exactitud_C1': round(acc(c1), 4), 'exactitud_C2': round(acc(c2), 4),
                       'f1_C1': round(f1m(c1), 4), 'f1_C2': round(f1m(c2), 4),
                       'IC95_dif_exactitud': boot_dif(c2, c1, acc, e['bootstrap_b'], cfg['semilla']),
                       'IC95_dif_f1': boot_dif(c2, c1, f1m, e['bootstrap_b'], cfg['semilla'])})
    b.info(str(res['HE1']))

    b.paso('H.E.2: Wilcoxon sobre el tiempo, C2 frente a C0', 'Los tiempos son asimétricos; se comparan medianas de diferencias pareadas.')
    c0 = agg[agg.condicion == 'C0'].set_index('incidente')
    par = c0.index.intersection(c2.set_index('incidente').index)
    if len(par) >= 5:
        t2 = c2.set_index('incidente').loc[par].t_total_s
        t0 = c0.loc[par].t_total_s
        res['HE2'] = wilcoxon_rb(t2.values, t0.values)
        res['HE2'].update({'mediana_C0_min': round(t0.median() / 60, 3), 'mediana_C2_min': round(t2.median() / 60, 3)})
    else:
        res['HE2'] = {'p': None, 'nota': 'faltan datos de C0'}
    res['HE2_secundaria_C2_vs_C1'] = wilcoxon_rb(c2.t_total_s.values, c1.t_total_s.values)
    b.info(str(res['HE2']))
    b.info('Secundaria C2 frente a C1: ' + str(res['HE2_secundaria_C2_vs_C1']))

    b.paso('H.E.3: McNemar sobre la decisión trazable (criterios 1 a 3), C2 frente a C1', 'Proporción pareada.')
    res['HE3'] = mcnemar(c2.trazable, c1.trazable)
    res['HE3'].update({'TD_C1': round(td(c1), 4), 'TD_C2': round(td(c2), 4),
                       'IC95_dif_TD': boot_dif(c2, c1, td, e['bootstrap_b'], cfg['semilla'])})
    if 'trazable_aud' in agg.columns:
        a1, a2 = c1.dropna(subset=['trazable_aud']), c2.dropna(subset=['trazable_aud'])
        com = set(a1.incidente) & set(a2.incidente)
        if com:
            a1, a2 = a1[a1.incidente.isin(com)].sort_values('incidente'), a2[a2.incidente.isin(com)].sort_values('incidente')
            res['HE3_secundaria_auditoria'] = mcnemar(a2.trazable_aud, a1.trazable_aud)
    b.info(str(res['HE3']))

    b.paso('Corrección de Holm', 'Controla el error de tipo I al contrastar tres hipótesis.')
    ps = [res['HE1']['p'], res['HE2'].get('p'), res['HE3']['p']]
    validos = [p for p in ps if p is not None]
    aj = multipletests(validos, alpha=e['alfa'], method='holm')[1] if validos else []
    it = iter(aj)
    for h, p in zip(('HE1', 'HE2', 'HE3'), ps):
        res[h]['p_holm'] = round(float(next(it)), 6) if p is not None else None
    dec = {}
    dec['HE1'] = (res['HE1']['p_holm'] is not None and res['HE1']['p_holm'] < e['alfa'] and res['HE1']['b'] > res['HE1']['c']
                  and res['HE1']['f1_C2'] > res['HE1']['f1_C1'])
    dec['HE2'] = res['HE2'].get('p_holm') is not None and res['HE2']['p_holm'] < e['alfa'] and res['HE2']['mediana_dif_s'] < 0
    dec['HE3'] = res['HE3']['p_holm'] is not None and res['HE3']['p_holm'] < e['alfa'] and res['HE3']['b'] > res['HE3']['c']
    k = sum(dec.values())
    dec['HG'] = 'se acepta' if k == 3 else ('se acepta parcialmente' if k else 'no se acepta')
    res['decisiones'] = dec
    b.info(str(dec))

    b.paso('Análisis de sensibilidad', 'Las conclusiones no deben depender de una corrida, de los escalados ni de la agrupación por organización.')
    sens = []
    for s, d in reg[reg.condicion != 'C0'].groupby('corrida'):
        p1 = d[d.condicion == 'C1'].set_index('incidente').acierto
        p2 = d[d.condicion == 'C2'].set_index('incidente').acierto
        ii = p1.index.intersection(p2.index)
        m = mcnemar(p2.loc[ii], p1.loc[ii])
        sens.append({'analisis': f'H.E.1, corrida {s}', 'b': m['b'], 'c': m['c'], 'p': m['p']})
        q1 = d[d.condicion == 'C1'].set_index('incidente').trazable.loc[ii]
        q2 = d[d.condicion == 'C2'].set_index('incidente').trazable.loc[ii]
        m = mcnemar(q2, q1)
        sens.append({'analisis': f'H.E.3, corrida {s}', 'b': m['b'], 'c': m['c'], 'p': m['p']})
    ne = (c1.escalado == 0) & (c2.escalado == 0)
    m = mcnemar(c2[ne].acierto, c1[ne].acierto)
    sens.append({'analisis': 'sin incidentes escalados', 'b': m['b'], 'c': m['c'], 'p': m['p']})
    sens.append({'analisis': 'IC95 dif. exactitud, bootstrap por organización',
                 'ic': boot_dif(c2, c1, acc, e['bootstrap_b'], cfg['semilla'], grupos=c2.incidente.map(org))})
    sens.append({'analisis': 'IC95 dif. TD, bootstrap por organización',
                 'ic': boot_dif(c2, c1, td, e['bootstrap_b'], cfg['semilla'], grupos=c2.incidente.map(org))})
    if 'trazable_antes_correccion' in c2.columns:
        m = mcnemar(c2.trazable_antes_correccion, c1.trazable)
        sens.append({'analisis': 'H.E.3 con C2 antes de la corrección de trazabilidad', 'b': m['b'], 'c': m['c'], 'p': m['p']})
    res['sensibilidad'] = sens

    b.paso('Confiabilidad: kappa de Cohen', 'Acuerdo entre analistas (C0) y entre revisores (auditoría).')
    man = reg[reg.condicion == 'C0']
    dobles = man.groupby('incidente').filter(lambda g: g.analista.nunique() == 2)
    if len(dobles):
        pv = dobles.pivot_table(index='incidente', columns='analista', values='clase_asignada', aggfunc='first')
        res['kappa_analistas'] = round(cohen_kappa_score(pv['A'], pv['B']), 3)
    ra = ruta('results', 'auditoria', 'resumen_auditoria.json')
    if ra.exists():
        res['kappa_revisores'] = leer_json(ra).get('kappa_revisores')
    guardar_json(res, ruta('results', 'estadistica', 'contrastes.json'))
    with open(ruta('results', 'estadistica', 'decision_hipotesis.md'), 'w', encoding='utf-8') as f:
        f.write('# Decisión sobre las hipótesis\n\n')
        for h in ('HE1', 'HE2', 'HE3'):
            f.write(f"- **{h}**: p = {res[h].get('p')}, p Holm = {res[h].get('p_holm')}, "
                    f"{'se acepta' if dec[h] else 'no se acepta'}. Detalle: {res[h]}\n")
        f.write(f"- **Hipótesis general**: {dec['HG']}\n")
    b.fin()


if __name__ == '__main__':
    main()

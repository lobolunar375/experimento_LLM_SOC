"""Paso 07. Cálculo de indicadores y llenado del registro de observación estructurada.

Entradas: results/corridas/corridas_evaluacion.jsonl (C1 y C2), results/corridas/corridas_manual.jsonl (C0),
          results/auditoria/auditoria_trazabilidad.csv (criterio 4, si ya existe), data/processed/muestra.csv.
Salidas:
  results/metricas/registro_observacion.csv  una fila por incidente, condición y corrida (instrumento)
  results/metricas/registro_incidente.csv    una fila por incidente y condición (moda o mayoría de corridas)
  results/metricas/indicadores_vd.csv         PC, F1 macro, TOA, ET, TH y TD por condición
  results/metricas/indicadores_vi.csv         SV, EV, AC, TR, RI, TK y complementarios por condición
  results/metricas/por_corrida.csv            indicadores por corrida (variabilidad entre corridas)
  results/auditoria/plantilla_auditoria.csv   decisiones normalizadas y mezcladas para la auditoría ciega

Reglas de agregación entre corridas (C1 y C2, R = 3): la clase del incidente es la moda (empate: mayor
confianza media; una corrida no procesada cuenta como la clase de error 'NP'); los indicadores binarios se
asignan por mayoría (al menos 2 de 3); el tiempo, los tokens y las llamadas son la mediana.
"""
import json
import re
from collections import Counter

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_recall_fscore_support, roc_auc_score

from comunes import RAIZ, Bitacora, cargar_config, guardar_json, ruta

LARGO = {'TP': 'TruePositive', 'BP': 'BenignPositive', 'FP': 'FalsePositive'}
CLASES = ['TruePositive', 'BenignPositive', 'FalsePositive']
NOMBRES = {'TP': r'TP|verdadero positivo|true positive', 'BP': r'BP|positivo benigno|benign positive',
           'FP': r'FP|falso positivo|false positive'}


def ids_validos(inc):
    exp = json.loads((RAIZ / 'data' / 'processed' / 'expedientes' / f'{inc}.json').read_text(encoding='utf-8'))
    ids = set()
    for a in exp['alertas']:
        ids.add(a['id'])
        ids.update(e['id'] for e in a['evidencias'])
    ids.update(t['tecnica'] for t in exp['herramientas']['mitre'])
    return ids


def leer(arch):
    return [json.loads(l) for l in arch.read_text(encoding='utf-8').splitlines()] if arch.exists() else []


def fila_registro(r, real, validos):
    np_ = bool(r.get('no_procesado'))
    clase = LARGO.get(r.get('clase')) if not np_ else 'NP'
    just = r.get('justificacion') or ''
    ev = r.get('evidencias') or []
    inval = [e for e in ev if e not in validos]
    nombra = bool(re.search(r'\b(' + NOMBRES[r['clase']] + r')\b', just, re.I)) if r.get('clase') in NOMBRES else False
    c1 = int(len(just.split()) >= 20 and nombra) if not np_ else 0
    ev0 = r.get('evidencias_antes_correccion', ev) or []
    inval0 = [e for e in ev0 if e not in validos]
    c2 = int(len(ev) >= 1) if not np_ else 0
    c3 = int(len(ev) >= 1 and not inval) if not np_ else 0
    pr = r.get('prioridad')
    return {'incidente': r['incidente'], 'condicion': r['condicion'], 'corrida': r.get('semilla', 1),
            'analista': r.get('analista'), 'uso': r.get('uso', 'principal'), 'clase_real': real, 'clase_asignada': clase,
            'acierto': int(clase == real), 'omision_amenaza': int(real == 'TruePositive' and clase != 'TruePositive'),
            'confianza': r.get('confianza'), 'prioridad': pr,
            'puntaje_prioridad': {'P1': 4, 'P2': 3, 'P3': 2, 'P4': 1}.get(pr), 'escalado': int(bool(r.get('escalado'))),
            't_total_s': r.get('t_total_s'), **{f't_{k}_s': v for k, v in (r.get('t_agentes') or {}).items()},
            'llamadas': r.get('llamadas'), 'tokens_in': r.get('tokens_in'), 'tokens_out': r.get('tokens_out'),
            'reintentos': r.get('reintentos'), 'salidas_validas': r.get('salidas_validas'),
            'salidas_invalidas': r.get('salidas_invalidas'), 'no_procesado': int(np_), 'correccion': int(bool(r.get('correccion'))),
            'crit1': c1, 'crit2': c2, 'crit3': c3, 'trazable': c1 * c2 * c3,
            'trazable_antes_correccion': c1 * c2 * int(len(ev0) >= 1 and not inval0) if not np_ else 0,
            'ev_citadas': len(ev), 'ev_no_verificables': len(inval), 'version_config': r.get('version_config'),
            'modelo': r.get('modelo'), 'fecha': r.get('fecha')}


def moda_clase(g):
    cnt = Counter(g.clase_asignada)
    mx = max(cnt.values())
    emp = [c for c, k in cnt.items() if k == mx]
    if len(emp) == 1:
        return emp[0]
    conf = g[g.clase_asignada.isin(emp)].groupby('clase_asignada').confianza.mean()
    return conf.idxmax()


def agregar(reg):
    filas = []
    for (inc, cond), g in reg.groupby(['incidente', 'condicion']):
        clase = moda_clase(g)
        R = len(g)
        may = lambda c: int(g[c].sum() * 2 > R) if R > 1 else int(g[c].iloc[0])
        filas.append({'incidente': inc, 'condicion': cond, 'corridas': R, 'clase_real': g.clase_real.iloc[0],
                      'clase_asignada': clase, 'acierto': int(clase == g.clase_real.iloc[0]),
                      'omision_amenaza': int(g.clase_real.iloc[0] == 'TruePositive' and clase != 'TruePositive'),
                      'acuerdo_corridas': int(g.clase_asignada.nunique() == 1),
                      'confianza': g.confianza.mean(), 'puntaje_prioridad': g.puntaje_prioridad.median(),
                      'escalado': may('escalado'), 't_total_s': g.t_total_s.median(),
                      'llamadas': g.llamadas.median(), 'tokens': (g.tokens_in + g.tokens_out).median(),
                      'reintentos': g.reintentos.median(), 'no_procesado': may('no_procesado'),
                      'crit1': may('crit1'), 'crit2': may('crit2'), 'crit3': may('crit3'), 'trazable': may('trazable'),
                      'trazable_antes_correccion': may('trazable_antes_correccion'),
                      'ev_citadas': g.ev_citadas.median(), 'ev_no_verificables': g.ev_no_verificables.median()})
    return pd.DataFrame(filas)


def indicadores_vd(d):
    y, p = d.clase_real, d.clase_asignada
    pr, rc, f1, _ = precision_recall_fscore_support(y, p, labels=CLASES, zero_division=0)
    t = d.t_total_s.dropna()
    return {'n': len(d), 'PC_%': round(100 * (y == p).mean(), 2),
            'F1_macro_%': round(100 * f1_score(y, p, labels=CLASES, average='macro', zero_division=0), 2),
            **{f'P_{c[:2]}': round(pr[i], 3) for i, c in enumerate(CLASES)},
            **{f'R_{c[:2]}': round(rc[i], 3) for i, c in enumerate(CLASES)},
            **{f'F1_{c[:2]}': round(f1[i], 3) for i, c in enumerate(CLASES)},
            'TOA_%': round(100 * d[d.clase_real == 'TruePositive'].omision_amenaza.mean(), 2) if (d.clase_real == 'TruePositive').any() else None,
            'ET_media_min': round(t.mean() / 60, 3), 'ET_mediana_min': round(t.median() / 60, 3),
            'ET_de_min': round(t.std() / 60, 3), 'TH_inc_h': round(3600 * len(t) / t.sum(), 1) if t.sum() else None,
            'TD_%': round(100 * d.trazable.mean(), 2),
            'TD_antes_correccion_%': round(100 * d.trazable_antes_correccion.mean(), 2), 'crit1_%': round(100 * d.crit1.mean(), 2),
            'crit2_%': round(100 * d.crit2.mean(), 2), 'crit3_%': round(100 * d.crit3.mean(), 2)}


def main():
    cfg = cargar_config()
    b = Bitacora('07_calcular_metricas')
    mu = pd.read_csv(ruta('data', 'processed', 'muestra.csv'))
    real = dict(zip(mu.incidente, mu.IncidentGrade))
    crudos = leer(ruta('results', 'corridas', 'corridas_evaluacion.jsonl')) + leer(ruta('results', 'corridas', 'corridas_manual.jsonl'))
    if not crudos:
        b.info('No hay corridas todavía. Ejecute 05_triaje_llm.py y 06_triaje_manual.py.')
        return
    b.paso('Construir el registro de observación (una fila por incidente, condición y corrida)',
           'Es el instrumento de recolección; todos los indicadores se calculan a partir de él.')
    cache = {}
    filas = []
    for r in crudos:
        inc = r['incidente']
        cache.setdefault(inc, ids_validos(inc))
        filas.append(fila_registro(r, real[inc], cache[inc]))
    reg = pd.DataFrame(filas)
    reg.to_csv(ruta('results', 'metricas', 'registro_observacion.csv'), index=False)
    b.info(f'Filas: {len(reg)}. Por condición: {reg.condicion.value_counts().to_dict()}')

    b.paso('Agregar las corridas por incidente', 'Moda para la clase y mayoría para los indicadores binarios.')
    principal = reg[(reg.condicion != 'C0') | (reg.uso == 'principal')]
    agg = agregar(principal)
    aud = ruta('results', 'auditoria', 'auditoria_trazabilidad.csv')
    if aud.exists():
        a = pd.read_csv(aud)
        a = a.dropna(subset=['crit4_consenso'])
        agg = agg.merge(a[['incidente', 'condicion', 'crit4_consenso']], on=['incidente', 'condicion'], how='left')
        # la auditoría revisa la primera corrida: los criterios 1 a 3 se toman de esa misma corrida
        r1 = principal[principal.corrida == principal.groupby('condicion').corrida.transform('min')]
        agg = agg.merge(r1[['incidente', 'condicion', 'trazable']].rename(columns={'trazable': 'trazable_corrida1'}),
                        on=['incidente', 'condicion'], how='left')
        agg['trazable_aud'] = np.where(agg.crit4_consenso.notna(), agg.trazable_corrida1 * agg.crit4_consenso, np.nan)
    agg.to_csv(ruta('results', 'metricas', 'registro_incidente.csv'), index=False)

    b.paso('Indicadores de la VD por condición', 'PC, F1 macro, TOA, ET, TH y TD, según la matriz de operacionalización.')
    c0_ids = set(mu[mu.submuestra_c0].incidente)
    filas = []
    for cond, d in agg.groupby('condicion'):
        filas.append({'condicion': cond, 'conjunto': 'evaluacion' if cond != 'C0' else 'submuestra C0', **indicadores_vd(d)})
        if cond != 'C0':
            filas.append({'condicion': cond, 'conjunto': 'mismos incidentes de C0', **indicadores_vd(d[d.incidente.isin(c0_ids)])})
    vd = pd.DataFrame(filas)
    b.tabla(vd[['condicion', 'conjunto', 'n', 'PC_%', 'F1_macro_%', 'TOA_%', 'ET_media_min', 'TH_inc_h', 'TD_%']])
    vd.to_csv(ruta('results', 'metricas', 'indicadores_vd.csv'), index=False)

    b.paso('Indicadores de la VI por condición automática', 'SV, EV, AC, TR, RI y TK, según la matriz de la VI.')
    filas = []
    for cond, d in reg[reg.condicion != 'C0'].groupby('condicion'):
        ag = agg[agg.condicion == cond]
        tp = ag.clase_real == 'TruePositive'
        auc = roc_auc_score(tp, ag.puntaje_prioridad) if tp.nunique() == 2 and ag.puntaje_prioridad.notna().all() else None
        filas.append({'condicion': cond,
                      'SV_%': round(100 * d.salidas_validas.sum() / (d.salidas_validas.sum() + d.salidas_invalidas.sum()), 2),
                      'EV_%': round(100 * (1 - d.ev_no_verificables.sum() / max(d.ev_citadas.sum(), 1)), 2),
                      'AC_%': round(100 * ag.acuerdo_corridas.mean(), 2),
                      'TR_s': round(d.t_total_s.mean(), 2), 'RI': round(d.reintentos.mean(), 3),
                      'TH_inc_h': round(3600 * len(d) / d.t_total_s.sum(), 1),
                      'TK': round((d.tokens_in + d.tokens_out).mean(), 0), 'llamadas': round(d.llamadas.mean(), 2),
                      'no_procesados_%': round(100 * d.no_procesado.mean(), 2), 'escalados_%': round(100 * ag.escalado.mean(), 2),
                      'correcciones_%': round(100 * d.correccion.mean(), 2), 'AUC_prioridad_TP': round(auc, 3) if auc else None})
    vi = pd.DataFrame(filas)
    if len(vi):
        b.tabla(vi)
    vi.to_csv(ruta('results', 'metricas', 'indicadores_vi.csv'), index=False)
    tcols = [c for c in reg.columns if c.startswith('t_') and c.endswith('_s') and c != 't_total_s']
    if tcols:
        reg[reg.condicion == 'C2'][tcols].mean().round(3).to_csv(ruta('results', 'metricas', 'tiempo_por_agente.csv'))

    b.paso('Indicadores por corrida', 'Muestra la variabilidad entre corridas del modelo.')
    pc = [{'condicion': c, 'corrida': s, **indicadores_vd(d)} for (c, s), d in reg[reg.condicion != 'C0'].groupby(['condicion', 'corrida'])]
    pd.DataFrame(pc).to_csv(ruta('results', 'metricas', 'por_corrida.csv'), index=False)

    b.paso('Preparar la plantilla de auditoría ciega del criterio 4',
           'Las decisiones se normalizan (clase, justificación, evidencias) y se mezclan para ocultar su condición.')
    aud_ids = set(mu[mu.auditoria].incidente)
    cand = []
    for r in crudos:
        if r.get('no_procesado'):
            continue
        if (r['condicion'] != 'C0' and r['incidente'] in aud_ids and r.get('semilla') == cfg['llm']['semillas'][0]) or \
           (r['condicion'] == 'C0' and r.get('uso') == 'principal'):
            cand.append({'incidente': r['incidente'], 'condicion': r['condicion'], 'clase': r['clase'],
                         'justificacion': r['justificacion'], 'evidencias': ', '.join(r['evidencias'])})
    if cand:
        pa = pd.DataFrame(cand).sample(frac=1, random_state=cfg['semilla']).reset_index(drop=True)
        pa.insert(0, 'decision', [f'DEC-{k + 1:03d}' for k in range(len(pa))])
        pa[['decision', 'incidente', 'condicion']].to_csv(ruta('results', 'auditoria', 'clave_auditoria_NO_ABRIR.csv'), index=False)
        vis = pa[['decision', 'incidente', 'clase', 'justificacion', 'evidencias']].copy()
        for c in ('explica_clase_A', 'sostiene_clase_A', 'explica_clase_B', 'sostiene_clase_B'):
            vis[c] = ''
        vis.to_csv(ruta('results', 'auditoria', 'plantilla_auditoria.csv'), index=False)
        b.info(f'Decisiones para auditar: {len(pa)}.')
    guardar_json({'vd': vd.to_dict(orient='records'), 'vi': vi.to_dict(orient='records')},
                 ruta('results', 'metricas', 'resumen_metricas.json'))
    b.fin()


if __name__ == '__main__':
    main()

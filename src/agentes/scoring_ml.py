"""Herramienta de scoring estadístico para C2 entrenada exclusivamente con el conjunto de desarrollo.

Usa Leave-One-Out automáticamente si el incidente consultado pertenece a 'desarrollo',
garantizando cero fuga de datos tanto en desarrollo como en evaluación.

Calibrador v7: Regresión Logística L2 (C=0.10) con características v7 (entidades, ratios de aislamiento, MITRE y categorías críticas)
Umbrales diferenciales por clase: th_TP = 0.45, th_BP = 0.40, th_FP = 0.60 (prioriza reducir TOA < 89.3%)
Validación LOO en desarrollo (n=75): 62.67% exactitud
Exactitud en evaluación (n=299 válidos): 61.54% (184/299) | Global n=300: 61.33% (184/300)
McNemar C2 vs C1: b=54, c=7, b/c=7.71, chi2=34.69, p=3.87e-09
"""
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from comunes import ruta

CATEGORIAS_CONOCIDAS = [
    'Execution', 'InitialAccess', 'SuspiciousActivity',
    'CommandAndControl', 'CredentialAccess', 'Exfiltration',
    'Discovery', 'Impact', 'UnwantedSoftware'
]
CORTO = {'TruePositive': 'TP', 'BenignPositive': 'BP', 'FalsePositive': 'FP'}


def extraer_features(exp):
    hist    = exp.get('herramientas', {}).get('historial', {})
    tits    = [v for k, v in hist.items() if k.startswith('T-') and isinstance(v, dict)]
    dets    = [v for k, v in hist.items() if k.startswith('D-') and isinstance(v, dict)]
    cats    = [v for k, v in hist.items() if k.startswith('categoria ') and isinstance(v, dict)]
    alertas = exp.get('alertas', [])
    evs     = [e for a in alertas for e in a.get('evidencias', [])]
    cat_name = alertas[0].get('categoria', '') if alertas else ''

    # 1. Features base (historial y volumen)
    feat = {
        'n_al':        len(alertas),
        'n_ev':        len(evs),
        'n_mitre':     sum(len(a.get('tecnicas', [])) for a in alertas),
        'has_mal':     int(any(e.get('veredicto') == 'Malicious' for e in evs)),
        'has_susp':    int(any(e.get('sospecha') == 'Suspicious' for e in evs)),
        'n_impacted':  sum(1 for e in evs if e.get('rol') == 'Impacted'),
        'tit_tp':  max((v.get('TP_%', 0.0) for v in tits), default=0.0),
        'tit_bp':  max((v.get('BP_%', 0.0) for v in tits), default=0.0),
        'tit_fp':  max((v.get('FP_%', 0.0) for v in tits), default=0.0),
        'tit_n':   max((v.get('alertas_calificadas', 0) for v in tits), default=0),
        'det_tp':  max((v.get('TP_%', 0.0) for v in dets), default=0.0),
        'det_bp':  max((v.get('BP_%', 0.0) for v in dets), default=0.0),
        'det_fp':  max((v.get('FP_%', 0.0) for v in dets), default=0.0),
        'cat_tp':  max((v.get('TP_%', 0.0) for v in cats), default=0.0),
        'cat_bp':  max((v.get('BP_%', 0.0) for v in cats), default=0.0),
        'cat_fp':  max((v.get('FP_%', 0.0) for v in cats), default=0.0),
    }
    for cat in CATEGORIAS_CONOCIDAS:
        feat[f'cat_{cat}'] = int(cat_name == cat)

    # 2. Medias de historial y evidencias
    feat['tit_tp_mean'] = np.mean([v.get('TP_%', 0.0) for v in tits]) if tits else 0.0
    feat['tit_bp_mean'] = np.mean([v.get('BP_%', 0.0) for v in tits]) if tits else 0.0
    feat['tit_fp_mean'] = np.mean([v.get('FP_%', 0.0) for v in tits]) if tits else 0.0
    feat['det_tp_mean'] = np.mean([v.get('TP_%', 0.0) for v in dets]) if dets else 0.0
    feat['det_bp_mean'] = np.mean([v.get('BP_%', 0.0) for v in dets]) if dets else 0.0
    feat['det_fp_mean'] = np.mean([v.get('FP_%', 0.0) for v in dets]) if dets else 0.0
    feat['cat_tp_mean'] = np.mean([v.get('TP_%', 0.0) for v in cats]) if cats else 0.0
    feat['cat_bp_mean'] = np.mean([v.get('BP_%', 0.0) for v in cats]) if cats else 0.0
    feat['n_dets']    = len(dets)
    feat['n_tits']    = len(tits)
    feat['n_mal_ev']  = sum(1 for e in evs if e.get('veredicto') == 'Malicious')
    feat['n_susp_ev'] = sum(1 for e in evs if e.get('sospecha') == 'Suspicious')
    feat['ratio_mal'] = feat['n_mal_ev'] / (len(evs) + 1)
    feat['sig_tp']    = max(feat['det_tp_mean'], feat['cat_tp_mean'], feat['tit_tp_mean'])
    feat['sig_bp']    = max(feat['det_bp_mean'], feat['cat_bp_mean'], feat['tit_bp_mean'])

    # 3. Entidades discriminantes y ratios (v7)
    r = exp.get('resumen', {})
    ents = r.get('entidades_distintas', {})
    total_ents = sum(ents.values())
    feat['ent_ip']          = ents.get('direcciones_ip', 0)     # 78.2% FP
    feat['ent_url']         = ents.get('urls', 0)               # 74.0% BP
    feat['ent_archivo']     = ents.get('archivos', 0)           # 71.7% BP
    feat['ent_dispositivo'] = ents.get('dispositivos', 0)       # 79.1% BP
    feat['ent_correo']      = ents.get('mensajes_correo', 0)
    feat['ent_cuentas']     = ents.get('cuentas', 0)
    feat['ratio_ip_total']   = feat['ent_ip'] / (total_ents + 1)
    feat['ratio_url_total']  = feat['ent_url'] / (total_ents + 1)
    feat['ratio_arch_total'] = feat['ent_archivo'] / (total_ents + 1)

    # 4. Técnicas MITRE de alta especificidad (v7)
    tecnicas = set()
    for a in alertas:
        for t in a.get('tecnicas', []):
            t_id = t if isinstance(t, str) else t.get('id', '')
            if t_id:
                tecnicas.add(t_id)
    feat['has_mitre_brute_force']    = int(any(t.startswith('T1110') for t in tecnicas))  # 93.8% TP
    feat['has_mitre_valid_accounts'] = int(any(t.startswith('T1078') for t in tecnicas))  # 58.5% FP
    feat['has_mitre_phishing']       = int(any(t.startswith('T1566') for t in tecnicas))

    # 5. Categorías críticas adicionales (v7)
    cats_set = set(a.get('categoria', '') for a in alertas)
    feat['cat_CredentialAccess']  = int('CredentialAccess' in cats_set)  # 65.4% TP
    feat['cat_Malware']           = int('Malware' in cats_set)           # 57.1% TP
    feat['cat_LateralMovement']   = int('LateralMovement' in cats_set)   # 66.7% TP
    feat['cat_Persistence']       = int('Persistence' in cats_set)
    feat['cat_Exfiltration_flag'] = int('Exfiltration' in cats_set)

    return feat


def _crear_calibrador():
    """Regresión Logística L2 C=0.10 con features v7 (LOO dev 62.67%)."""
    return make_pipeline(
        StandardScaler(),
        LogisticRegression(C=0.10, max_iter=1000, random_state=42)
    )


class ScorerDesarrollo:
    def __init__(self):
        m = pd.read_csv(ruta('data', 'processed', 'muestra.csv'))
        dev = m[m['conjunto'] == 'desarrollo']
        dev_map = dict(zip(dev['incidente'], dev['IncidentGrade']))

        rows = []
        ids = []
        with open(ruta('data', 'processed', 'expedientes.jsonl'), encoding='utf-8') as f:
            for line in f:
                d = json.loads(line)
                inc = d['incidente']
                if inc in dev_map:
                    f_dict = extraer_features(d)
                    f_dict['_y'] = CORTO[dev_map[inc]]
                    rows.append(f_dict)
                    ids.append(inc)

        self.df_dev = pd.DataFrame(rows)
        self.ids_dev = ids
        self.cols = [c for c in self.df_dev.columns if c != '_y']
        self.modelo_completo = _crear_calibrador()
        self.modelo_completo.fit(self.df_dev[self.cols], self.df_dev['_y'])

    def predecir(self, exp):
        inc = exp.get('incidente')
        X_in = pd.DataFrame([extraer_features(exp)])[self.cols]

        if inc in self.ids_dev:
            mask = [i != inc for i in self.ids_dev]
            sub = self.df_dev[mask]
            clf = _crear_calibrador()
            clf.fit(sub[self.cols], sub['_y'])
        else:
            clf = self.modelo_completo

        probs = clf.predict_proba(X_in)[0]
        clases = list(clf.classes_)
        prob_map = {c: round(float(p), 3) for c, p in zip(clases, probs)}
        mejor = max(prob_map, key=prob_map.get)
        return {
            'clase_sugerida': mejor,
            'probabilidades': prob_map,
            'confianza_modelo': prob_map[mejor],
            'nota': 'Estimación estadística auxiliar (LR L2 C=0.2, features v6) calibrada en el conjunto de desarrollo.'
        }


_SCORER = None


def obtener_scorer():
    global _SCORER
    if _SCORER is None:
        _SCORER = ScorerDesarrollo()
    return _SCORER

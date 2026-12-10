"""Prueba de humo del código (no produce resultados del estudio).

Copia el repositorio a una carpeta temporal y ejecuta los pasos 05 a 09 con el backend 'simulado', que genera
salidas JSON válidas al azar, y con respuestas manuales y de auditoría también simuladas. Sirve para comprobar
que los scripts funcionan de punta a punta antes de lanzar las corridas reales con Ollama, que pueden tardar
horas. Requiere haber ejecutado antes los pasos 00 a 04.

Uso: python tests/prueba_humo.py
"""
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]


def correr(dir_, script, *args):
    r = subprocess.run([sys.executable, str(dir_ / 'src' / script), *args], cwd=dir_ / 'src', capture_output=True, text=True)
    print(f'{script}: {"OK" if r.returncode == 0 else "FALLÓ"}')
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        sys.exit(1)


def main():
    tmp = Path(tempfile.mkdtemp(prefix='humo_'))
    for d in ('src', 'config'):
        shutil.copytree(RAIZ / d, tmp / d)
    shutil.copytree(RAIZ / 'data' / 'processed', tmp / 'data' / 'processed')
    (tmp / 'data' / 'interim').mkdir(parents=True)
    shutil.copy(RAIZ / 'data' / 'interim' / 'incidentes.parquet', tmp / 'data' / 'interim')
    shutil.copytree(RAIZ / 'results', tmp / 'results', ignore=shutil.ignore_patterns('corridas', 'metricas', 'estadistica', 'auditoria'))
    correr(tmp, '05_triaje_llm.py', '--backend', 'simulado', '--limite', '60')
    sys.path.insert(0, str(tmp / 'src'))
    from comunes import cargar_config
    import importlib.util
    spec = importlib.util.spec_from_file_location('man', tmp / 'src' / '06_triaje_manual.py')
    man = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(man)
    rnd = random.Random(0)
    with open(tmp / 'results' / 'corridas' / 'corridas_manual.jsonl', 'w', encoding='utf-8') as f:
        for an, lst in man.asignacion(cargar_config(tmp / 'config' / 'config.yaml')).items():
            for inc, uso in lst:
                f.write(json.dumps({'incidente': inc, 'condicion': 'C0', 'semilla': 1, 'analista': an, 'uso': uso,
                                    'clase': rnd.choice(['TP', 'BP', 'FP']), 'confianza': 0.7, 'prioridad': 'P3',
                                    'escalado': False, 'justificacion': 'Clase BP: ' + 'texto de prueba ' * 12,
                                    'evidencias': ['A1'], 't_total_s': rnd.uniform(120, 900), 'no_procesado': False}) + '\n')
    correr(tmp, '07_calcular_metricas.py')
    p = pd.read_csv(tmp / 'results' / 'auditoria' / 'plantilla_auditoria.csv')
    r = np.random.default_rng(0)
    for c in ('explica_clase_A', 'sostiene_clase_A', 'explica_clase_B', 'sostiene_clase_B'):
        p[c] = r.integers(0, 2, len(p))
    p.to_csv(tmp / 'results' / 'auditoria' / 'plantilla_auditoria.csv', index=False)
    correr(tmp, '07b_consolidar_auditoria.py')
    correr(tmp, '07_calcular_metricas.py')
    correr(tmp, '08_analisis_estadistico.py')
    correr(tmp, '09_figuras_tablas.py')
    print(f'Prueba de humo superada. Carpeta temporal: {tmp}')
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()

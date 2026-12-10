"""Paso 09. Figuras y tablas del artículo.

Genera, con los datos disponibles en cada momento:
  * fig_distribucion_clases.png: clases en la población elegible y en cada conjunto de la muestra.
  * fig_alertas_por_incidente.png: distribución del número de alertas por incidente (población elegible).
  * fig_matrices_confusion.png, fig_tiempos.png y fig_tiempo_por_agente.png: cuando existen corridas.
  * results/tablas/*.csv: tablas listas para el artículo.
"""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix

from comunes import Bitacora, ruta

plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'Liberation Serif', 'DejaVu Serif'], 'font.size': 9,
                     'axes.spines.top': False, 'axes.spines.right': False, 'savefig.dpi': 300})
CLASES = ['TruePositive', 'BenignPositive', 'FalsePositive']
ET = {'TruePositive': 'TP', 'BenignPositive': 'BP', 'FalsePositive': 'FP', 'NP': 'NP'}
GRIS = ['#333333', '#8c8c8c', '#cfcfcf']


def main():
    b = Bitacora('09_figuras_tablas')
    comp = pd.read_csv(ruta('results', 'muestra', 'composicion_muestra.csv'))
    comp = comp[~comp.conjunto.str.startswith('Grupo')].reset_index(drop=True)
    b.paso('Figura de distribución de clases', 'Muestra que el muestreo reproduce la distribución de la población.')
    fig, ax = plt.subplots(figsize=(6.2, 2.4))
    x = np.arange(len(comp))
    for k, c in enumerate(CLASES):
        ax.bar(x + (k - 1) * 0.26, comp[c], 0.26, label=ET[c], color=GRIS[k], edgecolor='black', linewidth=0.4)
    ax.set_xticks(x, [f'{a}\n(n = {n:,})'.replace(',', ' ') for a, n in zip(comp.conjunto, comp.incidentes)])
    ax.set_ylabel('% de incidentes')
    ax.legend(frameon=False, ncol=3, loc='upper right')
    fig.tight_layout()
    fig.savefig(ruta('results', 'figuras', 'fig_distribucion_clases.png'))
    plt.close(fig)

    p_inc = ruta('data', 'interim', 'incidentes.parquet')
    if p_inc.exists():
        inc = pd.read_parquet(p_inc, columns=['n_alertas', 'IncidentGrade'])
        b.paso('Figura de alertas por incidente', 'Justifica el resumen del expediente y el umbral de exclusión.')
        fig, ax = plt.subplots(figsize=(3.2, 2.3))
        v = inc.n_alertas.clip(upper=11).value_counts().sort_index()
        ax.bar([str(i) if i < 11 else '>10' for i in v.index], 100 * v / v.sum(), color='#8c8c8c', edgecolor='black', linewidth=0.4)
        ax.set_yscale('log')
        ax.set_xlabel('Alertas por incidente')
        ax.set_ylabel('% de incidentes (escala log.)')
        fig.tight_layout()
        fig.savefig(ruta('results', 'figuras', 'fig_alertas_por_incidente.png'))
        plt.close(fig)
    else:
        b.info('data/interim/incidentes.parquet no disponible; se conserva fig_alertas_por_incidente.png previa.')

    emb = pd.read_csv(ruta('results', 'limpieza', 'embudo_limpieza.csv'))
    emb.to_csv(ruta('results', 'tablas', 'tabla_embudo_limpieza.csv'), index=False)
    dec = pd.read_csv(ruta('results', 'limpieza', 'decisiones_columnas.csv'))
    dec.to_csv(ruta('results', 'tablas', 'tabla_decisiones_columnas.csv'), index=False)

    reg = ruta('results', 'metricas', 'registro_incidente.csv')
    if not reg.exists():
        b.info('Todavía no hay corridas: se omiten las figuras de resultados.')
        b.fin()
        return
    agg = pd.read_csv(reg)
    b.paso('Matrices de confusión de C1 y C2', 'Muestran qué errores predominan.')
    fig, axs = plt.subplots(1, 2, figsize=(6.0, 2.6))
    for ax, c in zip(axs, ('C1', 'C2')):
        d = agg[agg.condicion == c]
        etiquetas = CLASES + (['NP'] if (d.clase_asignada == 'NP').any() else [])
        m = confusion_matrix(d.clase_real, d.clase_asignada, labels=etiquetas)[:3]
        ax.imshow(m, cmap='Greys')
        for i in range(m.shape[0]):
            for j in range(m.shape[1]):
                ax.text(j, i, m[i, j], ha='center', va='center', color='white' if m[i, j] > m.max() / 2 else 'black')
        ax.set_xticks(range(len(etiquetas)), [ET[e] for e in etiquetas])
        ax.set_yticks(range(3), [ET[e] for e in CLASES])
        ax.set_xlabel('Clase asignada')
        ax.set_ylabel('Clase real')
        ax.set_title({'C1': 'C1: un solo LLM', 'C2': 'C2: multiagente'}[c])
    fig.tight_layout()
    fig.savefig(ruta('results', 'figuras', 'fig_matrices_confusion.png'))
    plt.close(fig)

    b.paso('Distribución del tiempo de triaje por condición', 'Compara el tiempo humano con el de cómputo.')
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    datos = [agg[agg.condicion == c].t_total_s.dropna() / 60 for c in ('C0', 'C1', 'C2')]
    ax.boxplot([d for d in datos if len(d)], tick_labels=[c for c, d in zip(('C0', 'C1', 'C2'), datos) if len(d)])
    ax.set_yscale('log')
    ax.set_ylabel('Minutos por incidente (escala log.)')
    fig.tight_layout()
    fig.savefig(ruta('results', 'figuras', 'fig_tiempos.png'))
    plt.close(fig)

    tpa = ruta('results', 'metricas', 'tiempo_por_agente.csv')
    if tpa.exists():
        t = pd.read_csv(tpa, index_col=0).iloc[:, 0]
        fig, ax = plt.subplots(figsize=(3.4, 2.0))
        ax.barh([i.replace('t_', '').replace('_s', '') for i in t.index], t.values, color='#8c8c8c', edgecolor='black', linewidth=0.4)
        ax.set_xlabel('Segundos por incidente (media)')
        fig.tight_layout()
        fig.savefig(ruta('results', 'figuras', 'fig_tiempo_por_agente.png'))
        plt.close(fig)
    b.fin()


if __name__ == '__main__':
    main()

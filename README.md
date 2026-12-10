# Omisión de amenazas en triaje SOC multiagente con LLM: arquitecturas puras frente a híbridas en GUIDE

Repositorio reproducible del experimento completo (`8 400` triajes registrados sobre `300` incidentes reales de `193` organizaciones no vistas de Microsoft GUIDE).

## Estructura de la carpeta

```text
experimento/
├── config/                  # Configuración del experimento (config.yaml sin claves API), taxonomía MITRE y columnas
├── corridas/                # Registros JSONL completos de los 8 400 triajes (5 modelos, semillas 1–3, desarrollo y manual)
├── data/processed/          # Expedientes JSON seudonimizados, muestra estratificada y base de conocimiento
├── manuscrito/              # Versión final del manuscrito (.docx)
├── results/                 # Métricas consolidadas, contrastes estadísticos, auditoría y figuras finales
├── src/                     # Pipeline completo (00_ a 09b_) y agentes (prompts, esquemas JSON y scoring_ml.py)
├── tests/                   # Pruebas automatizadas del proyecto
├── ejecutar_todo.py         # Orquestador del pipeline completo
├── requirements.txt         # Dependencias principales
└── requirements-lock.txt    # Versiones fijadas para reproducción exacta
```

## Requisitos e instalación

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements-lock.txt
```

## Reproducción rápida sin llamadas a API (desde los registros ya ejecutados)

Todos los análisis estadísticos, métricas y figuras se pueden recalcular directamente con los expedientes (`data/processed/`) y las corridas (`corridas/`):

```bash
python src/07_calcular_metricas.py
python src/08_analisis_estadistico.py
python src/09_figuras_tablas.py
```

## Reproducción completa desde cero (incluyendo llamadas a LLM)

1. Descargar `Microsoft Security Incident Prediction (GUIDE)` desde [Kaggle](https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction) y descomprimir `GUIDE_Train.csv` en `data/raw/`.
2. Configurar la clave API en `config/config.yaml` (solo en entorno local; **no subir claves reales al repositorio**) o levantar un servidor local con Ollama (`qwen2.5:7b`, `llama3.1:8b`, `gemma3:4b`, `num_ctx: 8192`, `temperatura: 0.2`, `top_p: 1.0`).
3. Ejecutar el pipeline completo:

```bash
python ejecutar_todo.py
```

## Resumen de corridas incluidas en `corridas/`

- `gpt_4_1/`: `600` triajes (`C1` y `C2`, semilla 1; de `C2` se derivan `C2-puro` y `C2-sustitución`).
- `benchmark_principal_s1_y_mini/`: `GPT-4o mini` (semillas 1–3, `1 800` triajes) y corrida principal `s1` de `Qwen 2.5 7B`, `Llama 3.1 8B` y `Gemma 3 4B`.
- `modelos_corridas_semilla_2/` y `modelos_corridas_semilla_3/`: réplicas multirréplica de `Qwen 2.5 7B`, `Llama 3.1 8B` y `Gemma 3 4B` (incluyendo la serie homogénea de tres semillas de `Qwen 2.5 7B` y las semillas `2–3` con esquemas revisados de `Gemma 3 4B` y `Llama 3.1 8B`).
- `desarrollo/` y `manual/`: `75` incidentes de desarrollo y referencia manual (`C0`).

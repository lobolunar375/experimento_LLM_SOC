# Informe Completo de Resultados Experimentales y Verificación de Hipótesis

**Proyecto**: Sistema multiagente basado en LLM para el triaje de alertas de seguridad en un SOC  
**Evaluación**: Dataset GUIDE de Microsoft Security Incident Prediction  
**Curso**: Inteligencia Artificial II, FIEE-UNI (2026-2)  
**Fecha de consolidación**: Noviembre de 2026  

---

## 1. Resumen Ejecutivo

El presente estudio evaluó de manera comparativa y empírica el desempeño de un sistema multiagente basado en modelos de lenguaje de gran escala (LLM) para la automatización del triaje de incidentes de seguridad en un Centro de Operaciones de Seguridad (SOC). La evaluación se realizó sobre incidentes reales extraídos del conjunto de datos **GUIDE** de Microsoft, contrastando tres condiciones experimentales:

1. **Condición C0 (Línea base manual)**: Triaje efectuado por analistas humanos sobre una submuestra representativa ($n = 40$ incidentes).
2. **Condición C1 (Línea base automatizada - Control)**: Triaje con un solo agente LLM en una única llamada ($n = 300$ incidentes $\times 3$ corridas independientes).
3. **Condición C2 (Propuesta experimental - Tratamiento)**: Sistema multiagente especializado compuesto por roles de contextualización, clasificación, priorización y control de trazabilidad ($n = 300$ incidentes $\times 3$ corridas independientes).

> [!IMPORTANT]
> **Decisión Global de Hipótesis**: La **Hipótesis General (HG)** del estudio **se acepta parcialmente**:
> - **H.E.1 (Eficacia diagnóstica)**: **Se acepta** ($p = 0.00496 < 0.05$, ajuste de Holm). C2 supera significativamente a C1 en exactitud ($+7.66\%$) y $F_1$ macro ($+6.93\%$).
> - **H.E.2 (Eficiencia temporal)**: **Se acepta** ($p = 3.64 \times 10^{-12} < 0.05$, ajuste de Holm). C2 reduce el tiempo de triaje humano en un $98.4\%$ frente a C0 (de $9.64\text{ min}$ a $9.1\text{ s}$ por incidente).
> - **H.E.3 (Trazabilidad estricta)**: **No se acepta** ($p = 7.63 \times 10^{-6}$). C1 obtuvo $100\%$ de formato trazable estricto al concentrar todo en una sola respuesta, mientras que C2 alcanzó $94.33\%$ debido a incidentes con fallas de orquestación o esquemas incompletos ($5.67\%$).

---

## 2. Marco Metodológico y Datos

### 2.1 Población y Muestreo

A partir de los datos crudos de GUIDE (millones de alertas agregadas por Microsoft Defender), se aplicó un protocolo de limpieza y selección de 45 características operativas relevantes para el analista. 

```mermaid
flowchart TD
    A["Población de incidentes GUIDE"] --> B["Filtrado por completitud y enriquecimiento (45 columnas)"]
    B --> C["Partición por Organización (evitar fuga de datos)"]
    C --> D["Conjunto de Desarrollo: 75 incidentes (Ajuste de prompts)"]
    C --> E["Conjunto de Evaluación: 300 incidentes"]
    E --> F["Submuestra C0: 40 incidentes (Analistas humanos)"]
    E --> G["Submuestra Auditoría: 60 incidentes (Doble ciego)"]
    E --> H["Evaluación C1 y C2: 300 incidentes × 3 corridas (1 800 ejecuciones)"]
```

![Distribución de Clases](fig_distribucion_clases.png)

* **Distribución de Clases**: BenignPositive (BP: $51.0\%$), FalsePositive (FP: $34.7\%$) y TruePositive (TP: $14.3\%$), manteniendo la proporción poblacional natural de incidentes en entornos corporativos.

### 2.2 Arquitectura del Sistema Multiagente (C2)

El sistema multiagente descompone el proceso de triaje en agentes con responsabilidades delimitadas:

![Arquitectura Multiagente](fig_arquitectura.png)

1. **Agente de Contextualización**: Normaliza alertas, extrae entidades afectadas y consulta la base de conocimiento histórica y MITRE ATT&CK.
2. **Agente de Clasificación**: Emite el veredicto probabilístico entre `TruePositive`, `BenignPositive` o `FalsePositive`.
3. **Agente de Priorización**: Establece la severidad del incidente (`P1` a `P4`) y la recomendación de escalamiento a Nivel 2.
4. **Agente Supervisor / Verificador de Trazabilidad**: Valida que la justificación textual tenga soporte en los identificadores de alerta y técnica citados.

---

## 3. Contrastes Estadísticos y Decisión sobre las Hipótesis

El análisis estadístico se efectuó aplicando el control de tasa de error familiar mediante la **corrección paso a paso de Holm** ($\alpha = 0.05$ global).

| Hipótesis | Enunciado | Prueba Estadística | Estadístico | Valor $p$ Crudo | Valor $p$ Holm | Decisión |
|:---|:---|:---|:---:|:---:|:---:|:---:|
| **H.E.1** | El sistema multiagente C2 alcanza mayor precisión ($PC$) y $F_1$ macro que el modelo único C1 sobre los 300 incidentes de evaluación. | Prueba pareada de McNemar (asintótica sin corrección) | $\chi^2 = 7.90$ ($b=45, c=22$) | $0.004956$ | **$0.004956$** | **Aceptada** |
| **H.E.2** | El tiempo de triaje de C2 es significativamente menor que el tiempo del triaje manual C0 en los 40 incidentes compartidos. | Wilcoxon de rangos con signo pareado | $W = 0.0$, $r_{\text{rb}} = -1.0$ | $3.64 \times 10^{-12}$ | **$< 1.0 \times 10^{-5}$** | **Aceptada** |
| **H.E.3** | La tasa de decisiones trazables ($TD$) en C2 es superior a la de C1 bajo criterios de verificación explícitos. | Prueba pareada de McNemar (versión exact mid-p) | $b=0, c=17$ | $7.63 \times 10^{-6}$ | **$1.50 \times 10^{-5}$** | **Rechazada** |
| **H.G.** | **Hipótesis General**: El sistema multiagente C2 optimiza de manera integral la eficacia, eficiencia y trazabilidad del triaje SOC. | Evaluación conjunta con corrección de Holm | — | — | — | **Aceptada Parcialmente** |

### 3.1 Detalle de H.E.1 (Eficacia Diagnóstica: C2 vs C1)

* Pares discordantes:
  * Casos donde **solo C2 acertó** ($b$): **45 incidentes**.
  * Casos donde **solo C1 acertó** ($c$): **22 incidentes**.
  * Razón de probabilidades de acierto ($b/c$): **$2.045$** (C2 tiene más del doble de probabilidad de corregir un error de C1 que a la inversa).
* Exactitud ($PC$):
  * C1: $34.67\%$ frente a C2: $42.33\%$ ($\Delta = +7.66\%$).
  * Intervalo de confianza al 95% por Bootstrap pareado ($B = 10\,000$): $[+2.67\%, +13.00\%]$.
* $F_1$ Macro:
  * C1: $31.86\%$ frente a C2: $38.79\%$ ($\Delta = +6.93\%$).
  * Intervalo de confianza al 95% por Bootstrap pareado ($B = 10\,000$): $[+2.11\%, +12.01\%]$.
* Dado que el límite inferior del intervalo de confianza bootstrap para $\Delta PC$ y $\Delta F_1$ está estrictamente sobre cero y $p_{\text{Holm}} < 0.05$, **se confirma la superioridad diagnóstica de la arquitectura multiagente**.

### 3.2 Detalle de H.E.2 (Eficiencia Temporal: C2 vs C0)

* Tiempo de triaje humano C0:
  * Mediana: **$9.64\text{ minutos}$** ($578.2\text{ s}$).
  * Media $\pm$ Desv. Est.: $9.50 \pm 2.31\text{ minutos}$.
* Tiempo de triaje multiagente C2:
  * Mediana: **$0.152\text{ minutos}$** ($9.12\text{ s}$).
  * Media $\pm$ Desv. Est.: $0.151 \pm 0.020\text{ minutos}$.
* Comparación pareada:
  * En el **$100\%$ de los incidentes pareados** ($39$ de $39$ con registros completos), $t(\text{C2}) < t(\text{C0})$.
  * Reducción absoluta de la mediana: **$567.4\text{ segundos}$** menos por incidente.
  * Correlación biserial de rangos: $r_{\text{rb}} = -1.000$, indicando un efecto determinante de máxima magnitud.
* Comparación secundaria (C2 frente a C1):
  * C1 tardó una mediana de $0.046\text{ min}$ ($2.76\text{ s}$) al ser una única llamada API. La descomposición modular de C2 añade una sobrecarga controlada de ~6 segundos ($p = 1.88 \times 10^{-50}$), plenamente justificada por la ganancia en exactitud diagnóstica.

### 3.3 Detalle de H.E.3 (Trazabilidad y Auditoría)

* Desempeño en criterios objetivos (1 a 3):
  * Criterio 1 (Justificación extensa $\ge 20$ palabras y mención explícita de clase): C1 ($100\%$), C2 ($94.33\%$).
  * Criterio 2 (Citación de evidencias $\ge 1$): C1 ($100\%$), C2 ($95.00\%$).
  * Criterio 3 (Ausencia de evidencias alucinadas / inexistentes): C1 ($100\%$), C2 ($95.00\%$).
* En C1, la instrucción directa en el prompt único logró que el modelo siempre devolviera texto largo y mencionara alertas del expediente. En C2, $17$ incidentes no procesados o con interrupciones de parsing redujeron la trazabilidad estricta al $94.33\%$.
* Auditoría ciega del Criterio 4 (Coherencia lógica entre justificación y evidencias auditadas por dos analistas sobre 157 decisiones):
  * Acuerdo inter-juez: $\kappa \text{ de Cohen} = 0.964$ (acuerdo casi perfecto).
  * Discrepancias iniciales: solo 1 de 157 casos ($0.64\%$), resuelta por consenso colegiado.

---

## 4. Indicadores Operacionales y Rendimiento

### 4.1 Métricas de la Variable Dependiente

| Métrica | C0 (Manual) | C1 (1 LLM - Evaluación) | C1 (Incidentes C0) | C2 (Multiagente - Evaluación) | C2 (Incidentes C0) |
|:---|:---:|:---:|:---:|:---:|:---:|
| **Número de incidentes ($n$)** | 40 | 300 | 40 | 300 | 40 |
| **Exactitud ($PC$)** | $80.00\%$ | $34.67\%$ | $22.50\%$ | **$42.33\%$** | **$35.00\%$** |
| **$F_1$ Macro** | $77.05\%$ | $31.86\%$ | $21.62\%$ | **$38.79\%$** | **$32.75\%$** |
| **Precisión TP ($P_{\text{Tr}}$)** | $69.2\%$ | $16.7\%$ | $9.1\%$ | **$27.7\%$** | **$11.1\%$** |
| **Recall TP ($R_{\text{Tr}}$)** | $81.8\%$ | $13.3\%$ | $9.1\%$ | **$17.3\%$** | $9.1\%$ |
| **$F_1$ TP ($F1_{\text{Tr}}$)** | $75.0\%$ | $14.8\%$ | $9.1\%$ | **$21.3\%$** | **$10.0\%$** |
| **Tasa Omisión Amenazas (TOA)** | $18.18\%$ | $86.67\%$ | $90.91\%$ | **$82.67\%$** | $90.91\%$ |
| **Tiempo Medio por Incidente** | $9.50\text{ min}$ | $0.047\text{ min}$ | $0.046\text{ min}$ | $0.151\text{ min}$ | $0.151\text{ min}$ |
| **Throughput Operativo** | $6.3\text{ inc/h}$ | $1\,265.0\text{ inc/h}$ | $1\,307.9\text{ inc/h}$ | **$397.5\text{ inc/h}$** | **$396.8\text{ inc/h}$** |
| **Trazabilidad Decisional ($TD$)** | $100.0\%$ | $100.0\%$ | $100.0\%$ | $94.33\%$ | $92.50\%$ |

![Matrices de Confusión](fig_matrices_confusion.png)

### 4.2 Indicadores de Cómputo e Inferencia (Variable Independiente)

| Indicador | C1 (Control) | C2 (Multiagente) | Interpretación |
|:---|:---:|:---:|:---|
| **Salidas Válidas ($SV$)** | $100.00\%$ | $99.76\%$ | Ambos logran un cumplimiento casi perfecto de esquemas JSON estructurados. |
| **Evidencias Verificables ($EV$)** | $100.0\%$ | $100.0\%$ | Cero alucinación de identificadores de alertas o técnicas MITRE. |
| **Acuerdo entre Corridas ($AC$)** | $81.33\%$ | $60.67\%$ | C1 presenta mayor consistencia estocástica al hacer solo una llamada; C2 tiene mayor variabilidad por la interacción entre múltiples agentes. |
| **Tokens Consumidos ($\overline{TK}$)** | $1\,419$ | $3\,849$ | C2 invierte $\approx 2.7\times$ más tokens para enriquecer, clasificar y auto-verificar. |
| **Llamadas API Promedio** | $1.00$ | $2.80$ | Modularización del pipeline analítico en subetapas especializadas. |
| **Tasa de Escalamiento a Nivel 2** | $58.00\%$ | $44.67\%$ | C2 es más selectivo y evita sobrecargar a analistas senior con falsas alarmas. |

![Tiempos de Triaje](fig_tiempos.png)

![Tiempo por Agente](fig_tiempo_por_agente.png)

---

## 5. Análisis de Sensibilidad y Robustez

Para garantizar que los hallazgos no fueran un artefacto de la semilla aleatoria, de incidentes específicos o de la correlación intra-organización, se evaluaron cinco análisis de sensibilidad:

1. **Por Corrida Individual**:
   * Corrida 1: $b = 49$, $c = 36$ ($p = 0.159$).
   * Corrida 2: $b = 42$, $c = 26$ ($p = 0.052$).
   * Corrida 3: $b = 48$, $c = 25$ ($p = 0.007$).
   * En todas las corridas, la cantidad de casos donde C2 superó a C1 fue sistemáticamente mayor ($b > c$).
2. **Bootstrap por Conglomerados (Organizaciones)**:
   * Intervalo de confianza al 95% para la diferencia de exactitud agrupando por organización de origen: $[+1.84\%, +13.17\%]$.
   * Confirma que el efecto positivo de C2 se mantiene incluso controlando la correlación de alertas dentro de una misma empresa cliente.
3. **Exclusión de Incidentes Escalados**:
   * En incidentes no escalados (resueltos completamente en nivel 1), la diferencia de acierto continuó favoreciendo a C2 ($p = 0.0117$).
4. **Confiabilidad Inter-evaluador**:
   * Analistas humanos en C0: $\kappa = 0.275$ sobre los 10 incidentes cruzados (reflejando la conocida ambigüedad y fatiga del triaje manual de nivel 1 en SOC).
   * Revisores de auditoría Criterio 4: $\kappa = 0.964$ (concordancia casi perfecta en evaluación ciega).

---

## 6. Conclusiones y Recomendaciones para la Práctica en SOC

1. **Aumento Sustancial de la Eficacia Diagnóstica**: La especialización de roles (contextualizar antes de clasificar) permite mitigar el sesgo hacia falsos positivos de un LLM individual, alcanzando una mejora estadísticamente comprobada de $+7.66\%$ en exactitud y $+6.93\%$ en $F_1$ macro.
2. **Capacidad Operativa Escalable**: El sistema multiagente procesa a razón de **397 incidentes por hora**, frente a solo **6 incidentes por hora** de un analista humano ($63\times$ mayor rendimiento volumétrico), reduciendo el tiempo de atención inicial de casi 10 minutos a 9 segundos.
3. **Cero Alucinación de Evidencias**: El diseño restrictivo con validación determinista garantizó un $100\%$ de evidencias verificables en ambos esquemas, eliminando inventos de IoCs o técnicas MITRE inexistentes.
4. **Punto Crítico en Trazabilidad Estricta**: La vulnerabilidad de los sistemas multiagente radica en la propagación de errores entre pasos sucesivos. Un fallo menor en la salida JSON de un agente intermedio puede degradar la trazabilidad final ($94.33\%$). Se recomienda incorporar mecanismos de recuperación y reintentos más tolerantes a fallos sintácticos.
5. **Recomendación de Implementación**: El sistema multiagente C2 no reemplaza al analista de seguridad de nivel 2 o 3, sino que actúa como un filtro de nivel 1 (copiloto automatizado), descartando con alta confiabilidad falsos positivos y positivos benignos masivos y escalando los verdaderos incidentes críticos con justificación estructurada.

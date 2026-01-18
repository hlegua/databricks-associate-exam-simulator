# 📊 Databricks Certified DE Associate – Simulator V25

Este simulador es una herramienta técnica persistente diseñada para el entrenamiento riguroso hacia la certificación **Databricks Certified Data Engineer Associate**.  
Permite realizar simulacros basados en los **pesos oficiales del examen (V25 – July 2025)** y analizar la curva de aprendizaje mediante métricas de error persistentes.

El diseño del proyecto prioriza:
- reproducibilidad
- control estadístico del contenido
- extensibilidad a **otros exámenes** mediante configuración

----------------------------------------------------------------

## 🛠️ 1. Instalación y Aprovisionamiento (Solo la primera vez)

Si acabas de clonar el repositorio o es la primera vez que despliegas el proyecto, sigue este orden para construir la infraestructura técnica.

### A. Crear el Entorno Virtual

- **Windows:** 
  ```powershell
  python -m venv venv
  ```
- **Mac/Linux:** 
  ```bash
  python3 -m venv venv
  ```

### B. Activar el Entorno Virtual

- **Windows (PowerShell):** 
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
- **Windows (CMD):** 
   ```cmd
  .\venv\Scripts\activate.bat
  ```
- **Mac/Linux:** 
  ```bash
  source venv/bin/activate
  ```

### C. Instalar Dependencias
    pip install -r requirements.txt

----------------------------------------------------------------

## 🗄️ 2. Base de Datos (Dos formas de uso)

### Opción A – Uso directo (recomendado)

Este repositorio **ya incluye** una base de datos SQLite pre-cargada:

    db/databricks_exam.db

Características:
- Contiene preguntas de estudio
- No incluye información sensible ni propietaria
- Está lista para usar sin pasos adicionales

En este modo **NO necesitas ejecutar scripts de inicialización**.  
Basta con levantar la aplicación.

---

### Opción B – Crear tu propia base de datos (opcional / avanzado)

Si deseas:
- construir tu propio banco de preguntas
- modificar el esquema
- reutilizar el simulador para otro examen

Puedes generar la base desde cero usando el esquema SQL:

    python init_db.py

Esto ejecuta el archivo:
    schema.sql

y crea el archivo físico:
    db/databricks_exam.db

Posteriormente, podrás cargar tus propios archivos JSON mediante el proceso de ingesta.

----------------------------------------------------------------

## 🚀 3. Modo Práctica (Ejecutar el Simulador)

Para iniciar el simulador:

    python app.py

Abrir el navegador en:
    http://127.0.0.1:5000

Desde la interfaz podrás:
- Ejecutar exámenes completos
- Revisar métricas históricas
- Analizar fallos por tópico
- Simular la progresión real hacia la certificación

----------------------------------------------------------------

## 🧠 4. Modelo del Examen (Blueprint)

El simulador replica la **estructura real del examen** mediante un modelo de blueprint configurable.

Para Databricks Certified Data Engineer Associate (V25):

- 50 preguntas por examen
- 10 exámenes completos
- 500 preguntas totales
- Distribución estricta por Topic

### 📊 Distribución Oficial V25

Databricks Intelligence Platform        10%  →  5 preguntas  
Development and Ingestion               30%  → 15 preguntas  
Data Processing & Transformations       31%  → 15 preguntas  
Productionizing Data Pipelines          18%  →  9 preguntas  
Data Governance & Quality               11%  →  6 preguntas  

Total por examen: 50 preguntas

----------------------------------------------------------------

## 📥 5. Ingesta de Datos (JSON → Base de Datos)

El sistema se alimenta a partir de archivos batch_N.json ubicados en la carpeta:

    /data

Ejemplo simplificado de una pregunta:

    {
      "topic": "Data Governance & Quality",
      "q": "Pregunta...",
      "opts": { ... },
      "ans": "3",
      "exp": "...",
      "source_batch": "batch_50.json"
    }

### Consideraciones Importantes

- El campo topic es obligatorio y confiable
- El campo test_number en el JSON es **referencial**
- La asignación final de preguntas a exámenes **NO depende del JSON**

Para cargar nuevos datos:

    python etl.py

El proceso es **idempotente**:
- Un mismo archivo no se carga dos veces
- Cada registro queda auditado por source_batch

----------------------------------------------------------------

## ⚙️ 6. Validación, Normalización y Rebalanceo

Estos pasos se usan solo cuando:
- se agregan nuevos batches
- se rompe la proporción del examen
- se desea reutilizar el simulador para otro examen
- el banco crece y requiere redistribución

Los scripts se encuentran en la carpeta:

    /tools

### 🔍 Validación de Cobertura

    python tools/check_counts.py

Valida:
- cantidad total por tópico
- cobertura suficiente para construir los exámenes
- estado actual de los test_number

---

### 🔧 Rebalanceo Completo (recomendado)

    python tools/master_fix.py

Este script:
- define el blueprint del examen (distribución)
- asegura los totales globales por tópico
- completa o ajusta preguntas si es necesario
- redistribuye aleatoriamente
- genera exámenes válidos (50 preguntas)
- mueve excedentes al Test 11 (banco libre)

---

### ⚖️ Rebalanceo Ligero

    python tools/rebalance_database.py

Usado cuando:
- la data ya es suficiente
- solo se desea reordenar exámenes
- no se generan preguntas nuevas

----------------------------------------------------------------

## 🔁 7. Reutilización del Simulador para Otros Exámenes

El simulador está diseñado para ser **agnóstico al examen**.

Para adaptarlo a otro examen solo se requiere:

1. Ajustar el blueprint de distribución en el script de rebalanceo
2. Definir nuevos Topics y porcentajes
3. Cargar preguntas alineadas al nuevo examen

No es necesario modificar:
- la aplicación web
- la base de datos
- la lógica de métricas
- el sistema de intentos

El simulador actúa como un **motor genérico de simulación de exámenes técnicos**.

----------------------------------------------------------------

## 📂 8. Estructura del Proyecto

    .
    ├── app.py
    ├── etl.py
    ├── init_db.py
    ├── schema.sql
    ├── requirements.txt
    ├── db/
    │   └── databricks_exam.db
    ├── data/
    │   └── batch_50.json
    └── tools/
        ├── check_counts.py
        ├── master_fix.py
        └── rebalance_database.py

----------------------------------------------------------------

## 🧹 9. Mantenimiento

Borrar historial de intentos:
    DELETE FROM attempts;

Salir del entorno virtual:
    deactivate

----------------------------------------------------------------

## 🧠 Nota Final de Diseño

El simulador **NO confía en el test_number del JSON**.  
La asignación final se construye desde la base de datos, respetando el blueprint activo.

Esto permite:
- crecimiento incremental del banco
- simulacros estadísticamente correctos
- reutilización del motor para múltiples certificaciones

----------------------------------------------------------------

Objetivo final:
Entrenar como si el examen fuera mañana.

- **Visualización Técnica:** Se recomienda la extensión **SQLite Viewer** en VS Code para auditar las tablas directamente sobre el archivo `.db`.

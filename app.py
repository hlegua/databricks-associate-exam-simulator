import sqlite3
import json
import os
import random
import datetime
from flask import Flask, render_template_string, request, jsonify

app = Flask(__name__)

# --- CONFIGURACIÓN ---
DB_PATH = os.path.join('db', 'databricks_exam.db')

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# --- MIGRACIÓN DE BASE DE DATOS (AUTO-UPDATE) ---
def check_and_migrate_db():
    """Asegura que la DB tenga la estructura correcta sin borrar datos."""
    if not os.path.exists('db'):
        os.makedirs('db')
    
    conn = get_db_connection()
    
    # Tablas Base
    conn.execute('''
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY,
            test_number INTEGER,
            topic TEXT,
            question_text TEXT,
            options TEXT,
            correct_option TEXT,
            explanation TEXT,
            code_snippet TEXT,
            source_batch TEXT,
            created_at DATETIME
        )
    ''')
    
    conn.execute('''
        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_number INTEGER,
            score INTEGER,
            total_questions INTEGER,
            percentage REAL,
            details TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            duration_seconds INTEGER DEFAULT 0,
            start_time TEXT,
            end_time TEXT
        )
    ''')
    
    # Migración de Columnas (V4.0 features)
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(attempts)")
    columns = [info[1] for info in cursor.fetchall()]
    
    if 'duration_seconds' not in columns:
        print("⚠️ Migrando DB: Agregando 'duration_seconds'...")
        conn.execute("ALTER TABLE attempts ADD COLUMN duration_seconds INTEGER DEFAULT 0")
    if 'start_time' not in columns:
        print("⚠️ Migrando DB: Agregando 'start_time'...")
        conn.execute("ALTER TABLE attempts ADD COLUMN start_time TEXT")
    if 'end_time' not in columns:
        print("⚠️ Migrando DB: Agregando 'end_time'...")
        conn.execute("ALTER TABLE attempts ADD COLUMN end_time TEXT")
        
    conn.commit()
    conn.close()

# Ejecutar validación al inicio
check_and_migrate_db()

# --- ENDPOINTS API ---

@app.route('/api/get_test_list')
def get_test_list():
    conn = get_db_connection()
    # Solo tests válidos (test_number > 0)
    all_tests = [r['test_number'] for r in conn.execute("SELECT DISTINCT test_number FROM questions WHERE test_number > 0 ORDER BY test_number ASC").fetchall()]
    done_tests = [r['test_number'] for r in conn.execute("SELECT DISTINCT test_number FROM attempts").fetchall()]
    conn.close()
    return jsonify({"all": all_tests, "done": done_tests})

@app.route('/api/start_test')
def start_test():
    test_num = request.args.get('num')
    conn = get_db_connection()
    
    if not test_num:
        # Selección aleatoria inteligente
        available = [r['test_number'] for r in conn.execute("SELECT DISTINCT test_number FROM questions WHERE test_number > 0").fetchall()]
        done = [r['test_number'] for r in conn.execute("SELECT DISTINCT test_number FROM attempts").fetchall()]
        remaining = [t for t in available if t not in done]
        
        if not remaining:
            if available: test_num = random.choice(available)
        else:
            test_num = random.choice(remaining)
    
    # Cargar preguntas del test seleccionado (sin límites, respetando el rebalanceo previo)
    questions = conn.execute("SELECT * FROM questions WHERE test_number = ? ORDER BY RANDOM()", (test_num,)).fetchall()
    
    quiz_data = []
    for q in questions:
        try:
            opts_dict = json.loads(q['options'])
            items = list(opts_dict.items())
            random.shuffle(items) # Barajar opciones
        except:
            items = []
        
        quiz_data.append({
            "id": q['id'],
            "topic": q['topic'],
            "question": q['question_text'],
            "code": q['code_snippet'],
            "options": items, 
            "test_number": test_num
        })
    
    conn.close()
    return jsonify(quiz_data)

@app.route('/api/submit', methods=['POST'])
def submit():
    data = request.json
    user_answers = data.get('answers', {})
    test_num = data.get('test_number')
    
    # Tiempos
    duration = data.get('duration', 0)
    start_t = data.get('start_time', '')
    end_t = datetime.datetime.now().isoformat()
    
    if not user_answers:
        return jsonify({"percentage": 0, "score": 0, "results": []})

    conn = get_db_connection()
    keys = list(user_answers.keys())
    placeholders = ','.join(['?'] * len(keys))
    
    questions = conn.execute(f"SELECT * FROM questions WHERE id IN ({placeholders})", keys).fetchall()
    
    results = []
    score = 0
    q_map = {str(q['id']): q for q in questions}

    for qid, u_ans in user_answers.items():
        if qid in q_map:
            q = q_map[qid]
            is_correct = (str(u_ans) == str(q['correct_option']))
            if is_correct: score += 1
            
            try: original_options = json.loads(q['options'])
            except: original_options = {}

            results.append({
                "question": q['question_text'],
                "is_correct": is_correct,
                "correct": q['correct_option'],
                "user": u_ans,
                "explanation": q['explanation'],
                "topic": q['topic'],
                "code": q['code_snippet'],
                "options_snapshot": original_options
            })
    
    total_q = len(results)
    percentage = round((score / total_q) * 100, 2) if total_q > 0 else 0
    
    conn.execute("""
        INSERT INTO attempts 
        (test_number, score, total_questions, percentage, details, duration_seconds, start_time, end_time) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (test_num, score, total_q, percentage, json.dumps(results), duration, start_t, end_t))
    
    conn.commit()
    conn.close()
    
    return jsonify({"percentage": percentage, "score": score, "total": total_q, "results": results})

@app.route('/api/metrics')
def metrics():
    conn = get_db_connection()
    
    # 1. HISTORIAL RECIENTE (Solo últimos 10 para la lista y gráfico)
    try:
        history = conn.execute("SELECT rowid as id, percentage, timestamp, test_number, duration_seconds FROM attempts ORDER BY timestamp DESC LIMIT 10").fetchall()
    except:
        history = conn.execute("SELECT id, percentage, timestamp, test_number, duration_seconds FROM attempts ORDER BY timestamp DESC LIMIT 10").fetchall()
    
    # 2. ESTADÍSTICAS GLOBALES ACUMULADAS (Puntos a Reforzar)
    # Analizamos TODOS los intentos históricos para sacar el % real por tema
    all_attempts = conn.execute("SELECT details FROM attempts").fetchall()
    
    agg_stats = {} # Estructura: { "Topic": {total: 0, ok: 0} }
    
    for row in all_attempts:
        try:
            details = json.loads(row['details'])
            for res in details:
                topic = res['topic']
                if topic not in agg_stats: 
                    agg_stats[topic] = {"total": 0, "ok": 0}
                
                agg_stats[topic]["total"] += 1
                if res['is_correct']: 
                    agg_stats[topic]["ok"] += 1
        except: 
            pass
            
    conn.close()
    
    # Formatear porcentajes para el frontend
    global_weakness_report = {}
    for topic, val in agg_stats.items():
        total = val['total']
        if total > 0:
            ok_pct = round((val['ok'] / total) * 100)
            err_pct = 100 - ok_pct
            # Guardamos la data exacta que pide el frontend
            global_weakness_report[topic] = {"err": err_pct, "ok": ok_pct, "count": total}

    return jsonify({
        "labels": [f"T{h['test_number']}" for h in history[::-1]],
        "values": [h['percentage'] for h in history[::-1]],
        "recent_list": [{
            "id": h['id'], 
            "p": h['percentage'], 
            "t": h['timestamp'], 
            "n": h['test_number'],
            "d": h['duration_seconds'] or 0
        } for h in history],
        "global_stats": global_weakness_report # Data agregada de todos los tiempos
    })

@app.route('/api/get_attempt_details/<int:attempt_id>')
def get_attempt_details(attempt_id):
    conn = get_db_connection()
    row = conn.execute("SELECT details, percentage, score, test_number FROM attempts WHERE rowid = ?", (attempt_id,)).fetchone()
    if not row:
        row = conn.execute("SELECT details, percentage, score, test_number FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
    conn.close()
    
    if row:
        return jsonify({
            "percentage": row['percentage'],
            "score": row['score'],
            "test_number": row['test_number'],
            "results": json.loads(row['details'])
        })
    return jsonify({"error": "Not found"}), 404

@app.route('/')
def index():
    return render_template_string(INDEX_HTML)

# --- FRONTEND COMPLETO Y RESTAURADO ---
INDEX_HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Databricks Simulator Pro</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body { background: #f4f7f6; font-family: 'Segoe UI', system-ui, sans-serif; }
        .main-container { max-width: 1280px; margin: 30px auto; padding: 0 20px; }
        
        /* Estilos de Tarjetas */
        .app-card { background: white; border-radius: 15px; border: none; box-shadow: 0 5px 20px rgba(0,0,0,0.05); margin-bottom: 25px; overflow: hidden; position: relative; }
        .card-header-custom { background: #fff; padding: 20px 25px; border-bottom: 1px solid #f0f0f0; }
        .card-body-custom { padding: 25px; }

        /* Estilos del Quiz */
        .code-block { background: #1e1e1e; color: #d4d4d4; padding: 15px; border-radius: 8px; font-family: 'Consolas', monospace; font-size: 0.9em; margin: 15px 0; border-left: 5px solid #007bff; }
        .opt-btn { text-align: left; width: 100%; margin-bottom: 12px; padding: 16px; border: 2px solid #eef0f3; background: #fff; border-radius: 10px; transition: all 0.2s; color: #555; }
        .opt-btn:hover { background: #f8f9fa; border-color: #cbd3da; transform: translateX(4px); }
        .opt-btn.selected { border-color: #0d6efd; background: #e7f1ff; color: #0d6efd; font-weight: 600; }
        
        /* Overlay de Pausa */
        #pause-overlay { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.92); z-index: 9999; display: none; justify-content: center; align-items: center; flex-direction: column; color: white; text-align: center; backdrop-filter: blur(5px); }
        
        /* Barras de Estadísticas (Estilo Split) */
        .topic-stat-row { margin-bottom: 15px; }
        .stat-bar-container { height: 12px; background: #e9ecef; border-radius: 6px; overflow: hidden; display: flex; margin-top: 8px; }
        .stat-bar-err { background: #dc3545; height: 100%; }
        .stat-bar-ok { background: #198754; height: 100%; }
        
        /* Revisión */
        .rev-correct { background-color: #d1e7dd !important; border-color: #198754 !important; color: #0f5132 !important; }
        .rev-wrong { background-color: #f8d7da !important; border-color: #dc3545 !important; color: #842029 !important; }
        
        .history-link { cursor: pointer; text-decoration: none; font-weight: 600; }
    </style>
</head>
<body>

<div id="pause-overlay">
    <div class="display-1 mb-3">⏸️</div>
    <h2 class="mb-4">Examen Pausado</h2>
    <p class="lead mb-4">Se ha detectado inactividad. Tu tiempo está detenido.</p>
    <button class="btn btn-light btn-lg px-5 rounded-pill fw-bold" onclick="resumeTest()">Reanudar Examen</button>
</div>

<div class="container main-container">
    
    <div id="view-dashboard">
        <div class="d-flex justify-content-between align-items-center mb-4">
            <h2 class="fw-bold text-dark">Databricks <span class="text-danger">Exam Simulator</span> <small class="text-muted fs-6">Master Edition</small></h2>
        </div>

        <div class="row g-4">
            <div class="col-lg-8">
                <div class="app-card">
                    <div class="card-header-custom"><h5 class="m-0 fw-bold">📈 Tendencia de Rendimiento</h5></div>
                    <div class="card-body-custom">
                        <canvas id="mainChart" height="90"></canvas>
                    </div>
                </div>

                <div class="app-card">
                    <div class="card-header-custom d-flex justify-content-between align-items-center">
                        <h5 class="m-0 fw-bold">⚠️ Puntos a Reforzar (Acumulado Global)</h5>
                        <span class="badge bg-secondary">Histórico</span>
                    </div>
                    <div class="card-body-custom">
                        <div id="global-stats-content">
                            <p class="text-muted text-center py-4">Completa tu primer examen para generar el análisis de debilidades.</p>
                        </div>
                    </div>
                </div>

                <div class="app-card p-5 text-center bg-white">
                    <h3 class="fw-bold mb-3">Zona de Entrenamiento</h3>
                    <p class="text-muted mb-4">Selecciona un modo. El cronómetro se activará automáticamente.</p>
                    <div class="d-flex justify-content-center gap-3 flex-wrap">
                        <button onclick="initTest(null)" class="btn btn-danger btn-lg px-5 shadow-sm">
                            🎲 Test Aleatorio
                        </button>
                        <div class="input-group" style="width: auto;">
                            <select id="select-test-id" class="form-select form-select-lg"></select>
                            <button onclick="initSpecificTest()" class="btn btn-dark btn-lg">Ir</button>
                        </div>
                    </div>
                </div>
            </div>

            <div class="col-lg-4">
                <div class="app-card h-100">
                    <div class="card-header-custom">
                        <h5 class="m-0 fw-bold">🕒 Historial Reciente</h5>
                    </div>
                    <div class="p-0">
                        <div id="history-container" class="list-group list-group-flush" style="max-height: 600px; overflow-y: auto;"></div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <div id="view-quiz" style="display:none;">
        <div class="app-card mx-auto" style="max-width: 950px;">
            <div class="card-header-custom d-flex justify-content-between align-items-center sticky-top bg-white" style="z-index: 10;">
                <div>
                    <span class="badge bg-dark" id="q-meta-topic">TOPIC</span>
                    <span class="ms-2 fw-bold text-primary" id="q-meta-title">Test #?</span>
                </div>
                <div class="text-end d-flex align-items-center gap-3">
                    <div class="fs-4 fw-bold font-monospace bg-light px-3 py-1 rounded border shadow-sm text-danger" id="timer">00:00:00</div>
                    <span class="fs-5 fw-bold text-secondary" id="q-meta-counter">1 / 50</span>
                </div>
            </div>
            
            <div class="progress" style="height: 6px; border-radius: 0;">
                <div id="q-progress-bar" class="progress-bar bg-primary" style="width: 0%"></div>
            </div>

            <div class="card-body-custom p-4 p-md-5">
                <div class="mb-4">
                    <h4 id="q-text" class="lh-base mb-3 fw-normal text-dark">...</h4>
                    <div id="q-code"></div>
                </div>

                <div id="q-options-area"></div>

                <div class="d-flex justify-content-between mt-5 pt-3 border-top">
                    <button id="btn-prev" class="btn btn-outline-secondary px-4 rounded-pill" onclick="navStep(-1)">Anterior</button>
                    <button id="btn-next" class="btn btn-primary px-4 rounded-pill" onclick="navStep(1)">Siguiente</button>
                    <button id="btn-finish" class="btn btn-success px-4 rounded-pill fw-bold" onclick="submitExam()" style="display:none;">🏁 Finalizar Examen</button>
                </div>
            </div>
        </div>
    </div>

    <div id="view-results" style="display:none;">
        <div class="app-card">
            <div class="row g-0">
                <div class="col-lg-4 border-end p-4 bg-light">
                    <div class="text-center mb-4 pt-3">
                        <h6 class="text-uppercase text-muted ls-1 fw-bold">Calificación Final</h6>
                        <h1 class="display-2 fw-bold mb-2" id="res-score">0%</h1>
                        <p id="res-msg" class="text-muted fw-bold">Score</p>
                    </div>
                    
                    <div class="card shadow-sm border-0 mb-4 rounded-4">
                        <div class="card-header bg-white fw-bold border-bottom-0 py-3">📊 Rendimiento en este Test</div>
                        <div class="card-body pt-0">
                            <div id="local-stats-container"></div> 
                        </div>
                    </div>

                    <div class="d-grid gap-2 mb-4">
                        <button onclick="window.location.reload()" class="btn btn-dark rounded-pill py-2">🏠 Volver al Inicio</button>
                        <hr>
                        <p class="text-center small text-muted mb-2">Filtros de Revisión:</p>
                        <div class="btn-group w-100" role="group">
                            <button class="btn btn-outline-secondary active" onclick="filterReview('all', this)">Todas</button>
                            <button class="btn btn-outline-success" onclick="filterReview('correct', this)">Correctas</button>
                            <button class="btn btn-outline-danger" onclick="filterReview('wrong', this)">Falladas</button>
                        </div>
                    </div>
                </div>

                <div class="col-lg-8 p-4 bg-white" style="max-height: 85vh; overflow-y: auto;">
                    <h5 class="mb-4 fw-bold border-bottom pb-3">🔎 Revisión Detallada</h5>
                    <div id="review-feed"></div>
                </div>
            </div>
        </div>
    </div>

</div>

<script>
// --- ESTADO GLOBAL ---
let quizData = [];
let curIdx = 0;
let answers = {};
let reviewResults = [];
let timerInterval = null;
let secondsElapsed = 0;
let startTimeISO = "";

// --- INICIALIZACIÓN ---
document.addEventListener('DOMContentLoaded', () => {
    loadDashboard();
    
    // VISIBILITY API (PAUSA AUTOMÁTICA)
    document.addEventListener("visibilitychange", () => {
        const overlay = document.getElementById('pause-overlay');
        const isQuizActive = document.getElementById('view-quiz').style.display === 'block';
        
        if (document.hidden && isQuizActive) {
            clearInterval(timerInterval); 
            overlay.style.display = 'flex'; 
        }
    });
});

function resumeTest() {
    document.getElementById('pause-overlay').style.display = 'none';
    startTimer(); 
}

// --- DASHBOARD FUNCTIONS ---
async function loadDashboard() {
    try {
        const r1 = await fetch('/api/metrics');
        const d1 = await r1.json();
        
        // 1. Chart.js
        if(d1.values.length) {
            new Chart(document.getElementById('mainChart'), {
                type: 'line',
                data: {
                    labels: d1.labels,
                    datasets: [{
                        label: 'Score %',
                        data: d1.values,
                        borderColor: '#dc3545',
                        backgroundColor: 'rgba(220, 53, 69, 0.05)',
                        tension: 0.3,
                        fill: true,
                        pointRadius: 4
                    }]
                },
                options: { plugins: {legend: {display: false}}, scales: {y: {min: 0, max: 100}} }
            });
        }

        // 2. Historial Lista
        const histEl = document.getElementById('history-container');
        histEl.innerHTML = d1.recent_list.map(h => {
            const mins = Math.floor((h.d || 0) / 60);
            return `
            <div class="list-group-item d-flex justify-content-between align-items-center py-3 border-bottom">
                <div>
                    <strong class="text-dark">Test #${h.n}</strong>
                    <br><small class="text-muted">📅 ${h.t.slice(0,10)} • ⏱️ ${mins} min</small>
                </div>
                <div class="text-end">
                    <span class="badge ${h.p >= 70 ? 'bg-success' : 'bg-warning text-dark'} rounded-pill mb-1" style="font-size:0.9em">${h.p}%</span>
                    <br><a class="history-link text-primary small" onclick="viewAttempt(${h.id})">Ver Solución</a>
                </div>
            </div>`;
        }).join('') || '<div class="p-4 text-center text-muted">Aún no hay historial.</div>';

        // 3. GLOBAL STATS RENDER (BARS)
        const globalStatsEl = document.getElementById('global-stats-content');
        const stats = d1.global_stats;
        
        if (Object.keys(stats).length > 0) {
            globalStatsEl.innerHTML = generateStatsHTML(stats);
        }

        // 4. Select Tests
        const r2 = await fetch('/api/get_test_list');
        const d2 = await r2.json();
        const sel = document.getElementById('select-test-id');
        sel.innerHTML = '<option value="">Seleccionar Test...</option>' + 
            d2.all.map(t => `<option value="${t}">${d2.done.includes(t)?'✅ Completado':'⬜ Disponible'} - Test #${t}</option>`).join('');
            
    } catch(e) { console.error("Error loading dashboard", e); }
}

// --- HELPER PARA GENERAR BARRAS DE ESTADÍSTICA (USADO EN GLOBAL Y LOCAL) ---
function generateStatsHTML(statsObj) {
    // Si statsObj tiene formato {topic: {err: X, ok: Y}} (Global)
    // O si tiene formato {topic: {total: X, ok: Y}} (Local - requiere calculo)
    
    return Object.entries(statsObj).map(([topic, data]) => {
        let pctOk, pctErr;
        
        // Detección de formato (Global vs Local)
        if (data.err !== undefined) {
            // Ya viene calculado (Global)
            pctOk = data.ok;
            pctErr = data.err;
        } else {
            // Calcular (Local)
            pctOk = Math.round((data.ok / data.total) * 100);
            pctErr = 100 - pctOk;
        }

        return `
            <div class="topic-stat-row">
                <div class="d-flex justify-content-between small fw-bold mb-1">
                    <span class="text-truncate" style="max-width: 60%;" title="${topic}">${topic}</span>
                    <span>
                        <span class="text-danger me-2">${pctErr}% error</span> 
                        <span class="text-success">${pctOk}% check</span>
                    </span>
                </div>
                <div class="stat-bar-container">
                    <div class="stat-bar-err" style="width: ${pctErr}%"></div>
                    <div class="stat-bar-ok" style="width: ${pctOk}%"></div>
                </div>
            </div>
        `;
    }).join('');
}

// --- LOGICA TEST ---
async function initTest(num) {
    let url = '/api/start_test';
    if(num) url += `?num=${num}`;

    try {
        const r = await fetch(url);
        quizData = await r.json();
        if(quizData.length === 0) return alert("Error: No data available");

        curIdx = 0; 
        answers = {};
        secondsElapsed = 0;
        startTimeISO = new Date().toISOString();
        
        ['view-dashboard', 'view-results'].forEach(v => document.getElementById(v).style.display = 'none');
        document.getElementById('view-quiz').style.display = 'block';
        
        startTimer();
        renderQuestion();
    } catch(e) { alert("Error iniciando test"); }
}

function initSpecificTest() {
    const val = document.getElementById('select-test-id').value;
    if(val) initTest(val);
}

function startTimer() {
    clearInterval(timerInterval);
    timerInterval = setInterval(() => {
        secondsElapsed++;
        const h = Math.floor(secondsElapsed / 3600).toString().padStart(2,'0');
        const m = Math.floor((secondsElapsed % 3600) / 60).toString().padStart(2,'0');
        const s = (secondsElapsed % 60).toString().padStart(2,'0');
        document.getElementById('timer').innerText = `${h}:${m}:${s}`;
    }, 1000);
}

function renderQuestion() {
    const q = quizData[curIdx];
    document.getElementById('q-meta-title').innerText = `Test #${q.test_number}`;
    document.getElementById('q-meta-topic').innerText = q.topic;
    document.getElementById('q-meta-counter').innerText = `${curIdx+1} / ${quizData.length}`;
    document.getElementById('q-progress-bar').style.width = `${((curIdx+1)/quizData.length)*100}%`;
    document.getElementById('q-text').innerText = q.question;
    document.getElementById('q-code').innerHTML = q.code ? `<div class="code-block">${q.code}</div>` : '';
    
    const area = document.getElementById('q-options-area');
    area.innerHTML = '';
    q.options.forEach(([key, txt]) => {
        const btn = document.createElement('div');
        btn.className = `opt-btn ${answers[q.id] === key ? 'selected' : ''}`;
        btn.innerHTML = `<span class="fw-bold me-2 text-primary">${key}.</span> ${txt}`;
        btn.onclick = () => { answers[q.id] = key; renderQuestion(); };
        area.appendChild(btn);
    });

    document.getElementById('btn-prev').disabled = curIdx === 0;
    document.getElementById('btn-next').style.display = curIdx === quizData.length-1 ? 'none' : 'inline-block';
    document.getElementById('btn-finish').style.display = curIdx === quizData.length-1 ? 'inline-block' : 'none';
}

function navStep(n) { curIdx += n; renderQuestion(); }

// --- SUBMIT ---
async function submitExam() {
    if(!confirm("¿Seguro que deseas finalizar el examen?")) return;
    clearInterval(timerInterval);

    const r = await fetch('/api/submit', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ 
            answers: answers, 
            test_number: quizData[0].test_number,
            duration: secondsElapsed,
            start_time: startTimeISO
        })
    });
    const d = await r.json();
    showResults(d);
}

async function viewAttempt(id) {
    const r = await fetch(`/api/get_attempt_details/${id}`);
    if(r.ok) showResults(await r.json());
}

function showResults(data) {
    reviewResults = data.results;
    ['view-dashboard', 'view-quiz'].forEach(v => document.getElementById(v).style.display = 'none');
    document.getElementById('view-results').style.display = 'block';

    const sc = document.getElementById('res-score');
    sc.innerText = `${data.percentage}%`;
    sc.className = `display-2 fw-bold ${data.percentage >= 70 ? 'text-success' : 'text-danger'}`;
    document.getElementById('res-msg').innerText = `Aciertos: ${data.score} / ${data.total || reviewResults.length}`;

    // LÓGICA LOCAL STATS (Reutilizando el diseño del Global)
    const stats = {};
    reviewResults.forEach(r => {
        if(!stats[r.topic]) stats[r.topic] = { total: 0, ok: 0 };
        stats[r.topic].total++;
        if(r.is_correct) stats[r.topic].ok++;
    });

    // Usamos el helper generateStatsHTML para que se vea IGUAL al Dashboard
    document.getElementById('local-stats-container').innerHTML = generateStatsHTML(stats);

    filterReview('all');
}

function filterReview(mode, btn) {
    if(btn) { document.querySelectorAll('#view-results .btn-group button').forEach(b => b.classList.remove('active')); btn.classList.add('active'); }
    const feed = document.getElementById('review-feed');
    feed.innerHTML = '';

    reviewResults.forEach((r, i) => {
        if(mode === 'correct' && !r.is_correct) return;
        if(mode === 'wrong' && r.is_correct) return;
        
        let opts = '';
        if(r.options_snapshot) {
            Object.entries(r.options_snapshot).forEach(([k,v]) => {
                let cls = (k === r.correct) ? 'rev-correct' : (k === r.user && !r.is_correct ? 'rev-wrong' : '');
                opts += `<div class="p-2 mb-1 small rounded border ${cls}"><strong>${k}.</strong> ${v}</div>`;
            });
        }

        const card = document.createElement('div');
        card.className = `app-card p-4 mb-3 border-start border-5 ${r.is_correct ? 'border-success' : 'border-danger'}`;
        card.innerHTML = `
            <div class="d-flex justify-content-between mb-2">
                <span class="badge bg-light text-dark border">${r.topic}</span>
                <span class="fw-bold ${r.is_correct ? 'text-success' : 'text-danger'}">${r.is_correct ? 'CORRECTA' : 'INCORRECTA'}</span>
            </div>
            <h6 class="fw-bold mb-3">${i+1}. ${r.question}</h6>
            ${r.code ? `<div class="code-block">${r.code}</div>` : ''}
            <div class="row mt-3">
                <div class="col-md-7">${opts || '<i class="text-muted">Opciones no disponibles</i>'}</div>
                <div class="col-md-5 bg-light p-3 rounded small">
                    <strong>💡 Explicación:</strong><p class="m-0 mt-1">${r.explanation}</p>
                </div>
            </div>`;
        feed.appendChild(card);
    });
}
</script>
</body>
</html>
"""

if __name__ == '__main__':
    app.run(debug=True, port=5000)
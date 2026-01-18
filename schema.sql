/* schema.sql actualizado */

-- 1. Tabla Maestra de Preguntas
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    test_number INTEGER NOT NULL,  -- <--- AGREGADO: Para agrupar preguntas en exámenes
    topic TEXT NOT NULL,
    question_text TEXT NOT NULL,
    code_snippet TEXT,
    options JSON NOT NULL,
    correct_option TEXT NOT NULL,
    explanation TEXT,
    
    -- Campos de Auditoría / Trazabilidad
    source_batch TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT unique_question UNIQUE (question_text)
);

CREATE INDEX IF NOT EXISTS idx_topic ON questions(topic);
CREATE INDEX IF NOT EXISTS idx_test_num ON questions(test_number); -- Index para el generador

-- 2. Tabla de Historial de Intentos
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    test_number INTEGER, -- <--- AGREGADO: Para saber qué examen se hizo
    score INTEGER NOT NULL,
    total_questions INTEGER NOT NULL,
    percentage REAL NOT NULL,
    details JSON NOT NULL, 
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);
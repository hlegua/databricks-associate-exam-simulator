import sqlite3
import json
import os
import glob
from datetime import datetime

# Configuración de rutas (Lead style: rutas relativas)
DB_PATH = os.path.join('db', 'databricks_exam.db')
DATA_FOLDER = 'data'

def run_etl():
    if not os.path.exists(DB_PATH):
        print("❌ Error: La base de datos no existe. Corre primero init_db.py")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Buscamos todos los .json en la carpeta data/
    json_files = glob.glob(os.path.join(DATA_FOLDER, "*.json"))
    
    if not json_files:
        print(f"⚠️ No se encontraron archivos JSON en {DATA_FOLDER}")
        return

    for file_path in json_files:
        file_name = os.path.basename(file_path)
        
        # --- VALIDACIÓN DE IDEMPOTENCIA ---
        # Verificamos si este archivo ya fue procesado antes
        cursor.execute("SELECT COUNT(1) FROM questions WHERE source_batch = ?", (file_name,))
        if cursor.fetchone()[0] > 0:
            print(f"⏭️  Saltando {file_name}: Ya fue insertado previamente.")
            continue

        # --- CARGA DE DATOS ---
        print(f"📥 Procesando {file_name}...")
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                questions_list = json.load(f)
                
                inserted_count = 0
                for q in questions_list:
                    # SQL con auditoría
                    query = """
                        INSERT INTO questions 
                        (topic, question_text, code_snippet, options, correct_option, explanation, source_batch, test_number, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    
                    values = (
                        q['topic'],
                        q['q'],
                        q.get('code'), # Maneja si no hay snippet
                        json.dumps(q['opts']),
                        q['ans'],
                        q.get('exp'),
                        file_name,
                        q.get('test_number', 1), # Default a Test 1
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    )
                    
                    cursor.execute(query, values)
                    inserted_count += 1
                
                print(f"✅ {file_name} cargado con éxito. ({inserted_count} preguntas)")
        
        except Exception as e:
            print(f"🔥 Error procesando {file_name}: {e}")
            conn.rollback()

    conn.commit()
    conn.close()
    print("\n🏁 Proceso ETL finalizado.")

if __name__ == "__main__":
    run_etl()
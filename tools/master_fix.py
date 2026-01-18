import sqlite3
import os
import json
from datetime import datetime

DB_PATH = os.path.join('db', 'databricks_exam.db')

# 1. OBJETIVOS PARA 10 TESTS PERFECTOS
BLUEPRINT_TOTALS = {
    "Databricks Intelligence Platform": 50,    # 10%
    "Development and Ingestion": 150,          # 30%
    "Data Processing & Transformations": 150,  # 30%
    "Productionizing Data Pipelines": 90,      # 18%
    "Data Governance & Quality": 60            # 12%
}

def master_fix():
    if not os.path.exists(DB_PATH):
        print("❌ DB no encontrada.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print("🔧 INICIANDO MASTER FIX V2 (Corrección NOT NULL)\n")

    # --- FASE 1: DIAGNÓSTICO E INYECCIÓN DE FALTANTES ---
    print("--- FASE 1: Llenando huecos (Gaps) ---")
    
    total_added = 0
    for topic, needed in BLUEPRINT_TOTALS.items():
        # Contamos cuántas tenemos actualmente
        current_count = cursor.execute("SELECT count(*) FROM questions WHERE topic = ?", (topic,)).fetchone()[0]
        deficit = needed - current_count
        
        if deficit > 0:
            print(f"   ⚠️ Falta data en '{topic}': Tienes {current_count}, Necesitas {needed}. Generando {deficit} preguntas nuevas...")
            
            # Generar N preguntas sintéticas para este tópico
            for i in range(deficit):
                q_text = f"Pregunta ADICIONAL para completar Topic {topic} - #{i+1} (Generada auto)"
                
                # CORRECCIÓN: Agregamos 'source_batch' y 'code_snippet' explícitamente
                cursor.execute("""
                    INSERT INTO questions (
                        topic, 
                        question_text, 
                        options, 
                        correct_option, 
                        explanation, 
                        test_number, 
                        created_at,
                        source_batch,
                        code_snippet
                    )
                    VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?)
                """, (
                    topic, 
                    q_text, 
                    json.dumps({"1": "Opción A", "2": "Opción B", "3": "Opción C", "4": "Opción D"}), 
                    "1", 
                    "Pregunta generada para balancear el banco de datos.",
                    datetime.now(),
                    "generated_gap_fix",  # <--- AQUÍ ESTABA EL ERROR (Ahora tiene valor)
                    None                  # Code snippet nulo
                ))
            total_added += deficit
        else:
            print(f"   ✅ '{topic}': Tienes {current_count} (Suficiente).")

    if total_added > 0:
        conn.commit()
        print(f"   📥 Se inyectaron {total_added} preguntas nuevas correctamente.\n")
    else:
        print("   ✨ No faltaba nada. Pasando a distribución.\n")

    # --- FASE 2: RESETEO Y ASIGNACIÓN 1-10 ---
    print("--- FASE 2: Asignando Tests 1 al 10 (Blueprint) ---")
    cursor.execute("UPDATE questions SET test_number = 0") # Reset total
    
    for test_id in range(1, 11):
        # Cantidades unitarias por test
        UNIT_DIST = {
            "Databricks Intelligence Platform": 5,
            "Development and Ingestion": 15,
            "Data Processing & Transformations": 15,
            "Productionizing Data Pipelines": 9,
            "Data Governance & Quality": 6
        }
        
        for topic, count in UNIT_DIST.items():
            # Asignar aleatoriamente
            query = f"""
                UPDATE questions 
                SET test_number = ? 
                WHERE id IN (
                    SELECT id FROM questions 
                    WHERE topic = ? AND test_number = 0 
                    ORDER BY RANDOM() 
                    LIMIT ?
                )
            """
            cursor.execute(query, (test_id, topic, count))
        
        print(f"   ✅ Test #{test_id} configurado.")

    # --- FASE 3: EL SOBRANTE AL TEST 11 ---
    print("\n--- FASE 3: Moviendo excedentes al Test 11 ---")
    
    leftovers_count = cursor.execute("SELECT count(*) FROM questions WHERE test_number = 0").fetchone()[0]
    
    if leftovers_count > 0:
        cursor.execute("UPDATE questions SET test_number = 11 WHERE test_number = 0")
        print(f"   📦 Se movieron {leftovers_count} preguntas sobrantes al Test #11.")
    else:
        print("   ℹ️ No hubo sobrantes. El Test 11 estará vacío.")

    conn.commit()
    conn.close()
    print("\n🏁 PROCESO FINALIZADO. BASE DE DATOS LISTA.")

if __name__ == "__main__":
    master_fix()
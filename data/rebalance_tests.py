import sqlite3
import os
import random

DB_PATH = os.path.join('db', 'databricks_exam.db')

DISTRIBUTION = {
    "Databricks Intelligence Platform": 5,
    "Development and Ingestion": 15,
    "Data Processing & Transformations": 15,
    "Productionizing Data Pipelines": 9,
    "Data Governance & Quality": 6
}

def rebalance_database():
    if not os.path.exists(DB_PATH):
        print("❌ DB no encontrada.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print("⚖️  Iniciando rebalanceo con Fallback Inteligente...")

    # 1. Resetear todo a 0
    cursor.execute("UPDATE questions SET test_number = 0")
    
    # 2. Asignación Estricta (Blueprint)
    for test_id in range(1, 11):
        print(f"   ➤ Armando Test #{test_id} (Fase Estricta)...")
        for topic, count in DISTRIBUTION.items():
            query_ids = "SELECT id FROM questions WHERE topic = ? AND test_number = 0 ORDER BY RANDOM() LIMIT ?"
            rows = cursor.execute(query_ids, (topic, count)).fetchall()
            ids = [r['id'] for r in rows]
            
            if ids:
                placeholders = ','.join(['?'] * len(ids))
                cursor.execute(f"UPDATE questions SET test_number = ? WHERE id IN ({placeholders})", [test_id] + ids)

    # 3. Asignación de Relleno (Fallback) para completar 50 preguntas
    print("\n   🔧 Revisando huecos y rellenando con excedentes...")
    for test_id in range(1, 11):
        # Contar cuántas preguntas tiene este test actualmente
        current_count = cursor.execute("SELECT count(*) FROM questions WHERE test_number = ?", (test_id,)).fetchone()[0]
        missing = 50 - current_count
        
        if missing > 0:
            print(f"      ⚠️ Test #{test_id} tiene {current_count}/50. Rellenando {missing} preguntas con 'leftovers'...")
            # Tomar CUALQUIER pregunta disponible (test_number=0) sin importar el tópico
            # para llegar a 50.
            rows = cursor.execute("SELECT id FROM questions WHERE test_number = 0 ORDER BY RANDOM() LIMIT ?", (missing,)).fetchall()
            ids = [r['id'] for r in rows]
            
            if ids:
                placeholders = ','.join(['?'] * len(ids))
                cursor.execute(f"UPDATE questions SET test_number = ? WHERE id IN ({placeholders})", [test_id] + ids)
        else:
            print(f"      ✅ Test #{test_id} está completo (50/50).")

    # 4. Reporte Final
    final_leftovers = cursor.execute("SELECT count(*) FROM questions WHERE test_number = 0").fetchone()[0]
    conn.commit()
    conn.close()
    
    print("\n✅ Rebalanceo finalizado.")
    print(f"ℹ️  Preguntas que quedaron sin usar en total: {final_leftovers}")

if __name__ == "__main__":
    rebalance_database()
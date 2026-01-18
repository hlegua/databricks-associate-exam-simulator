import sqlite3
import os

DB_PATH = os.path.join('db', 'databricks_exam.db')

# Blueprint Oficial
TARGETS = {
    "Databricks Intelligence Platform": 5,
    "Development and Ingestion": 15,
    "Data Processing & Transformations": 15,
    "Productionizing Data Pipelines": 9,
    "Data Governance & Quality": 6
}

def check_counts():
    if not os.path.exists(DB_PATH):
        print("❌ No DB found.")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print(f"\n{'TOPIC':<40} | {'TOTAL DB':<10} | {'OBJETIVO (10 Tests)':<20} | {'BALANCE':<10}")
    print("-" * 90)
    
    total_have = 0
    total_needed = 500
    
    for topic, per_test in TARGETS.items():
        needed_total = per_test * 10
        count = cursor.execute("SELECT count(*) FROM questions WHERE topic = ?", (topic,)).fetchone()[0]
        balance = count - needed_total
        total_have += count
        
        status = "✅ SOBRAN " + str(balance) if balance >= 0 else f"❌ FALTAN {abs(balance)}"
        print(f"{topic:<40} | {count:<10} | {needed_total:<20} | {status}")

    print("-" * 90)
    print(f"{'TOTAL':<40} | {total_have:<10} | {total_needed:<20} |")

    # Verificar asignación actual
    print("\n--- ESTADO DE LOS TESTS ---")
    for i in range(1, 11):
        c = cursor.execute("SELECT count(*) FROM questions WHERE test_number = ?", (i,)).fetchone()[0]
        print(f"Test #{i}: {c}/50 preguntas {'✅' if c==50 else '⚠️'}")
        
    left = cursor.execute("SELECT count(*) FROM questions WHERE test_number = 0").fetchone()[0]
    print(f"\nPreguntas sin asignar (Test 0): {left}")

    conn.close()

if __name__ == "__main__":
    check_counts()
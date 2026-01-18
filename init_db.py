import sqlite3
import os

# Configuración
DB_FOLDER = 'db'
DB_NAME = 'databricks_exam.db'
DB_PATH = os.path.join(DB_FOLDER, DB_NAME)
SCHEMA_PATH = 'schema.sql'

def initialize_database():
    # 1. Asegurar que existe el directorio /db
    if not os.path.exists(DB_FOLDER):
        os.makedirs(DB_FOLDER)
        print(f"📁 Directorio created: {DB_FOLDER}")

    # 2. Conectar (esto crea el archivo .db si no existe)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 3. Leer y ejecutar DDL
    print("⚙️  Ejecutando DDLs desde schema.sql...")
    with open(SCHEMA_PATH, 'r', encoding='utf-8') as f:
        schema_sql = f.read()
        cursor.executescript(schema_sql)

    conn.commit()
    conn.close()
    print(f"✅ Base de datos lista en: {DB_PATH}")
    print("   Tablas: 'questions' y 'attempts' verificadas.")

if __name__ == "__main__":
    initialize_database()

import sqlite3
conn = sqlite3.connect('data/app.db')
try:
    conn.execute('ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT \"user\"')
    print('Column role added successfully')
except Exception as e:
    print(f'Column may already exist: {e}')
conn.close()

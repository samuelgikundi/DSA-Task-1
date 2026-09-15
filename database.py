import sqlite3

def init_db():
    conn = sqlite3.connect('parking_system.db', check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute('DROP TABLE IF EXISTS parking')
    
    # Added vehicle_type and slot_id columns
    cursor.execute('''
        CREATE TABLE parking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plate_number TEXT NOT NULL,
            vehicle_type TEXT NOT NULL,
            slot_id INTEGER NOT NULL,
            entry_time TIMESTAMP NOT NULL,
            status TEXT DEFAULT 'Parked'
        )
    ''')
    conn.commit()
    return conn
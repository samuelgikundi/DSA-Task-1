from flask import Flask, request, render_template, render_template_string
import sqlite3
import heapq
from datetime import datetime

# Import the database initialization function from our separate file
from database import init_db

app = Flask(__name__)
TOTAL_SLOTS = 100

# Initialize the database connection
db_conn = init_db()

# ==========================================
# 1. MIN-HEAP INITIALIZATION
# ==========================================
# We query the database on startup so our heap accurately reflects real-world availability
cursor = db_conn.cursor()
cursor.execute("SELECT slot_id FROM parking WHERE status='Parked'")
occupied_slots = {row[0] for row in cursor.fetchall()}

# Build the initial list of only the free slots
available_slots_heap = [i for i in range(1, TOTAL_SLOTS + 1) if i not in occupied_slots]
heapq.heapify(available_slots_heap) # Transform the list into a min-heap structure

# ==========================================
# 2. PRICING ALGORITHM
# ==========================================
def calculate_fee(entry_time, exit_time):
    """Calculates parking fee based strictly on the client's tier requirements."""
    duration = exit_time - entry_time
    minutes = duration.total_seconds() / 60
    
    if minutes <= 30:
        return 0
    elif minutes <= 120:  # Up to 2 hours
        return 50
    elif minutes <= 240:  # Up to 4 hours
        return 100
    elif minutes <= 360:  # Up to 6 hours
        return 300
    else:                 # Over 6 hours
        return 500

# ==========================================
# 3. PREMIUM RESPONSE PAGE TEMPLATE
# ==========================================
RESPONSE_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }} - SmartPark</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&display=swap');

        :root {
            --bg-color: #0f172a;
            --card-bg: #1e293b;
            --text-main: #f8fafc;
            --text-muted: #94a3b8;
            --accent-blue: #3b82f6;
            --success: #10b981;
            --error: #ef4444;
            --border-color: #334155;
        }

        body { font-family: 'Plus Jakarta Sans', sans-serif; background-color: var(--bg-color); color: var(--text-main); margin: 0; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
        .card { background: linear-gradient(145deg, var(--card-bg), #151e2e); padding: 40px; border-radius: 20px; box-shadow: 0 20px 40px rgba(0,0,0,0.5); width: 100%; max-width: 450px; text-align: center; border: 1px solid var(--border-color); animation: scaleIn 0.5s cubic-bezier(0.175, 0.885, 0.32, 1.275); }
        @keyframes scaleIn { from { transform: scale(0.9); opacity: 0; } to { transform: scale(1); opacity: 1; } }
        .icon-wrapper { font-size: 64px; margin-bottom: 20px; }
        .success .icon-wrapper { color: var(--success); filter: drop-shadow(0 0 15px rgba(16, 185, 129, 0.3)); }
        .error .icon-wrapper { color: var(--error); filter: drop-shadow(0 0 15px rgba(239, 68, 68, 0.3)); }
        h1 { margin-top: 0; font-size: 28px; font-weight: 800; letter-spacing: -0.5px; }
        .message { font-size: 16px; color: var(--text-muted); margin-bottom: 30px; line-height: 1.5; }
        .receipt { background: #0f172a; padding: 25px; border-radius: 12px; text-align: left; margin-bottom: 30px; border: 1px solid var(--border-color); }
        .receipt p { margin: 12px 0; font-size: 15px; display: flex; justify-content: space-between; border-bottom: 1px dashed var(--border-color); padding-bottom: 12px; color: var(--text-muted);}
        .receipt p:last-child { border-bottom: none; padding-bottom: 0; margin-bottom: 0; }
        .receipt span:last-child { font-family: 'JetBrains Mono', monospace; color: var(--text-main); font-weight: 700; }
        .receipt p:last-child span:last-child { color: var(--accent-blue); font-size: 18px; }
        .btn { display: inline-flex; justify-content: center; align-items: center; gap: 10px; width: 100%; padding: 16px; box-sizing: border-box; background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%); color: white; text-decoration: none; border-radius: 10px; font-weight: 700; transition: all 0.3s ease; font-size: 16px; border: none; box-shadow: 0 4px 15px rgba(59, 130, 246, 0.3);}
        .btn:hover { transform: translateY(-2px); box-shadow: 0 6px 20px rgba(59, 130, 246, 0.5); }
    </style>
</head>
<body>
    <div class="card {{ status_class }}">
        <div class="icon-wrapper">
            {% if status_class == 'success' %}
                <i class="fa-solid fa-circle-check"></i>
            {% else %}
                <i class="fa-solid fa-circle-xmark"></i>
            {% endif %}
        </div>
        
        <h1>{{ title }}</h1>
        <div class="message">{{ message }}</div>
        
        {% if details %}
        <div class="receipt">
            {% for key, value in details.items() %}
                <p><span>{{ key }}</span> <span>{{ value }}</span></p>
            {% endfor %}
        </div>
        {% endif %}
        
        <a href="/" class="btn"><i class="fa-solid fa-arrow-left"></i> Return to Dashboard</a>
    </div>
</body>
</html>
"""

# ==========================================
# 4. APPLICATION ROUTES
# ==========================================
@app.route('/')
def visual_display():
    """Visual display of the parking slots available before entry."""
    # We can get the exact count directly from our heap's length
    available_slots = len(available_slots_heap)
    return render_template('index.html', available_slots=available_slots, total_slots=TOTAL_SLOTS)

@app.route('/entry', methods=['POST'])
def entry():
    """Records vehicles on arrival and assigns the nearest slot."""
    plate_number = request.form['plate_number']
    vehicle_type = request.form.get('vehicle_type', 'Car')
    entry_time = datetime.now()
    
    # Check if lot is full (heap is empty)
    if not available_slots_heap:
        return render_template_string(
            RESPONSE_TEMPLATE, title="Lot Full", status_class="error", 
            message="No available slots at this time.", details=None
        )
    
    cursor = db_conn.cursor()
    cursor.execute("SELECT id FROM parking WHERE plate_number=? AND status='Parked'", (plate_number,))
    if cursor.fetchone():
        return render_template_string(
            RESPONSE_TEMPLATE, title="Entry Denied", status_class="error", 
            message=f"Vehicle {plate_number} is already parked inside.", details=None
        )
    
    # O(log n) pop of the lowest available slot
    assigned_slot = heapq.heappop(available_slots_heap)
    
    cursor.execute(
        "INSERT INTO parking (plate_number, vehicle_type, slot_id, entry_time) VALUES (?, ?, ?, ?)", 
        (plate_number, vehicle_type, assigned_slot, entry_time)
    )
    db_conn.commit()
    
    formatted_time = entry_time.strftime("%I:%M:%S %p")
    
    return render_template_string(
        RESPONSE_TEMPLATE, 
        title="Arrival Recorded", 
        status_class="success", 
        message="Barrier opened. Please proceed to your assigned slot.",
        details={
            "License Plate": plate_number, 
            "Vehicle Type": vehicle_type,
            "Assigned Slot": f"#{assigned_slot}",
            "Time Entered": formatted_time
        }
    )

@app.route('/exit', methods=['POST'])
def exit_vehicle():
    """Calculates fee, updates status, and frees the slot."""
    plate_number = request.form['plate_number']
    exit_time = datetime.now()
    
    cursor = db_conn.cursor()
    cursor.execute("SELECT entry_time, vehicle_type, slot_id FROM parking WHERE plate_number=? AND status='Parked'", (plate_number,))
    record = cursor.fetchone()
    
    if not record:
        return render_template_string(
            RESPONSE_TEMPLATE, title="Exit Failed", status_class="error", 
            message=f"Vehicle {plate_number} not found in the parking lot.", details=None
        )
        
    entry_time = datetime.strptime(record[0], '%Y-%m-%d %H:%M:%S.%f')
    vehicle_type = record[1]
    freed_slot = record[2]
    
    fee = calculate_fee(entry_time, exit_time)
    
    # Calculate exact duration
    duration = exit_time - entry_time
    total_seconds = int(duration.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    duration_str = f"{hours}h {minutes}m {seconds}s"
    
    formatted_entry = entry_time.strftime("%I:%M:%S %p")
    formatted_exit = exit_time.strftime("%I:%M:%S %p")
    
    # Update status to 'Exited'
    cursor.execute("UPDATE parking SET status='Exited' WHERE plate_number=? AND status='Parked'", (plate_number,))
    db_conn.commit()
    
    # O(log n) push the freed slot back onto the heap
    heapq.heappush(available_slots_heap, freed_slot)
    
    receipt_data = {
        "License Plate": plate_number,
        "Vehicle Type": vehicle_type,
        "Slot Cleared": f"#{freed_slot}",
        "Time Entered": formatted_entry,
        "Time Exited": formatted_exit,
        "Duration Spent": duration_str,
        "Amount Due": f"Kshs. {fee}"
    }
    
    return render_template_string(
        RESPONSE_TEMPLATE, 
        title="Payment Successful", 
        status_class="success", 
        message="Barrier opened. Have a safe drive!",
        details=receipt_data
    )

if __name__ == '__main__':
    app.run(debug=True)
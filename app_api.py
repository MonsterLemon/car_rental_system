from flask import Flask, jsonify, request, render_template
import sqlite3
from database import create_tables

app = Flask(__name__)
DB_NAME = "car_rental.db"

DHAKA_STOPPAGES = [
    "Gulshan-2",
    "Banani",
    "Dhanmondi",
    "Uttara Sector 7",
    "Mirpur 10",
    "Motijheel",
    "Badda",
    "Mohammadpur",
    "Farmgate",
    "Bashundhara R/A",
    "Rampura",
    "Shahbagh"
]

create_tables()

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def get_request_role(data=None):
    role = request.headers.get("X-User-Role")
    if not role and isinstance(data, dict):
        role = data.get("role")
    return role

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/stoppages', methods=['GET'])
def get_stoppages():
    return jsonify({"city": "Dhaka", "stoppages": DHAKA_STOPPAGES})

@app.route('/api/login/admin', methods=['POST'])
def admin_login():
    data = request.json or {}
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT Admin_ID, Username, Role FROM Admin WHERE Username = ? AND Password = ?",
        (data.get('username'), data.get('password'))
    )
    admin = cursor.fetchone()
    conn.close()
    if admin:
        return jsonify({
            "status": "success",
            "message": "Login successful",
            "username": admin["Username"],
            "role": admin["Role"]
        })
    return jsonify({"status": "error", "message": "Invalid credentials"}), 401

@app.route('/api/login/customer', methods=['POST'])
def customer_login():
    data = request.json or {}
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM Customer WHERE Email = ? AND Password = ?",
        (data.get('email'), data.get('password'))
    )
    customer = cursor.fetchone()
    conn.close()
    if customer:
        return jsonify({
            "status": "success",
            "customer_id": customer["Customer_ID"],
            "name": customer["First_Name"]
        })
    return jsonify({"status": "error", "message": "Invalid email or password"}), 401

@app.route('/api/signup/customer', methods=['POST'])
def customer_signup():
    data = request.json or {}
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO Customer (First_Name, Last_Name, Email, Password, Phone, Driver_License_Number, Address)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            data['first_name'], data['last_name'], data['email'],
            data['password'], data['phone'], data['license'], data['address']
        ))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Customer registered successfully!"}), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/api/super-admin/users', methods=['POST'])
def create_staff_user():
    data = request.json or {}
    if get_request_role(data) != 'super_admin':
        return jsonify({"status": "error", "message": "Access denied: Only Super Admin can create staff accounts."}), 403

    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    role = data.get('role', 'employee')

    if not username or not password:
        return jsonify({"status": "error", "message": "Username and password are required."}), 400
    if role not in ['employee', 'super_admin']:
        return jsonify({"status": "error", "message": "Invalid role."}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO Admin (Username, Password, Role) VALUES (?, ?, ?)",
            (username, password, role)
        )
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": f"Account '{username}' created with role '{role}'!"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"status": "error", "message": "Username already exists."}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/api/super-admin/users', methods=['GET'])
def list_staff_users():
    if get_request_role() != 'super_admin':
        return jsonify({"status": "error", "message": "Access denied."}), 403
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT Admin_ID, Username, Role FROM Admin ORDER BY Admin_ID ASC")
    users = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(users)

@app.route('/api/admin/cars/all', methods=['GET'])
def get_all_cars_admin():
    if get_request_role() not in ['super_admin', 'employee']:
        return jsonify({"status": "error", "message": "Unauthorized"}), 403
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT c.Car_ID, c.Make, c.Model, c.Year, c.License_Plate, c.Daily_Rate, c.Status, b.Branch_Name
        FROM Car c
        JOIN Branch b ON c.Branch_ID = b.Branch_ID
    ''')
    cars = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(cars)

@app.route('/api/admin/cars/status', methods=['PUT'])
def update_car_status():
    data = request.json or {}
    if get_request_role(data) not in ['super_admin', 'employee']:
        return jsonify({"status": "error", "message": "Unauthorized"}), 403

    car_id = data.get('car_id')
    new_status = data.get('status')
    if new_status not in ['Available', 'Rented', 'Maintenance']:
        return jsonify({"status": "error", "message": "Invalid status value!"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE Car SET Status = ? WHERE Car_ID = ?", (new_status, car_id))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": f"Car ID {car_id} status updated to {new_status}!"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/api/admin/cars', methods=['POST'])
def add_car():
    data = request.json or {}
    if get_request_role(data) != 'super_admin':
        return jsonify({"status": "error", "message": "Limited access: Employees cannot add new cars."}), 403
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO Car (Branch_ID, Make, Model, Year, License_Plate, Daily_Rate, Status)
            VALUES (?, ?, ?, ?, ?, ?, 'Available')
        ''', (
            data['branch_id'], data['make'], data['model'],
            data['year'], data['license_plate'], data['daily_rate']
        ))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Car added successfully!"}), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/api/admin/cars/price', methods=['PUT'])
def update_car_price():
    data = request.json or {}
    if get_request_role(data) != 'super_admin':
        return jsonify({"status": "error", "message": "Limited access: Employees cannot change car prices."}), 403
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE Car SET Daily_Rate = ? WHERE Car_ID = ?", (data['new_rate'], data['car_id']))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Car price updated successfully!"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/api/reports/revenue', methods=['GET'])
def revenue_report():
    if get_request_role() != 'super_admin':
        return jsonify({"status": "error", "message": "Limited access: Only Super Admin can view revenue reports."}), 403
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT
            Rental_Date AS Period,
            COUNT(Rental_ID) AS Total_Rentals,
            SUM(Total_Cost) AS Gross_Revenue
        FROM Rental_Transaction
        GROUP BY Rental_Date
        ORDER BY Rental_Date ASC
    ''')
    daily = [dict(row) for row in cursor.fetchall()]

    cursor.execute('''
        SELECT
            strftime('%Y-W%W', Rental_Date) AS Period,
            COUNT(Rental_ID) AS Total_Rentals,
            SUM(Total_Cost) AS Gross_Revenue
        FROM Rental_Transaction
        GROUP BY Period
        ORDER BY Period ASC
    ''')
    weekly = [dict(row) for row in cursor.fetchall()]

    cursor.execute('''
        SELECT
            strftime('%Y-%m', Rental_Date) AS Rental_Month,
            COUNT(Rental_ID) AS Total_Rentals,
            SUM(Total_Cost) AS Gross_Revenue
        FROM Rental_Transaction
        GROUP BY Rental_Month
        ORDER BY Rental_Month DESC
    ''')
    monthly = [dict(row) for row in cursor.fetchall()]

    conn.close()
    return jsonify({
        "daily": daily,
        "weekly": weekly,
        "monthly": monthly
    })

@app.route('/api/cars/available', methods=['GET'])
def get_available_cars():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT c.Car_ID, c.Make, c.Model, c.Year, c.License_Plate, c.Daily_Rate, b.Branch_Name
        FROM Car c
        JOIN Branch b ON c.Branch_ID = b.Branch_ID
        WHERE c.Status = 'Available'
    ''')
    cars = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(cars)

@app.route('/api/rentals', methods=['POST'])
def rent_car():
    data = request.json or {}
    pickup_stoppage = (data.get('pickup_stoppage') or '').strip()
    if pickup_stoppage not in DHAKA_STOPPAGES:
        return jsonify({
            "status": "error",
            "message": "Invalid pickup location. Please select an approved Dhaka stoppage."
        }), 400

    try:
        days = int(data.get('days', 0))
        if days <= 0:
            return jsonify({"status": "error", "message": "Rental days must be greater than 0."}), 400

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT Daily_Rate, Status FROM Car WHERE Car_ID = ?", (data['car_id'],))
        car = cursor.fetchone()
        if not car or car['Status'] != 'Available':
            conn.close()
            return jsonify({"status": "error", "message": "Car not available!"}), 400

        total_cost = car['Daily_Rate'] * days
        cursor.execute('''
            INSERT INTO Rental_Transaction (Car_ID, Customer_ID, Pickup_Stoppage, Rental_Date, Return_Date, Total_Cost, Payment_Status)
            VALUES (?, ?, ?, ?, ?, ?, 'Paid')
        ''', (
            data['car_id'], data['customer_id'], pickup_stoppage,
            data['rental_date'], data['return_date'], total_cost
        ))

        cursor.execute("UPDATE Car SET Status = 'Rented' WHERE Car_ID = ?", (data['car_id'],))
        conn.commit()
        conn.close()
        return jsonify({
            "status": "success",
            "total_cost": total_cost,
            "pickup_stoppage": pickup_stoppage
        }), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
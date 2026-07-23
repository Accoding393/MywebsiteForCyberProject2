from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_session'
DB_NAME = "college.db"

# --- Database Setup & Initialization ---
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT, subject TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS marks (student_id INTEGER, subject TEXT, marks INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS salary (faculty_id INTEGER, amount INTEGER, paid_status TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO users (username, password, role, subject) VALUES (?, ?, ?, ?)", 
                  ('Hodofca', generate_password_hash('Akshay@123'), 'hod', None))
        
        c.execute("INSERT INTO users (username, password, role, subject) VALUES (?, ?, ?, ?)", 
                  ('NirmaFc', generate_password_hash('Akshay@110'), 'faculty', 'Math'))
        c.execute("INSERT INTO users (username, password, role, subject) VALUES (?, ?, ?, ?)", 
                  ('BirmaFc', generate_password_hash('Akshay@111'), 'faculty', 'Science'))
        
        c.execute("INSERT INTO users (username, password, role, subject) VALUES (?, ?, ?, ?)", 
                  ('Akshay', generate_password_hash('Akshay@001'), 'student', None))
        c.execute("INSERT INTO users (username, password, role, subject) VALUES (?, ?, ?, ?)", 
                  ('Vinay', generate_password_hash('Akshay@002'), 'student', None))
        c.execute("INSERT INTO users (username, password, role, subject) VALUES (?, ?, ?, ?)", 
                  ('Mohit', generate_password_hash('Akshay@003'), 'student', None))
        
        marks_data = [
            (4, 'Math', 85), (4, 'Science', 90),
            (5, 'Math', 78), (5, 'Science', 88),
            (6, 'Math', 92), (6, 'Science', 81)
        ]
        c.executemany("INSERT INTO marks VALUES (?, ?, ?)", marks_data)

        salary_data = [(2, 50000, 'Pending'), (3, 52000, 'Pending')]
        c.executemany("INSERT INTO salary VALUES (?, ?, ?)", salary_data)
        
        conn.commit()
    conn.close()

# --- Routes ---
# --- Prevent Browser Caching for Security ---
@app.after_request
def add_header(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['subject'] = user['subject']
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'error')
            
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    role = session['role']
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    data = {}
    
    if role == 'hod':
        data['all_marks'] = conn.execute("SELECT u.username, m.subject, m.marks FROM marks m JOIN users u ON m.student_id = u.id").fetchall()
        data['salaries'] = conn.execute("SELECT u.id as faculty_id, u.username, s.amount, s.paid_status FROM salary s JOIN users u ON s.faculty_id = u.id").fetchall()
        
    elif role == 'faculty':
        subject = session['subject']
        data['my_students'] = conn.execute("SELECT u.username, m.marks FROM marks m JOIN users u ON m.student_id = u.id WHERE m.subject = ?", (subject,)).fetchall()
        data['my_salary'] = conn.execute("SELECT amount, paid_status FROM salary WHERE faculty_id = ?", (session['user_id'],)).fetchone()
        # Fetch all students so faculty can assign marks to new students from a dropdown
        data['all_students'] = conn.execute("SELECT id, username FROM users WHERE role = 'student'").fetchall()
        
    elif role == 'student':
        data['my_marks'] = conn.execute("SELECT subject, marks FROM marks WHERE student_id = ?", (session['user_id'],)).fetchall()

    conn.close()
    return render_template('dashboard.html', role=role, data=data)

@app.route('/pay_salary/<int:faculty_id>', methods=['POST'])
def pay_salary(faculty_id):
    if session.get('role') != 'hod':
        return "Unauthorized Access", 403

    conn = sqlite3.connect(DB_NAME)
    conn.execute("UPDATE salary SET paid_status = 'Paid' WHERE faculty_id = ?", (faculty_id,))
    conn.commit()
    conn.close()
    
    flash('Salary sent successfully!', 'success')
    return redirect(url_for('dashboard'))

# --- NEW: Route for HOD to register users ---
@app.route('/register_user', methods=['POST'])
def register_user():
    if session.get('role') != 'hod':
        return "Unauthorized Access", 403

    user_type = request.form['user_type']
    username = request.form['username']
    password = generate_password_hash(request.form['password'])

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    try:
        if user_type == 'student':
            c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, 'student')", (username, password))
            flash(f"Student {username} registered successfully!", "success")
            
        elif user_type == 'faculty':
            subject = request.form['subject']
            salary = request.form['salary']
            c.execute("INSERT INTO users (username, password, role, subject) VALUES (?, ?, 'faculty', ?)", (username, password, subject))
            faculty_id = c.lastrowid
            c.execute("INSERT INTO salary (faculty_id, amount, paid_status) VALUES (?, ?, 'Pending')", (faculty_id, salary))
            flash(f"Faculty {username} registered successfully!", "success")
            
        conn.commit()
    except sqlite3.IntegrityError:
        flash(f"Error: Username '{username}' already exists!", "error")

    conn.close()
    return redirect(url_for('dashboard'))

# --- NEW: Route for Faculty to Add/Update Marks ---
@app.route('/update_marks', methods=['POST'])
def update_marks():
    if session.get('role') != 'faculty':
        return "Unauthorized Access", 403

    student_id = request.form['student_id']
    marks = request.form['marks']
    subject = session.get('subject')

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # Check if marks already exist to either Update or Insert
    existing = c.execute("SELECT * FROM marks WHERE student_id = ? AND subject = ?", (student_id, subject)).fetchone()
    if existing:
        c.execute("UPDATE marks SET marks = ? WHERE student_id = ? AND subject = ?", (marks, student_id, subject))
        flash("Marks updated successfully!", "success")
    else:
        c.execute("INSERT INTO marks (student_id, subject, marks) VALUES (?, ?, ?)", (student_id, subject, marks))
        flash("Marks added successfully!", "success")

    conn.commit()
    conn.close()
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    if not os.path.exists(DB_NAME):
        init_db()
    app.run(host='0.0.0.0',debug=True)

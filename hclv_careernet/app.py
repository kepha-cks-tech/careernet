# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, make_response
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import json
import logic
import io
from openpyxl import Workbook

app = Flask(__name__)
app.config['SECRET_KEY'] = 'hclv-careernet-secret'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hclv.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# --- DATABASE MODELS ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))
    role = db.Column(db.String(20)) # Admin or CareersMaster

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150))
    gender = db.Column(db.String(1))
    combination = db.Column(db.String(10))
    o_level_json = db.Column(db.Text) # {Subject: Grade}
    a_level_json = db.Column(db.Text) # {Subject: Grade}
    subsidiaries = db.Column(db.Integer, default=0) # Count of passed subsidiaries

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- ROUTES ---

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials')
            
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    students = Student.query.all()
    return render_template('dashboard.html', students=students, user=current_user)

@app.route('/student/add', methods=['GET', 'POST'])
@login_required
def add_student():
    if request.method == 'POST':
        name = request.form.get('name')
        gender = request.form.get('gender')
        combination = request.form.get('combination')
        subs = int(request.form.get('subsidiaries', 0))
        
        # Collect O-Levels
        o_subs = request.form.getlist('o_sub')
        o_grades = request.form.getlist('o_grade')
        o_data = {o_subs[i]: o_grades[i] for i in range(len(o_subs)) if o_subs[i]}
        
        # Collect A-Levels
        a_subs = request.form.getlist('a_sub')
        a_grades = request.form.getlist('a_grade')
        a_data = {a_subs[i]: a_grades[i] for i in range(len(a_subs)) if a_subs[i]}
        
        student = Student(
            name=name, gender=gender, combination=combination,
            o_level_json=json.dumps(o_data), 
            a_level_json=json.dumps(a_data),
            subsidiaries=subs
        )
        db.session.add(student)
        db.session.commit()
        return redirect(url_for('dashboard'))
        
    return render_template('add_student.html')

@app.route('/analyze/<int:student_id>')
@login_required
def analyze(student_id):
    student = Student.query.get(student_id)
    
    # Prepare Data for Logic Engine
    s_data = {
        'a_levels': json.loads(student.a_level_json),
        'o_levels': json.loads(student.o_level_json),
        'gender': student.gender,
        'subs': student.subsidiaries
    }
    
    # Run Engine
    report, o_bonus = logic.get_student_report(s_data)
    
    return render_template('analysis.html', 
                           student=student, 
                           report=report, 
                           o_bonus=o_bonus)

@app.route('/predict/<int:student_id>/<course_code>')
@login_required
def predict(student_id, course_code):
    student = Student.query.get(student_id)
    s_data = {
        'a_levels': json.loads(student.a_level_json),
        'o_levels': json.loads(student.o_level_json),
        'gender': student.gender,
        'subs': student.subsidiaries
    }
    
    prediction = logic.predict_requirements(s_data, course_code)
    return render_template('analysis.html', student=student, prediction=prediction, course_code=course_code)

@app.route('/export/<int:student_id>')
@login_required
def export_report(student_id):
    # Excel Export Logic
    student = Student.query.get(student_id)
    s_data = {
        'a_levels': json.loads(student.a_level_json),
        'o_levels': json.loads(student.o_level_json),
        'gender': student.gender,
        'subs': student.subsidiaries
    }
    report, o_bonus = logic.get_student_report(s_data)

    wb = Workbook()
    ws = wb.active
    ws.title = "Career Report"
    
    ws.append(['HCLV CareerNet Report'])
    ws.append(['Student Name', student.name])
    ws.append(['Gender', student.gender])
    ws.append(['O-Level Bonus', o_bonus])
    ws.append([])
    ws.append(['Course', 'Code', 'Weight', 'Cutoff', 'Status'])
    
    for r in report:
        ws.append([r['course'], r['code'], r['weight'], r['cutoff'], r['status']])

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    
    response = make_response(output.getvalue())
    response.headers['Content-Disposition'] = f'attachment; filename={student.name}_report.xlsx'
    response.headers['Content-type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    return response

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# --- INITIALIZATION ---
def create_initial_user():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            hashed_pw = generate_password_hash('admin123', method='scrypt')
            admin = User(username='admin', password=hashed_pw, role='Admin')
            db.session.add(admin)
            db.session.commit()

if __name__ == '__main__':
    create_initial_user()
    app.run(debug=True)
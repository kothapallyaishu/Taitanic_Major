from flask import Flask, render_template, request, redirect, url_for, session
import mysql.connector
import pandas as pd
import joblib

app = Flask(__name__)
app.secret_key = "secret123"

# ------------------ DB CONNECTION ------------------
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="root",
        database="titanic",
        charset='utf8',
        port=3307
    )

# ------------------ ENCODING ------------------
def encode_sex(sex):
    if isinstance(sex, str):
        return 1 if sex.lower() == "female" else 0
    return 0

def encode_embarked(port):
    if isinstance(port, str):
        port = port.upper()
        if port == "S":
            return 0
        elif port == "C":
            return 1
        else:
            return 2
    return 0

def encode_title(title):
    if isinstance(title, str):
        title = title.lower()
        if title == "mr":
            return 0
        elif title == "miss":
            return 1
        elif title == "mrs":
            return 2
        else:
            return 3
    return 0

# ------------------ LOAD MODEL ------------------
model = joblib.load("titanic_model.pkl")

# ------------------ HOME ------------------
@app.route('/')
def index():
    return render_template('index.html')

# ------------------ USER DASHBOARD ------------------
@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

# ------------------ PREDICT ------------------
@app.route('/predict', methods=['POST'])
def predict():

    data = {
        "PassengerId": int(request.form.get('PassengerId', 0)),
        "Pclass": int(request.form.get('Pclass', 3)),
        "Name": request.form.get('Name', ''),
        "Sex": request.form.get('Sex', 'male'),
        "Age": float(request.form.get('Age', 30)),
        "SibSp": int(request.form.get('SibSp', 0)),
        "Parch": int(request.form.get('Parch', 0)),
        "Ticket": request.form.get('Ticket', ''),
        "Fare": float(request.form.get('Fare', 0)),
        "Cabin": request.form.get('Cabin', ''),
        "Embarked": request.form.get('Embarked', 'S')
    }

    df = pd.DataFrame([data])

    # Feature Engineering
    df["Title"] = df["Name"].str.extract(r' ([A-Za-z]+)\.', expand=False)
    df["FamilySize"] = df["SibSp"] + df["Parch"] + 1
    df["IsAlone"] = (df["FamilySize"] == 1).astype(int)
    df["FareBand"] = pd.cut(df["Fare"], bins=4, labels=False)

    df = df.drop(columns=["Name", "Ticket", "Cabin"], errors='ignore')

    # Fill missing
    df["Age"] = df["Age"].fillna(30)
    df["Embarked"] = df["Embarked"].fillna("S")
    df["Sex"] = df["Sex"].fillna("male")
    df["Title"] = df["Title"].fillna("mr")

    # Encoding
    df["Sex"] = df["Sex"].apply(encode_sex)
    df["Embarked"] = df["Embarked"].apply(encode_embarked)
    df["Title"] = df["Title"].apply(encode_title)

    # Prediction
    pred = model.predict(df)[0]
    prob = model.predict_proba(df)[0][1]
    percent = round(prob * 100, 2)

    result = "Survived ✅" if pred == 1 else "Not Survived ❌"

    # ✅ REASONS (INSIDE FUNCTION)
    reasons = []

    if data["Sex"] == "female":
        reasons.append("Female passengers had higher survival chances")
    else:
        reasons.append("Male passengers had lower survival chances")

    if data["Pclass"] == 1:
        reasons.append("First class passengers had better safety access")
    elif data["Pclass"] == 3:
        reasons.append("Third class passengers had limited access")

    if data["Age"] < 15:
        reasons.append("Children were prioritized")
    elif data["Age"] > 50:
        reasons.append("Older age reduces survival chances")

    if data["Fare"] > 50:
        reasons.append("Higher fare indicates better class")

    reason_text = " | ".join(reasons)

    return render_template(
        "result.html",
        result=result,
        percent=percent,
        reason=reason_text
    )

# ------------------ REGISTER ------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None

    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm = request.form.get('confirm_password')

        if password != confirm:
            error = "Passwords do not match ❌"
        else:
            try:
                conn = get_db_connection()
                cursor = conn.cursor()

                cursor.execute(
                    "INSERT INTO register(username, email, password) VALUES (%s, %s, %s)",
                    (username, email, password)
                )

                conn.commit()
                cursor.close()
                conn.close()

                return redirect(url_for('login'))

            except Exception as err:
                error = str(err)

    return render_template('register.html', error=error)

# ------------------ LOGIN ------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM register WHERE username=%s AND password=%s",
            (username, password)
        )

        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if user:
            return redirect(url_for('dashboard'))
        else:
            error = "Invalid username or password ❌"

    return render_template('login.html', error=error)

# ------------------ ADMIN LOGIN ------------------
@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():

    if session.get('admin'):
        return redirect(url_for('admin_dashboard'))

    error = None

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if username == "admin" and password == "admin123":
            session['admin'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            error = "Invalid Admin Credentials ❌"

    return render_template('admin_login.html', error=error)

# ------------------ ADMIN DASHBOARD ------------------
@app.route('/admin', methods=['GET', 'POST'])
def admin_dashboard():

    if not session.get('admin'):
        return redirect(url_for('admin_login'))

    conn = get_db_connection()
    cursor = conn.cursor()

    search = request.form.get('search')

    if search:
        cursor.execute("""
            SELECT username, email 
            FROM register 
            WHERE username LIKE %s OR email LIKE %s
        """, (f"%{search}%", f"%{search}%"))
    else:
        cursor.execute("SELECT username, email FROM register")

    users = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) FROM register")
    total_users = cursor.fetchone()[0]

    cursor.close()
    conn.close()

    return render_template(
        'admin.html',
        users=users,
        total_users=total_users
    )

# ------------------ DELETE USER ------------------
@app.route('/delete_user/<username>')
def delete_user(username):

    if not session.get('admin'):
        return redirect(url_for('admin_login'))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM register WHERE username = %s", (username,))
    conn.commit()

    cursor.close()
    conn.close()

    return redirect(url_for('admin_dashboard'))

# ------------------ ADMIN LOGOUT ------------------
@app.route('/admin_logout')
def admin_logout():
    session.pop('admin', None)
    return redirect(url_for('index'))  # ✅ back to home

# ------------------ RUN ------------------
if __name__ == "__main__":
    app.run(debug=True)
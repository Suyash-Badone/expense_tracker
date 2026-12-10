import sqlite3
from flask import Flask, render_template, request, redirect, session, flash, jsonify, g, Response
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd

app = Flask(__name__)
app.secret_key = "change-this-to-any-random-text"   # needed for sessions
DB = "expenses.db"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row          # lets us use row["name"]
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        );
    """)
    db.commit()
    db.close()


# ---------- auth ----------
@app.route("/")
def home():
    return redirect("/dashboard" if "user_id" in session else "/login")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        if len(username) < 3 or len(password) < 6:
            flash("Username needs 3+ characters and password 6+ characters.")
            return redirect("/signup")
        try:
            get_db().execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, generate_password_hash(password)),   # never store plain passwords
            )
            get_db().commit()
        except sqlite3.IntegrityError:
            flash("That username is already taken.")
            return redirect("/signup")
        flash("Account created. Please log in.")
        return redirect("/login")
    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = get_db().execute(
            "SELECT * FROM users WHERE username = ?", (request.form["username"].strip(),)
        ).fetchone()
        if user and check_password_hash(user["password_hash"], request.form["password"]):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect("/dashboard")
        flash("Wrong username or password.")
        return redirect("/login")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ---------- expenses (CRUD) ----------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")
    category = request.args.get("category", "All")      # e.g. /dashboard?category=Food
    if category == "All":
        rows = get_db().execute(
            "SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC, id DESC",
            (session["user_id"],),
        ).fetchall()
    else:
        rows = get_db().execute(
            "SELECT * FROM expenses WHERE user_id = ? AND category = ? ORDER BY date DESC, id DESC",
            (session["user_id"], category),
        ).fetchall()
    total = sum(r["amount"] for r in rows)
    return render_template("dashboard.html", expenses=rows, total=total, selected=category)


@app.route("/add", methods=["POST"])
def add():
    if "user_id" not in session:
        return redirect("/login")
    try:
        amount = float(request.form["amount"])
        if amount <= 0:
            raise ValueError
    except ValueError:
        flash("Amount must be a positive number.")
        return redirect("/dashboard")
    get_db().execute(
        "INSERT INTO expenses (user_id, title, amount, category, date) VALUES (?, ?, ?, ?, ?)",
        (session["user_id"], request.form["title"].strip(), amount,
         request.form["category"], request.form["date"]),
    )
    get_db().commit()
    return redirect("/dashboard")


# ---------- download all expenses as CSV ----------
@app.route("/download")
def download():
    if "user_id" not in session:
        return redirect("/login")
    df = pd.read_sql_query(
        "SELECT title, amount, category, date FROM expenses WHERE user_id = ? ORDER BY date",
        get_db(), params=(session["user_id"],),
    )
    return Response(
        df.to_csv(index=False),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=expenses.csv"},
    )


# ---------- data analysis API (pandas) ----------
@app.route("/api/summary")
def summary():
    if "user_id" not in session:
        return jsonify({"error": "login required"}), 401
    df = pd.read_sql_query(
        "SELECT amount, category, date FROM expenses WHERE user_id = ?",
        get_db(), params=(session["user_id"],),
    )
    if df.empty:
        return jsonify({"categories": [], "category_totals": [], "months": [], "month_totals": []})
    df["month"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m")
    by_category = df.groupby("category")["amount"].sum().round(2)
    by_month = df.groupby("month")["amount"].sum().round(2).sort_index()
    return jsonify({
        "categories": by_category.index.tolist(),
        "category_totals": by_category.tolist(),
        "months": by_month.index.tolist(),
        "month_totals": by_month.tolist(),
    })


if __name__ == "__main__":
    init_db()
    app.run(debug=True)

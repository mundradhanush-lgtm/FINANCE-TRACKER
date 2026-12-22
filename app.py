from flask import Flask, render_template, request, redirect, url_for
from werkzeug.security import generate_password_hash
import sqlite3
import os

app=Flask(__name__)
database_path=os.path.join(app.root_path, "finance.db")

@app.route("/")
def index():
    return render_template("index.html")
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method=="POST":
        email=request.form.get("email", "").strip().lower()
        mobile=request.form.get("mobile", "").strip()
        password=request.form.get("password", "")

        if(not email):
            return render_template(
                "signup.html",
                error="Please enter your email."
)
        if(len(password)<8):
            return render_template(
                "signup.html",
                error="Please enter a password of at least 8 characters."
            )
        if(not email and len(password)<8):
            return render_template(
                "signup.html",
                error="Please enter your email and password which should at least of 8 characters."
            )
        connection=sqlite3.connect(database_path)
        cursor=connection.cursor()
        try:
            cursor.execute(
                "SELECT id FROM users WHERE email=?",
                (email,)
            )
            user=cursor.fetchone()
            if(user):
                return render_template(
                    "signup.html",
                    error="This email is already registered."
                )
            password_hash=generate_password_hash(password)
            cursor.execute(
                """
                INSERT INTO users(email, mobile, password_hash, email_verified)
                VALUES(?, ?, ?, ?)
                """,
                (email, mobile, password_hash, 0)
            )
            connection.commit()
        except sqlite3.IntegrityError:
            connection.rollback()
            return render_template(
                "signup.html",
                error="This email is already registered."
            )
        finally:
            connection.close()
        return redirect(url_for("email_verification"))
    return render_template("signup.html")

@app.route("/email_verification")
def email_verification():
    return render_template("email_verification.html")
@app.route("/login")
def login():
    return render_template("login.html")
@app.route("/profile_setup_1of3")
def profile_setup_1of3():
    return render_template("profile_setup_1of3.html")
@app.route("/profile_setup_2of3")
def profile_setup_2of3():
    return render_template("profile_setup_2of3.html")
@app.route("/profile_setup_3of3")
def profile_setup_3of3():
    return render_template("profile_setup_3of3.html")
@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")
@app.route("/assets")
def assets():
    return render_template("assets.html")
@app.route("/history")
def history():
    return render_template("history.html")
@app.route("/asset_manager")
def asset_manager():
    return render_template("asset_manager.html")
@app.route("/add_asset")
def add_asset():
    return render_template("add_asset.html")
@app.route("/add_income")
def add_income():
    return render_template("add_income.html")
@app.route("/add_expenses")
def add_expenses():
    return render_template("add_expenses.html")
@app.route("/edit")
def edit():
    return render_template("edit.html")
@app.route("/forgot_password")
def forgot_password():
    return render_template("forgot_password.html")
if(__name__=="__main__"):
    app.run()
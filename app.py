from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from email.message import EmailMessage
import sqlite3
import os
import secrets
import smtplib
import ssl
import time

load_dotenv()

app=Flask(__name__)
app.secret_key=os.environ["SECRET_KEY"]

database_path=os.path.join(app.root_path, "finance.db")


def send_verification_email(email, code):
    message=EmailMessage()
    message["Subject"]="Finance Tracker verification code"
    message["From"]=os.environ["GMAIL_EMAIL"]
    message["To"]=email

    message.set_content(
        f"Your Finance Tracker verification code is {code}.\n"
        "This code expires in 10 minutes."
    )

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
        server.starttls(context=ssl.create_default_context())
        server.login(
            os.environ["GMAIL_EMAIL"],
            os.environ["GMAIL_APP_PASSWORD"]
        )
        server.send_message(message)


def create_verification_code():
    return f"{secrets.randbelow(1000000):06d}"


def send_new_code():
    user_id=session.get("pending_user_id")

    if(not user_id):
        return render_template(
            "email_verification.html",
            email="",
            error="Your verification session has ended. Please log in or start signup again."
        )

    connection=sqlite3.connect(database_path)
    cursor=connection.cursor()

    try:
        cursor.execute(
            """
            SELECT email, email_verified, verification_sent_at
            FROM users WHERE id=?
            """,
            (user_id,)
        )

        user=cursor.fetchone()

        if(not user or user[1]==1):
            return redirect(url_for("login"))

        now=int(time.time())

        if(user[2] and now-user[2]<60):
            return render_template(
                "email_verification.html",
                email=user[0],
                error="Please wait one minute before requesting another code."
            )

        code=create_verification_code()
        code_hash=generate_password_hash(code)

        cursor.execute(
            """
            UPDATE users
            SET verification_code_hash=?,
                verification_expires=?,
                verification_attempts=0,
                verification_sent_at=?
            WHERE id=?
            """,
            (code_hash, str(now+600), now, user_id)
        )

        connection.commit()

        try:
            send_verification_email(user[0], code)

        except (smtplib.SMTPException, OSError) as error:
            print("Email error:", type(error).__name__)
            print("SMTP status:", getattr(error, "smtp_code", "Unavailable"))

            return render_template(
                "email_verification.html",
                email=user[0],
                error="Email could not be sent. Please try again after a minute."
            )

        return redirect(url_for("email_verification"))

    finally:
        connection.close()


@app.route("/")
def index():
    return render_template("index.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if(request.method=="POST"):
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
                error="Password must have at least 8 characters."
            )

        connection=sqlite3.connect(database_path)
        cursor=connection.cursor()

        try:
            cursor.execute(
                "SELECT id, password_hash, email_verified FROM users WHERE email=?",
                (email,)
            )

            user=cursor.fetchone()

            if(user):
                if(user[2]==1 or not check_password_hash(user[1], password)):
                    return render_template(
                        "signup.html",
                        error="This email is already registered."
                    )

                user_id=user[0]

            else:
                password_hash=generate_password_hash(password)

                cursor.execute(
                    """
                    INSERT INTO users(email, mobile, password_hash, email_verified)
                    VALUES(?, ?, ?, 0)
                    """,
                    (email, mobile, password_hash)
                )

                user_id=cursor.lastrowid
                connection.commit()

            session.clear()
            session["pending_user_id"]=user_id

        except sqlite3.IntegrityError:
            connection.rollback()
            return render_template(
                "signup.html",
                error="This email is already registered."
            )

        finally:
            connection.close()

        return send_new_code()

    return render_template("signup.html")


@app.route("/email_verification", methods=["GET", "POST"])
def email_verification():
    user_id=session.get("pending_user_id")

    if(not user_id):
        return redirect(url_for("signup"))

    connection=sqlite3.connect(database_path)
    cursor=connection.cursor()

    try:
        cursor.execute(
            """
            SELECT email, verification_code_hash, verification_expires,
                   verification_attempts, email_verified
            FROM users WHERE id=?
            """,
            (user_id,)
        )

        user=cursor.fetchone()

        if(not user or user[4]==1):
            return redirect(url_for("login"))

        email=user[0]

        if(request.method=="POST"):
            code=request.form.get("verification", "").strip()

            if(not user[1] or not user[2] or int(time.time())>=int(user[2])):
                return render_template(
                    "email_verification.html",
                    email=email,
                    error="This code has expired. Request a new one."
                )

            elif(user[3]>=5):
                return render_template(
                    "email_verification.html",
                    email=email,
                    error="Too many attempts. Request a new code."
                )

            elif(not check_password_hash(user[1], code)):
                cursor.execute(
                    "UPDATE users SET verification_attempts=verification_attempts+1 WHERE id=?",
                    (user_id,)
                )

                connection.commit()

                return render_template(
                    "email_verification.html",
                    email=email,
                    error="Incorrect verification code."
                )

            else:
                cursor.execute(
                    """
                    UPDATE users
                    SET email_verified=1,
                        verification_code_hash=NULL,
                        verification_expires=NULL,
                        verification_attempts=0
                    WHERE id=?
                    """,
                    (user_id,)
                )

                connection.commit()
                session["user_id"]=user_id
                session.pop("pending_user_id", None)

                return redirect(url_for("profile_setup_1of3"))

        return render_template("email_verification.html", email=email)

    finally:
        connection.close()

@app.route("/resend_code", methods=["POST"])
def resend_code():
    return send_new_code()

@app.route("/login")
def login():
    return render_template("login.html")

@app.route("/profile_setup_1of3", methods=["GET", "POST"])
def profile_setup_1of3():
    user_id=session.get("user_id")

    if(not user_id):
        return redirect(url_for("login"))

    if(request.method=="POST"):
        work_type=request.form.get("work_type", "").strip()
        currency=request.form.get("currency", "").strip()
        monthly_income=request.form.get("monthly_income", "").strip()

        allowed_work_types=[
            "student",
            "employed",
            "self_employed",
            "business_owner",
            "other"
        ]

        allowed_currencies=["INR", "USD", "GBP", "EUR"]

        if(work_type not in allowed_work_types):
            return render_template(
                "profile_setup_1of3.html",
                error="Please choose your work type."
            )

        if(currency not in allowed_currencies):
            return render_template(
                "profile_setup_1of3.html",
                error="Please choose a currency."
            )

        try:
            monthly_income=float(monthly_income)
        except ValueError:
            return render_template(
                "profile_setup_1of3.html",
                error="Please enter a valid monthly income."
            )

        if(monthly_income<0):
            return render_template(
                "profile_setup_1of3.html",
                error="Monthly income cannot be below zero."
            )

        connection=sqlite3.connect(database_path)
        cursor=connection.cursor()

        try:
            cursor.execute(
                """
                UPDATE users
                SET work_type=?, currency=?, monthly_income=?
                WHERE id=?
                """,
                (work_type, currency, monthly_income, user_id)
            )
            connection.commit()
        finally:
            connection.close()

        return redirect(url_for("profile_setup_2of3"))

    return render_template("profile_setup_1of3.html")

@app.route("/profile_setup_2of3", methods=["GET", "POST"])
def profile_setup_2of3():
    user_id=session.get("user_id")

    if(not user_id):
        return redirect(url_for("login"))

    connection=sqlite3.connect(database_path)
    cursor=connection.cursor()

    try:
        cursor.execute(
            "SELECT currency FROM users WHERE id=?",
            (user_id,)
        )
        user=cursor.fetchone()

        if(not user):
            return redirect(url_for("login"))

        currency=user[0] or "INR"

        if(request.method=="POST"):
            action=request.form.get("action", "")
            
            if(action=="skip"):
                return redirect(url_for("profile_setup_3of3"))

            asset_name=request.form.get("asset_name", "").strip()
            asset_type=request.form.get("asset_type", "").strip()
            current_value=request.form.get("current_value", "").strip()

            cursor.execute(
                """
                SELECT asset_name, asset_type, current_value
                FROM assets
                WHERE user_id=?
                ORDER BY id
                """,
                (user_id,)
            )
            saved_assets=cursor.fetchall()

            fields_empty=not asset_name and not asset_type and not current_value

            if(action=="continue" and fields_empty and saved_assets):
                return redirect(url_for("profile_setup_3of3"))

            allowed_asset_types=[
                "property",
                "vehicle",
                "investments",
                "valuables",
                "business",
                "other"
            ]

            if(not asset_name):
                error="Please enter an asset name."
            elif(asset_type not in allowed_asset_types):
                error="Please choose an asset type."
            elif(not current_value):
                error="Please enter the estimated value."
            else:
                try:
                    current_value=float(current_value)
                except ValueError:
                    error="Please enter a valid estimated value."
                else:
                    if(current_value<0):
                        error="The estimated value cannot be below zero."
                    else:
                        cursor.execute(
                            """
                            INSERT INTO assets(
                                user_id,
                                asset_name,
                                asset_type,
                                current_value
                            )
                            VALUES(?, ?, ?, ?)
                            """,
                            (user_id, asset_name, asset_type, current_value)
                        )
                        connection.commit()

                        if(action=="add_asset"):
                            return redirect(url_for("profile_setup_2of3"))

                        return redirect(url_for("profile_setup_3of3"))

            cursor.execute(
                """
                SELECT asset_name, asset_type, current_value
                FROM assets
                WHERE user_id=?
                ORDER BY id
                """,
                (user_id,)
            )
            saved_assets=cursor.fetchall()

            return render_template(
                "profile_setup_2of3.html",
                currency=currency,
                saved_assets=saved_assets,
                error=error
            )

        cursor.execute(
            """
            SELECT asset_name, asset_type, current_value
            FROM assets
            WHERE user_id=?
            ORDER BY id
            """,
            (user_id,)
        )
        saved_assets=cursor.fetchall()

        return render_template(
            "profile_setup_2of3.html",
            currency=currency,
            saved_assets=saved_assets
        )

    finally:
        connection.close()

@app.route("/profile_setup_3of3", methods=["GET", "POST"])
def profile_setup_3of3():
    user_id=session.get("user_id")

    if(not user_id):
        return redirect(url_for("login"))

    connection=sqlite3.connect(database_path)
    cursor=connection.cursor()

    try:
        cursor.execute(
            "SELECT currency FROM users WHERE id=?",
            (user_id,)
        )
        user=cursor.fetchone()

        if(not user):
            return redirect(url_for("login"))

        currency=user[0] or "INR"

        if(request.method=="POST"):
            amount=request.form.get("amount", "").strip()

            try:
                starting_balance=float(amount)
            except ValueError:
                return render_template(
                    "profile_setup_3of3.html",
                    currency=currency,
                    error="Please enter a valid starting savings amount."
                )

            if(starting_balance<0):
                return render_template(
                    "profile_setup_3of3.html",
                    currency=currency,
                    error="Starting savings cannot be below zero."
                )

            cursor.execute(
                """
                UPDATE users
                SET starting_balance=?
                WHERE id=?
                """,
                (starting_balance, user_id)
            )
            connection.commit()

            return redirect(url_for("dashboard"))

        return render_template(
            "profile_setup_3of3.html",
            currency=currency
        )

    finally:
        connection.close()

@app.route("/dashboard")
def dashboard():
    user_id=session.get("user_id")

    if(not user_id):
        return redirect(url_for("login"))

    connection=sqlite3.connect(database_path)
    cursor=connection.cursor()

    try:
        cursor.execute(
            """
            SELECT currency, starting_balance
            FROM users
            WHERE id=?
            """,
            (user_id,)
        )
        user=cursor.fetchone()

        if(not user):
            return redirect(url_for("login"))

        currency=user[0] or "INR"
        starting_balance=user[1] or 0

        cursor.execute(
            """
            SELECT COALESCE(SUM(current_value), 0)
            FROM assets
            WHERE user_id=?
            """,
            (user_id,)
        )
        asset_total=cursor.fetchone()[0]

        total_current_value=starting_balance+asset_total

        return render_template(
            "dashboard.html",
            currency=currency,
            starting_balance=starting_balance,
            asset_total=asset_total,
            total_current_value=total_current_value
        )

    finally:
        connection.close()

@app.route("/history")
def history():
    return render_template("history.html")

@app.route("/asset_manager", methods=["GET", "POST"])
def asset_manager():
    user_id=session.get("user_id")

    if(not user_id):
        return redirect(url_for("login"))

    connection=sqlite3.connect(database_path)
    cursor=connection.cursor()

    try:
        if(request.method=="POST"):
            asset_id=request.form.get("asset_id", "")

            cursor.execute(
                "DELETE FROM assets WHERE id=? AND user_id=?",
                (asset_id, user_id)
            )
            connection.commit()

            return redirect(url_for("asset_manager"))

        cursor.execute(
            "SELECT currency FROM users WHERE id=?",
            (user_id,)
        )
        user=cursor.fetchone()

        if(not user):
            return redirect(url_for("login"))

        currency=user[0] or "INR"

        cursor.execute(
            """
            SELECT id, asset_name, asset_type, current_value
            FROM assets
            WHERE user_id=?
            ORDER BY id
            """,
            (user_id,)
        )
        saved_assets=cursor.fetchall()

        cursor.execute(
            """
            SELECT COALESCE(SUM(current_value), 0)
            FROM assets
            WHERE user_id=?
            """,
            (user_id,)
        )
        asset_total=cursor.fetchone()[0]

        return render_template(
            "asset_manager.html",
            saved_assets=saved_assets,
            asset_total=asset_total,
            currency=currency
        )

    finally:
        connection.close()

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
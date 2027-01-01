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
import calendar
from datetime import date, datetime
import database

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

def send_password_reset_email(email, code):
    message=EmailMessage()
    message["Subject"]="Finance Tracker password reset code"
    message["From"]=os.environ["GMAIL_EMAIL"]
    message["To"]=email

    message.set_content(
        f"Your Finance Tracker password reset code is {code}.\n"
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
            print("Email details:", repr(error))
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

@app.route("/login", methods=["GET", "POST"])
def login():
    if(request.method=="POST"):
        email=request.form.get("email", "").strip().lower()
        password=request.form.get("password", "")

        if(not email or not password):
            return render_template(
                "login.html",
                error="Please enter your email and password."
            )

        connection=sqlite3.connect(database_path)
        cursor=connection.cursor()

        try:
            cursor.execute(
                """
                SELECT id, password_hash, email_verified
                FROM users
                WHERE email=?
                """,
                (email,)
            )
            user=cursor.fetchone()
        finally:
            connection.close()

        if(not user or not check_password_hash(user[1], password)):
            return render_template(
                "login.html",
                error="The email or password is incorrect."
            )

        if(user[2]!=1):
            session.clear()
            session["pending_user_id"]=user[0]
            return redirect(url_for("email_verification"))

        session.clear()
        session["user_id"]=user[0]

        return redirect(url_for("dashboard"))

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
            "SELECT currency, starting_balance FROM users WHERE id=?",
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

        cursor.execute(
            """
            SELECT COALESCE(
                SUM(
                    CASE
                        WHEN transaction_type='income' THEN amount
                        WHEN transaction_type='expense' THEN -amount
                        ELSE 0
                    END
                ),
                0
            )
            FROM transactions
            WHERE user_id=?
            """,
            (user_id,)
        )
        transaction_net=cursor.fetchone()[0]

        total_current_value=starting_balance+asset_total+transaction_net

        month_prefix=date.today().strftime("%Y-%m")

        cursor.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN transaction_type='income' THEN amount ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN transaction_type='expense' THEN amount ELSE 0 END), 0),
                COUNT(*)
            FROM transactions
            WHERE user_id=? AND transaction_date LIKE ?
            """,
            (user_id, month_prefix+"%")
        )
        month_data=cursor.fetchone()

        month_income=month_data[0]
        month_expenses=month_data[1]
        month_transaction_count=month_data[2]
        month_net=month_income-month_expenses

        cursor.execute(
            """
            SELECT description, category, transaction_type, amount, transaction_date
            FROM transactions
            WHERE user_id=?
            ORDER BY transaction_date DESC, created_at DESC
            LIMIT 5
            """,
            (user_id,)
        )
        recent_transactions=cursor.fetchall()

        return render_template(
            "dashboard.html",
            currency=currency,
            starting_balance=starting_balance,
            asset_total=asset_total,
            total_current_value=total_current_value,
            month_name=date.today().strftime("%B %Y"),
            month_income=month_income,
            month_expenses=month_expenses,
            month_net=month_net,
            month_transaction_count=month_transaction_count,
            recent_transactions=recent_transactions
        )

    finally:
        connection.close()

@app.route("/history")
def history():
    user_id=session.get("user_id")

    if(not user_id):
        return redirect(url_for("login"))

    today=date.today()
    month=request.args.get("month", today.strftime("%Y-%m"))

    try:
        first_day=datetime.strptime(month, "%Y-%m").date()
        first_day=date(first_day.year, first_day.month, 1)
    except ValueError:
        first_day=date(today.year, today.month, 1)

    month=first_day.strftime("%Y-%m")

    if(first_day.month==12):
        next_month=date(first_day.year+1, 1, 1)
    else:
        next_month=date(first_day.year, first_day.month+1, 1)

    transaction_type=request.args.get("type", "").strip()
    category=request.args.get("category", "").strip()
    search=request.args.get("search", "").strip()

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

        cursor.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN transaction_type='income' THEN amount ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN transaction_type='expense' THEN amount ELSE 0 END), 0)
            FROM transactions
            WHERE user_id=?
            """,
            (user_id,)
        )
        all_time=cursor.fetchone()
        all_time_income=all_time[0]
        all_time_expenses=all_time[1]
        all_time_net=all_time_income-all_time_expenses

        cursor.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN transaction_type='income' THEN amount ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN transaction_type='expense' THEN amount ELSE 0 END), 0)
            FROM transactions
            WHERE user_id=? AND transaction_date>=? AND transaction_date<?
            """,
            (user_id, first_day.isoformat(), next_month.isoformat())
        )
        monthly=cursor.fetchone()
        month_income=monthly[0]
        month_expenses=monthly[1]
        month_net=month_income-month_expenses

        query="""
            SELECT description, category, transaction_type, amount,
                   transaction_date, created_at
            FROM transactions
            WHERE user_id=?
        """
        values=[user_id]

        if(transaction_type in ["income", "expense"]):
            query+=" AND transaction_type=?"
            values.append(transaction_type)

        if(category):
            query+=" AND category=?"
            values.append(category)

        if(search):
            query+=" AND (description LIKE ? OR category LIKE ?)"
            values.append("%"+search+"%")
            values.append("%"+search+"%")

        query+=" ORDER BY transaction_date DESC, created_at DESC"

        cursor.execute(query, values)
        transactions=cursor.fetchall()

        cursor.execute(
            """
            SELECT DISTINCT category
            FROM transactions
            WHERE user_id=?
            ORDER BY category
            """,
            (user_id,)
        )
        categories=[row[0] for row in cursor.fetchall()]

        return render_template(
            "history.html",
            currency=currency,
            month=month,
            month_name=first_day.strftime("%B %Y"),
            month_income=month_income,
            month_expenses=month_expenses,
            month_net=month_net,
            all_time_income=all_time_income,
            all_time_expenses=all_time_expenses,
            all_time_net=all_time_net,
            transactions=transactions,
            categories=categories,
            selected_type=transaction_type,
            selected_category=category,
            search=search
        )

    finally:
        connection.close()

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

@app.route("/add_asset", methods=["GET", "POST"])
def add_asset():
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
            asset_name=request.form.get("asset_name", "").strip()
            asset_type=request.form.get("asset_type", "").strip()
            current_value=request.form.get("current_value", "").strip()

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
                        return redirect(url_for("asset_manager"))

            return render_template(
                "add_asset.html",
                currency=currency,
                error=error
            )

        return render_template(
            "add_asset.html",
            currency=currency
        )

    finally:
        connection.close()


@app.route("/edit", methods=["GET", "POST"])
def edit():
    user_id=session.get("user_id")
    asset_id=request.values.get("asset_id", "")

    if(not user_id):
        return redirect(url_for("login"))

    try:
        asset_id=int(asset_id)
    except ValueError:
        return redirect(url_for("asset_manager"))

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

        cursor.execute(
            """
            SELECT id, asset_name, asset_type, current_value
            FROM assets
            WHERE id=? AND user_id=?
            """,
            (asset_id, user_id)
        )
        asset=cursor.fetchone()

        if(not asset):
            return redirect(url_for("asset_manager"))

        if(request.method=="POST"):
            asset_name=request.form.get("asset_name", "").strip()
            asset_type=request.form.get("asset_type", "").strip()
            current_value=request.form.get("current_value", "").strip()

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
                            UPDATE assets
                            SET asset_name=?, asset_type=?, current_value=?
                            WHERE id=? AND user_id=?
                            """,
                            (asset_name, asset_type, current_value, asset_id, user_id)
                        )
                        connection.commit()
                        return redirect(url_for("asset_manager"))

            return render_template(
                "edit.html",
                asset=asset,
                currency=currency,
                error=error
            )

        return render_template(
            "edit.html",
            asset=asset,
            currency=currency
        )

    finally:
        connection.close()

def save_transaction(transaction_type):
    user_id=session.get("user_id")

    if(not user_id):
        return redirect(url_for("login"))

    if(transaction_type=="income"):
        template="add_income.html"
        categories=[
            "Salary",
            "Freelance",
            "Business",
            "Interest",
            "Gift",
            "Other"
        ]
    else:
        template="add_expenses.html"
        categories=[
            "Housing",
            "Food",
            "Transportation",
            "Bills",
            "Shopping",
            "Health",
            "Education",
            "Entertainment",
            "Other"
        ]

    today=date.today().isoformat()
    form_values={
        "description":"",
        "category":"",
        "amount":"",
        "transaction_date":today
    }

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
            form_values={
                "description":request.form.get("description", "").strip(),
                "category":request.form.get("category", "").strip(),
                "amount":request.form.get("amount", "").strip(),
                "transaction_date":request.form.get("transaction_date", "").strip()
            }

            description=form_values["description"]
            category=form_values["category"]
            amount_text=form_values["amount"]
            transaction_date=form_values["transaction_date"]

            if(not description):
                error="Please enter a description."
            elif(category not in categories):
                error="Please choose a category."
            elif(not amount_text):
                error="Please enter an amount."
            elif(not transaction_date):
                error="Please choose a date."
            else:
                try:
                    amount=float(amount_text)
                    datetime.strptime(transaction_date, "%Y-%m-%d")
                except ValueError:
                    error="Please enter a valid amount and date."
                else:
                    if(amount<=0):
                        error="The amount must be greater than zero."
                    else:
                        cursor.execute(
                            """
                            INSERT INTO transactions(
                                user_id,
                                transaction_type,
                                description,
                                category,
                                amount,
                                transaction_date
                            )
                            VALUES(?, ?, ?, ?, ?, ?)
                            """,
                            (
                                user_id,
                                transaction_type,
                                description,
                                category,
                                amount,
                                transaction_date
                            )
                        )
                        connection.commit()
                        return redirect(url_for("dashboard"))

            return render_template(
                template,
                categories=categories,
                currency=currency,
                form_values=form_values,
                error=error
            )

        return render_template(
            template,
            categories=categories,
            currency=currency,
            form_values=form_values
        )

    finally:
        connection.close()

@app.route("/add_income", methods=["GET", "POST"])
def add_income():
    return save_transaction("income")

@app.route("/add_expenses", methods=["GET", "POST"])
def add_expenses():
    return save_transaction("expense")

@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    if(request.method=="GET"):
        return render_template(
            "forgot_password.html",
            step="email"
        )

    action=request.form.get("action", "")

    if(action=="send_code"):
        email=request.form.get("email", "").strip().lower()

        if(not email):
            return render_template(
                "forgot_password.html",
                step="email",
                error="Please enter your email address."
            )

        connection=sqlite3.connect(database_path)
        cursor=connection.cursor()

        try:
            cursor.execute(
                """
                SELECT id, verification_sent_at
                FROM users
                WHERE email=? AND email_verified=1
                """,
                (email,)
            )
            user=cursor.fetchone()

            if(user):
                user_id=user[0]
                now=int(time.time())

                if(user[1] and now-user[1]<60):
                    session["password_reset_user_id"]=user_id
                    return render_template(
                        "forgot_password.html",
                        step="reset",
                        email=email,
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
                    send_password_reset_email(email, code)
                except (smtplib.SMTPException, OSError):
                    cursor.execute(
                        """
                        UPDATE users
                        SET verification_code_hash=NULL,
                            verification_expires=NULL,
                            verification_attempts=0
                        WHERE id=?
                        """,
                        (user_id,)
                    )
                    connection.commit()

                    return render_template(
                        "forgot_password.html",
                        step="email",
                        error="We couldn't send the reset code. Please try again."
                    )

                session["password_reset_user_id"]=user_id

            else:
                session.pop("password_reset_user_id", None)

            return render_template(
                "forgot_password.html",
                step="reset",
                email=email,
                success="If this email belongs to a verified account, a reset code has been sent."
            )

        finally:
            connection.close()

    if(action=="reset_password"):
        user_id=session.get("password_reset_user_id")
        email=request.form.get("email", "").strip().lower()
        code=request.form.get("code", "").strip()
        password=request.form.get("password", "")
        confirm_password=request.form.get("confirm_password", "")

        if(len(password)<8):
            return render_template(
                "forgot_password.html",
                step="reset",
                email=email,
                error="Your new password must have at least 8 characters."
            )

        if(password!=confirm_password):
            return render_template(
                "forgot_password.html",
                step="reset",
                email=email,
                error="The passwords do not match."
            )

        if(not user_id):
            return render_template(
                "forgot_password.html",
                step="reset",
                email=email,
                error="The code is invalid or expired. Request a new code."
            )

        connection=sqlite3.connect(database_path)
        cursor=connection.cursor()

        try:
            cursor.execute(
                """
                SELECT verification_code_hash, verification_expires,
                       verification_attempts
                FROM users
                WHERE id=? AND email=? AND email_verified=1
                """,
                (user_id, email)
            )
            user=cursor.fetchone()

            if(not user or not user[0] or not user[1]):
                return render_template(
                    "forgot_password.html",
                    step="reset",
                    email=email,
                    error="The code is invalid or expired. Request a new code."
                )

            if(int(time.time())>=int(user[1])):
                return render_template(
                    "forgot_password.html",
                    step="reset",
                    email=email,
                    error="That code has expired. Request a new one."
                )

            if(user[2]>=5):
                return render_template(
                    "forgot_password.html",
                    step="reset",
                    email=email,
                    error="Too many incorrect attempts. Request a new code."
                )

            if(not check_password_hash(user[0], code)):
                cursor.execute(
                    """
                    UPDATE users
                    SET verification_attempts=verification_attempts+1
                    WHERE id=?
                    """,
                    (user_id,)
                )
                connection.commit()

                return render_template(
                    "forgot_password.html",
                    step="reset",
                    email=email,
                    error="Incorrect reset code."
                )

            password_hash=generate_password_hash(password)

            cursor.execute(
                """
                UPDATE users
                SET password_hash=?,
                    verification_code_hash=NULL,
                    verification_expires=NULL,
                    verification_attempts=0,
                    verification_sent_at=NULL
                WHERE id=?
                """,
                (password_hash, user_id)
            )
            connection.commit()

            session.clear()

            return render_template(
                "forgot_password.html",
                step="email",
                success="Your password has been reset. You can now log in."
            )

        finally:
            connection.close()

    return render_template(
        "forgot_password.html",
        step="email",
        error="Please try again."
    )

if(__name__=="__main__"):
    app.run()
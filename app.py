from flask import Flask, render_template
app=Flask(__name__)

@app.route("/")
def index():
    return render_template("index.html")
@app.route("/signup")
def signup():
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
if(__name__=="__main__"):
    app.run()
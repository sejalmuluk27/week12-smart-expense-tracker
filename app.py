import csv

from flask import jsonify

from flask import Response

from sqlalchemy import func

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config
from models import db, User, Expense, Budget

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

with app.app_context():
    db.create_all()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/register", methods=["GET","POST"])
def register():

    if request.method == "POST":

        username = request.form["username"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])

        if User.query.filter_by(email=email).first():
            flash("Email already exists")
            return redirect(url_for("register"))

        user = User(
            username=username,
            email=email,
            password=password
        )

        db.session.add(user)
        db.session.commit()

        flash("Registration Successful")

        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password,password):

            login_user(user)

            return redirect(url_for("dashboard"))

        flash("Invalid Email or Password")

    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard():

    expenses = Expense.query.filter_by(user_id=current_user.id).all()

    total = sum(exp.amount for exp in expenses)

    return render_template(
        "dashboard.html",
        expenses=expenses,
        total=total
    )

@app.route("/add", methods=["GET", "POST"])
def add():

    if request.method == "POST":

        title = request.form["title"]
        amount = float(request.form["amount"])
        category = request.form["category"]
        date = request.form["date"]

        expense = Expense(
            title=title,
            amount=amount,
            category=category,
            date=date,
            user_id=current_user.id
        )

        db.session.add(expense)
        db.session.commit()

        return redirect(url_for("dashboard"))

    return render_template("add_expense.html")

@app.route("/add", methods=["GET", "POST"])
@login_required
def add_expense():

    if request.method == "POST":

        title = request.form["title"]
        amount = float(request.form["amount"])
        category = request.form["category"]
        date = request.form["date"]

        expense = Expense(
            title=title,
            amount=amount,
            category=category,
            date=date,
            user_id=current_user.id
        )

        db.session.add(expense)
        db.session.commit()

        flash("Expense Added Successfully!")

        return redirect(url_for("dashboard"))

    return render_template("add_expense.html")

@app.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_expense(id):

    expense = Expense.query.get_or_404(id)

    if expense.user_id != current_user.id:

        flash("Unauthorized Access")

        return redirect(url_for("dashboard"))

    if request.method == "POST":

        expense.title = request.form["title"]
        expense.amount = float(request.form["amount"])
        expense.category = request.form["category"]
        expense.date = request.form["date"]

        db.session.commit()

        flash("Expense Updated Successfully!")

        return redirect(url_for("dashboard"))

    return render_template(
        "edit_expense.html",
        expense=expense
    )

@app.route("/delete/<int:id>")
@login_required
def delete_expense(id):

    expense = Expense.query.get_or_404(id)

    if expense.user_id != current_user.id:

        flash("Unauthorized Access")

        return redirect(url_for("dashboard"))

    db.session.delete(expense)

    db.session.commit()

    flash("Expense Deleted Successfully!")

    return redirect(url_for("dashboard"))

@app.route("/search")
@login_required
def search():

    keyword = request.args.get("keyword")

    expenses = Expense.query.filter(

        Expense.user_id == current_user.id,

        Expense.title.contains(keyword)

    ).all()

    total = sum(exp.amount for exp in expenses)

    return render_template(
        "dashboard.html",
        expenses=expenses,
        total=total
    )

@app.route("/budget", methods=["GET","POST"])
@login_required
def budget():

    if request.method == "POST":

        month = request.form["month"]
        amount = float(request.form["amount"])
        if amount <= 0:
            flash("Amount must be greater than zero.")
            return redirect(url_for("budget"))

        budget = Budget.query.filter_by(
            user_id=current_user.id,
            month=month
        ).first()

        if budget:
            budget.amount = amount
        else:
            budget = Budget(
                month=month,
                amount=amount,
                user_id=current_user.id
            )
            db.session.add(budget)

        db.session.commit()

        flash("Budget Saved Successfully")

        return redirect(url_for("dashboard"))

    return render_template("budget.html")

@app.route("/summary")
@login_required
def summary():

    data = db.session.query(

        Expense.category,

        func.sum(Expense.amount)

    ).filter(

        Expense.user_id == current_user.id

    ).group_by(

        Expense.category

    ).all()

    return render_template(
        "summary.html",
        data=data
    )

@app.route("/export")
@login_required
def export():

    expenses = Expense.query.filter_by(
        user_id=current_user.id
    ).all()

    def generate():

        yield "Title,Amount,Category,Date\n"

        for expense in expenses:

            yield f"{expense.title},{expense.amount},{expense.category},{expense.date}\n"

    return Response(

        generate(),

        mimetype="text/csv",

        headers={

            "Content-Disposition":

            "attachment; filename=expenses.csv"

        }

    )

@app.route("/profile")
@login_required
def profile():

    expenses = Expense.query.filter_by(
        user_id=current_user.id
    ).all()

    total_amount = sum(exp.amount for exp in expenses)

    total_transactions = len(expenses)

    return render_template(
        "profile.html",
        user=current_user,
        total_amount=total_amount,
        total_transactions=total_transactions
    )

@app.route("/change_password", methods=["GET","POST"])
@login_required
def change_password():

    if request.method == "POST":

        current = request.form["current"]

        new = request.form["new"]

        if check_password_hash(current_user.password, current):

            current_user.password = generate_password_hash(new)

            db.session.commit()

            flash("Password Changed Successfully")

            return redirect(url_for("profile"))

        flash("Current Password is Incorrect")

    return render_template("change_password.html")

@app.route("/api/expenses")
@login_required
def api_expenses():

    expenses = Expense.query.filter_by(
        user_id=current_user.id
    ).all()

    data = []

    for expense in expenses:

        data.append({

            "title": expense.title,

            "amount": expense.amount,

            "category": expense.category,

            "date": expense.date

        })

    return jsonify(data)

@app.route("/logout")
@login_required
def logout():

    logout_user()

    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(debug=True) 
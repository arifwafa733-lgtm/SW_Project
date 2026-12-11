import oracledb
from flask import render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

from core import (
    query, friendly_error, INVALID_INPUT, VALID_ROLES,
    permission_required, admin_required
)


# ---------------- HOME / AUTH ----------------

def home():
    return redirect(url_for("login"))


def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        selected_role = request.form.get("role", "").upper()

        if selected_role not in VALID_ROLES:
            flash("Please select a login type")
            return render_template("login.html")

        rows = query("""
            SELECT USER_ID, USERNAME, PASSWORD, USER_ROLE
            FROM USERS
            WHERE UPPER(USERNAME) = UPPER(:username)
        """, {"username": username}, fetch=True)

        user = rows[0] if rows else None

        if user and check_password_hash(user[2], password):
            db_role = (user[3] or "").upper()

            # selected login type must match the role stored in database
            if db_role != selected_role:
                flash(f"This account is not a {selected_role.title()} account")
                return render_template("login.html")

            session["user_id"] = user[0]
            session["username"] = user[1]
            session["role"] = db_role

            if db_role in ("ADMIN", "EMPLOYEE"):
                return redirect(url_for("dashboard"))
            return redirect(url_for("product"))

        flash("Invalid username or password")

    return render_template("login.html")


def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------- DASHBOARD ----------------

@permission_required("dashboard")
def dashboard():
    tables = {
        "products": "PRODUCT",
        "users": "USERS",
        "customers": "CUSTOMER",
        "employees": "EMPLOYEE",
        "stock": "STOCK",
        "orders": "ORDERS",
    }

    counts = {
        key: query(f"SELECT COUNT(*) FROM {table}", fetch=True)[0][0]
        for key, table in tables.items()
    }

    return render_template("dashboard.html", counts=counts)


# ---------------- USER MANAGEMENT ----------------

@admin_required
def users():
    if request.method == "POST":
        action = request.form.get("action", "update")

        try:
            # ---------- ADD USER ----------
            if action == "add":
                username = request.form.get("username", "").strip()
                password = request.form.get("password", "").strip()
                phone = request.form.get("phone", "").strip() or None
                role = request.form.get("user_role", "")

                if not username or not password:
                    flash("Username and password are required.")
                elif role not in VALID_ROLES:
                    flash("Invalid user role.")
                elif query(
                    "SELECT USER_ID FROM USERS WHERE UPPER(USERNAME) = UPPER(:u)",
                    {"u": username}, fetch=True
                ):
                    flash("This username already exists.")
                else:
                    new_id = query(
                        "SELECT NVL(MAX(USER_ID), 0) + 1 FROM USERS", fetch=True
                    )[0][0]

                    query("""
                        INSERT INTO USERS (USER_ID, USERNAME, PASSWORD, PHONE, USER_ROLE)
                        VALUES (:id, :u, :p, :ph, :r)
                    """, {
                        "id": new_id,
                        "u": username,
                        "p": generate_password_hash(password),
                        "ph": phone,
                        "r": role,
                    })
                    flash("User added successfully.")

                return redirect(url_for("users"))

            # ---------- DELETE USER ----------
            if action == "delete":
                user_id = int(request.form["user_id"])

                if user_id == int(session.get("user_id")):
                    flash("You cannot delete your own account.")
                else:
                    query("DELETE FROM USERS WHERE USER_ID = :id", {"id": user_id})
                    flash("User deleted successfully.")

                return redirect(url_for("users"))

            # ---------- UPDATE USERNAME / ROLE / PASSWORD ----------
            user_id = int(request.form["user_id"])
            new_username = request.form.get("username", "").strip()
            role = request.form["user_role"]
            password = request.form.get("password", "").strip()

            if not new_username:
                flash("Username cannot be empty.")
                return redirect(url_for("users"))

            if role not in VALID_ROLES:
                flash("Invalid user role.")
                return redirect(url_for("users"))

            if query(
                "SELECT USER_ID FROM USERS "
                "WHERE UPPER(USERNAME) = UPPER(:u) AND USER_ID <> :id",
                {"u": new_username, "id": user_id}, fetch=True
            ):
                flash("This username already exists.")
                return redirect(url_for("users"))

            if password:
                query("""
                    UPDATE USERS
                    SET USERNAME = :username, USER_ROLE = :role,
                        PASSWORD = :password
                    WHERE USER_ID = :user_id
                """, {
                    "username": new_username,
                    "role": role,
                    "password": generate_password_hash(password),
                    "user_id": user_id,
                })
            else:
                query("""
                    UPDATE USERS
                    SET USERNAME = :username, USER_ROLE = :role
                    WHERE USER_ID = :user_id
                """, {"username": new_username, "role": role,
                      "user_id": user_id})

            # keep the session name correct if admin renamed own account
            if user_id == int(session.get("user_id")):
                session["username"] = new_username

            flash("User updated successfully.")

        except (ValueError, KeyError):
            flash(INVALID_INPUT)
        except oracledb.Error as e:
            flash(friendly_error(e, "user"))

        return redirect(url_for("users"))

    search = request.args.get("search", "").strip()

    if search:
        rows = query("""
            SELECT USER_ID, USERNAME, PHONE, USER_ROLE
            FROM USERS
            WHERE LOWER(USERNAME) LIKE LOWER(:search)
            ORDER BY USER_ID
        """, {"search": f"%{search}%"}, fetch=True)
    else:
        rows = query("""
            SELECT USER_ID, USERNAME, PHONE, USER_ROLE
            FROM USERS ORDER BY USER_ID
        """, fetch=True)

    return render_template("users.html", users=rows, search=search)


def register(app):
    app.add_url_rule("/", "home", home)
    app.add_url_rule("/login", "login", login, methods=["GET", "POST"])
    app.add_url_rule("/logout", "logout", logout)
    app.add_url_rule("/dashboard", "dashboard", dashboard)
    app.add_url_rule("/users", "users", users, methods=["GET", "POST"])

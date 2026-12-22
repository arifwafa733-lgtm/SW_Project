import os
import re
from urllib.parse import urlparse
from functools import wraps
from datetime import date
import oracledb
from cryptography.fernet import Fernet, InvalidToken

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

from db1 import get_connection
from i18n import t, get_lang, LANGS
from icons import icon, logo, phones, hero_phones

app = Flask(__name__)
app.secret_key = "mobile_shopping_change_this_secret"

app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
AVATARS = os.path.join(app.root_path, "static", "avatars")
KEY_FILE = os.path.join(app.root_path, "secret.key")


# ---------------- VIEWABLE PASSWORDS ----------------
# Login still uses the one-way hash. This second, encrypted copy exists only
# for passwords that an ADMIN sets, so the ADMIN can view them again.
# Keep secret.key private (never share it or upload it to GitHub).

def cipher():
    if not os.path.exists(KEY_FILE):
        with open(KEY_FILE, "wb") as f:
            f.write(Fernet.generate_key())
    with open(KEY_FILE, "rb") as f:
        return Fernet(f.read().strip())


def seal(password):
    return cipher().encrypt(password.encode()).decode()


def unseal(token):
    if not token:
        return ""
    try:
        return cipher().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        return ""


def avatar(uid):
    for ext in ("jpg", "jpeg", "png", "webp"):
        if os.path.exists(os.path.join(AVATARS, f"{uid}.{ext}")):
            version = int(os.path.getmtime(os.path.join(AVATARS, f"{uid}.{ext}")))
            return url_for("static", filename=f"avatars/{uid}.{ext}", v=version)


def remove_photo(uid):
    for ext in ("jpg", "jpeg", "png", "webp"):
        path = os.path.join(AVATARS, f"{uid}.{ext}")
        if os.path.exists(path):
            os.remove(path)


def save_photo(uid):
    f = request.files.get("photo")
    if not f or not f.filename:
        flash(t("Please choose a photo first."))
        return
    ext = f.filename.rsplit(".", 1)[-1].lower()
    if ext not in ("jpg", "jpeg", "png", "webp"):
        flash(t("Photo must be JPG, PNG or WEBP."))
        return
    os.makedirs(AVATARS, exist_ok=True)
    remove_photo(uid)
    f.save(os.path.join(AVATARS, f"{uid}.{ext}"))
    flash(t("Photo saved."))


@app.after_request
def no_cache(resp):
    if request.endpoint != "static":
        resp.headers["Cache-Control"] = "no-store"
    return resp


# user roll

ALL_SECTIONS = ["dashboard", "product", "users", "profiles", "stock", "orders",
                "sales", "employee", "customer"]

# An EMPLOYEE account belongs to ONE work area (department). The employee only
# sees that one section. The admin picks the department when creating the account.
DEPARTMENTS = {"PRODUCT": "product", "STOCK": "stock",
               "ORDERS": "orders", "CUSTOMERS": "customer"}
DEPT_LABELS = {"PRODUCT": "Product staff", "STOCK": "Stock staff",
               "ORDERS": "Order staff", "CUSTOMERS": "Customer staff"}
# Departments that may also add / edit / delete inside their own section.
# All other departments can only view and search.
WRITABLE = {"PRODUCT": ["product"]}
SECTION_ENDPOINT = {"dashboard": "dashboard", "product": "product", "stock": "stock",
                    "orders": "orders", "customer": "customers"}

VALID_ROLES = ("ADMIN", "EMPLOYEE", "CUSTOMER")


def sections_for(role, dept=None):
    if role == "ADMIN":
        return list(ALL_SECTIONS)
    if role == "EMPLOYEE":
        # every employee sees everything except charts / sales / admin pages
        return ["product", "stock", "orders", "customer", "employee"]
    if role == "CUSTOMER":
        return ["product"]
    return []


def can(section):
    return section in sections_for(session.get("role"), session.get("dept"))


def can_edit(section):
    role = session.get("role")
    if role == "ADMIN":
        return True
    return role == "EMPLOYEE" and section in WRITABLE.get(session.get("dept"), [])


def home_endpoint(role, dept=None):
    if role == "ADMIN":
        return "dashboard"
    return SECTION_ENDPOINT[sections_for(role, dept)[0]]


def home_url():
    return url_for(home_endpoint(session.get("role"), session.get("dept")))


def dept_label(code):
    return t(DEPT_LABELS[code]) if code in DEPT_LABELS else ""


def permission_required(section):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not session.get("role"):
                return redirect(url_for("login"))
            if not can(section):
                abort(403)
            return func(*args, **kwargs)
        return wrapper
    return decorator


# ---------------- DATABASE ----------------

def query(sql, params=None, fetch=False):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(sql, params or {})
        if fetch:
            return cursor.fetchall()
        conn.commit()
        return True
    finally:
        cursor.close()
        conn.close()


def friendly_error(e, what="record"):
    """Turn raw Oracle errors into short messages users can understand."""
    msg = str(e)
    app.logger.error("Database error (%s): %s", what, msg)

    if "ORA-00001" in msg:
        return t("Duplicate record: this ID or value already exists.")
    if "ORA-02291" in msg:
        return t("Related record not found. Please check your selection.")
    if "ORA-02292" in msg:
        return t("Cannot delete this record: it is used in other records.")
    if "ORA-01400" in msg:
        return t("A required field is empty. Please fill in all required fields.")
    if "ORA-12899" in msg:
        return t("One of the values is too long for its field.")
    if "ORA-01722" in msg:
        return t("Please enter a valid number.")
    if "ORA-02290" in msg:
        return t("One of the values is not allowed.")
    return t("Database error. Please check your input.")


INVALID_INPUT = "Please fill in all fields with valid values."


def next_id(table, column):
    """Next free ID = highest existing ID + 1."""
    return query(
        f"SELECT NVL(MAX({column}), 0) + 1 FROM {table}", fetch=True
    )[0][0]


def insert_with_id(table, id_col, columns, params):
    """Insert a row using a generated ID.

    columns: list of column names (without the ID column).
    params:  dict with one key per column (same names, lower case).
    If the table is GENERATED ALWAYS AS IDENTITY (ORA-32795), the ID is
    skipped and Oracle generates it itself.
    """
    cols = ", ".join(columns)
    binds = ", ".join(f":{c.lower()}" for c in columns)
    try:
        sql = (f"INSERT INTO {table} ({id_col}, {cols}) "
               f"VALUES (:new_id, {binds})")
        query(sql, {**params, "new_id": next_id(table, id_col)})
    except oracledb.DatabaseError as e:
        if "ORA-32795" not in str(e):
            raise
        query(f"INSERT INTO {table} ({cols}) VALUES ({binds})", params)


# ---------------- DECORATORS ----------------

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "ADMIN":
            flash(t("Admin permission required"))
            return redirect(home_url())
        return func(*args, **kwargs)
    return wrapper


def view_or_admin(section):
    """View/search (GET) for roles that have the section.
    Add / edit / delete (POST) only for ADMIN."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            role = session.get("role")
            if not role:
                return redirect(url_for("login"))
            if not can(section):
                flash(t("You do not have permission"))
                return redirect(home_url())
            if request.method != "GET" and not can_edit(section):
                flash(t("View only - only ADMIN can add, edit or delete"))
                return redirect(request.url)
            return func(*args, **kwargs)
        return wrapper
    return decorator


# ---------------- HOME / AUTH ----------------

@app.route("/")
def home():
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        selected_role = request.form.get("role", "").upper()

        if selected_role not in VALID_ROLES:
            flash(t("Please select a login type"))
            return render_template("login.html")

        rows = query("""
            SELECT USER_ID, USERNAME, PASSWORD, USER_ROLE, DEPARTMENT
            FROM USERS
            WHERE UPPER(USERNAME) = UPPER(:username)
        """, {"username": username}, fetch=True)

        user = rows[0] if rows else None

        if user and check_password_hash(user[2], password):
            db_role = (user[3] or "").upper()

            # selected login type must match the role stored in database
            if db_role != selected_role:
                flash(t("This account does not match the selected login type."))
                return render_template("login.html")

            lang = get_lang()
            session.clear()
            session["lang"] = lang
            session["user_id"] = user[0]
            session["username"] = user[1]
            session["role"] = db_role
            session["dept"] = (user[4] or "").upper() or None
            return redirect(home_url())

        flash(t("Invalid username or password"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    lang = get_lang()
    session.clear()
    session["lang"] = lang
    return redirect(url_for("login"))


@app.route("/lang/<code>")
def set_lang(code):
    if code in LANGS:
        session["lang"] = code
    back = request.referrer
    if back and urlparse(back).netloc == request.host:
        return redirect(back)
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = {k: request.form.get(k, "").strip() for k in
             ("name", "username", "password", "phone", "address")}
        if not (f["name"] and f["username"] and len(f["password"]) >= 4):
            flash(t("Name, username and a password of 4+ characters are required."))
        elif form_problem(f):
            flash(t(form_problem(f)))
        elif query("SELECT 1 FROM USERS WHERE UPPER(USERNAME) = UPPER(:u)",
                   {"u": f["username"]}, fetch=True):
            flash(t("This username already exists."))
        else:
            uid = None
            try:
                insert_with_id("USERS", "USER_ID",
                    ["USERNAME", "PASSWORD", "PHONE", "USER_ROLE"],
                    {"username": f["username"], "phone": f["phone"] or None,
                     "password": generate_password_hash(f["password"]),
                     "user_role": "CUSTOMER"})
                uid = query("SELECT USER_ID FROM USERS WHERE USERNAME = :u",
                            {"u": f["username"]}, fetch=True)[0][0]
                insert_with_id("CUSTOMER", "CUSTOMER_ID",
                    ["USER_ID", "CUSTOMER_NAME", "C_PHONE", "C_ADDRESS"],
                    {"user_id": uid, "customer_name": f["name"],
                     "c_phone": f["phone"] or None, "c_address": f["address"] or None})
                flash(t("Account created. Please log in as Customer."))
                return redirect(url_for("login"))
            except oracledb.Error as e:
                if uid:
                    query("DELETE FROM USERS WHERE USER_ID = :id", {"id": uid})
                flash(friendly_error(e, "account"))
    return render_template("register.html")


@app.route("/profile")
@login_required
def profile():
    u = query("SELECT USERNAME, PHONE, USER_ROLE, DEPARTMENT FROM USERS WHERE USER_ID = :id",
              {"id": session["user_id"]}, fetch=True)[0]
    return render_template("profile.html", u=u)


@app.route("/notifications")
@permission_required("stock")
def notifications():
    return render_template("notifications.html", items=low_stock())


# ---------------- DASHBOARD ----------------

@app.route("/dashboard")
@permission_required("dashboard")
def dashboard():
    return render_template("dashboard.html")


# ---------------- EMPLOYEES ----------------

@app.route("/employees", methods=["GET", "POST"])
@view_or_admin("employee")
def employees():
    if request.method == "POST":
        action = request.form.get("action", "add")

        try:
            salary = request.form.get("e_salary")
            data = {
                "name": request.form["employee_name"],
                "phone": request.form.get("e_phone") or None,
                "salary": float(salary) if salary else None,
                "eid": int(request.form["employee_id"]) if action == "update" else None,
            }

            if action == "update":
                query("""
                    UPDATE EMPLOYEE
                    SET EMPLOYEE_NAME = :name,
                        E_PHONE = :phone,
                        E_SALARY = :salary
                    WHERE EMPLOYEE_ID = :eid
                """, data)
                flash(t("Employee updated"))
            else:
                insert_with_id("EMPLOYEE", "EMPLOYEE_ID",
                    ["EMPLOYEE_NAME", "E_PHONE", "E_SALARY"],
                    {"employee_name": data["name"], "e_phone": data["phone"],
                     "e_salary": data["salary"]})
                flash(t("Employee added"))

        except (ValueError, KeyError):
            flash(t(INVALID_INPUT))
        except oracledb.Error as e:
            flash(friendly_error(e, "employee"))

        return redirect(url_for("employees"))

    rows = query("""
        SELECT EMPLOYEE_ID, EMPLOYEE_NAME, E_PHONE, E_SALARY
        FROM EMPLOYEE ORDER BY EMPLOYEE_ID
    """, fetch=True)

    # EDIT (admin only)
    edit_employee = None
    edit_id = request.args.get("edit")

    if edit_id and edit_id.isdigit() and session.get("role") == "ADMIN":
        result = query("""
            SELECT EMPLOYEE_ID, EMPLOYEE_NAME, E_PHONE, E_SALARY
            FROM EMPLOYEE WHERE EMPLOYEE_ID = :eid
        """, {"eid": int(edit_id)}, fetch=True)
        if result:
            edit_employee = result[0]

    return render_template(
        "employee.html",
        employees=rows,
        edit_employee=edit_employee,
    )


@app.route("/employees/delete/<int:eid>", methods=["POST"])
@admin_required
def delete_employee(eid):
    try:
        query("DELETE FROM EMPLOYEE WHERE EMPLOYEE_ID=:eid", {"eid": eid})
        flash(t("Employee deleted"))
    except oracledb.Error as e:
        flash(friendly_error(e, "employee"))
    return redirect(url_for("employees"))


# ---------------- STOCK ----------------

@app.route("/stock", methods=["GET", "POST"])
@view_or_admin("stock")
def stock():
    if request.method == "POST":

        action = request.form.get("action")

        try:
            # ADD
            if action == "add":
                product_id = int(request.form["product_id"])
                quantity = int(request.form["quantity"])

                if quantity < 1:
                    flash(t("Quantity must be at least 1."))
                    return redirect(url_for("stock"))

                existing = query(
                    "SELECT STOCK_ID FROM STOCK WHERE PRODUCT_ID = :product_id",
                    {"product_id": product_id}, fetch=True
                )

                if existing:
                    query("""
                        UPDATE STOCK
                        SET QUANTITY = QUANTITY + :quantity
                        WHERE PRODUCT_ID = :product_id
                    """, {"quantity": quantity, "product_id": product_id})
                    flash(t("Existing stock quantity updated!"))
                else:
                    insert_with_id("STOCK", "STOCK_ID", ["PRODUCT_ID", "QUANTITY"],
                        {"product_id": product_id, "quantity": quantity})
                    flash(t("New stock added successfully!"))

            # UPDATE
            elif action == "update":
                stock_id = int(request.form["stock_id"])
                product_id = int(request.form["product_id"])
                quantity = int(request.form["quantity"])

                if quantity < 1:
                    flash(t("Quantity must be at least 1."))
                    return redirect(url_for("stock"))

                duplicate = query("""
                    SELECT STOCK_ID FROM STOCK
                    WHERE PRODUCT_ID = :product_id AND STOCK_ID <> :stock_id
                """, {"product_id": product_id, "stock_id": stock_id}, fetch=True)

                if duplicate:
                    flash(t("This product already has a stock record!"))
                else:
                    query("""
                        UPDATE STOCK
                        SET PRODUCT_ID = :product_id, QUANTITY = :quantity
                        WHERE STOCK_ID = :stock_id
                    """, {
                        "product_id": product_id,
                        "quantity": quantity,
                        "stock_id": stock_id,
                    })
                    flash(t("Stock updated successfully!"))

            # DELETE
            elif action == "delete":
                query(
                    "DELETE FROM STOCK WHERE STOCK_ID = :stock_id",
                    {"stock_id": int(request.form["stock_id"])}
                )
                flash(t("Stock deleted successfully!"))

            else:
                flash(t("Invalid action!"))

        except (ValueError, KeyError):
            flash(t("Please enter valid numeric values!"))
        except oracledb.Error as e:
            flash(friendly_error(e, "stock record"))

        return redirect(url_for("stock"))

    # SEARCH
    search = request.args.get("search", "").strip()

    stocks = query("""
        SELECT S.STOCK_ID, S.PRODUCT_ID, P.PRODUCT_NAME, S.QUANTITY
        FROM STOCK S
        JOIN PRODUCT P ON S.PRODUCT_ID = P.PRODUCT_ID
        WHERE LOWER(P.PRODUCT_NAME) LIKE LOWER(:search)
        ORDER BY S.STOCK_ID
    """, {"search": f"%{search}%"}, fetch=True)

    product_list = query(
        "SELECT PRODUCT_ID, PRODUCT_NAME FROM PRODUCT ORDER BY PRODUCT_ID",
        fetch=True
    )

    # EDIT
    edit_stock = None
    edit_id = request.args.get("edit")

    if edit_id and edit_id.isdigit() and session.get("role") == "ADMIN":
        edit_rows = query("""
            SELECT STOCK_ID, PRODUCT_ID, QUANTITY
            FROM STOCK WHERE STOCK_ID = :stock_id
        """, {"stock_id": int(edit_id)}, fetch=True)
        if edit_rows:
            edit_stock = edit_rows[0]

    return render_template(
        "stock.html",
        stocks=stocks,
        product_list=product_list,
        edit_stock=edit_stock,
        search=search,
    )


# ---------------- ORDERS ----------------

def parse_order_date(value, old_date=None):
    """Return a date. Past dates are not allowed.
    On update, an unchanged old date is accepted (so status can still
    be edited on older orders)."""
    if not value:
        return None
    d = date.fromisoformat(value)
    if d < date.today():
        if old_date is not None and d == old_date:
            return d
        raise PastDateError()
    return d


class PastDateError(Exception):
    pass


@app.route("/orders", methods=["GET", "POST"])
@view_or_admin("orders")
def orders():
    if request.method == "POST":

        action = request.form.get("action")

        try:
            if action == "add":
                insert_with_id("ORDERS", "ORDER_ID",
                    ["CUSTOMER_ID", "TOTAL_AMOUNT", "EMPLOYEE_ID", "ORDER_DATE", "STATUS"], {
                    "customer_id": int(request.form["customer_id"]),
                    "total_amount": float(request.form["total_amount"]),
                    "employee_id": int(request.form["employee_id"]),
                    "order_date": parse_order_date(request.form.get("order_date")),
                    "status": request.form.get("status"),
                })
                flash(t("Order added successfully."))

            elif action == "update":
                old = query(
                    "SELECT ORDER_DATE FROM ORDERS WHERE ORDER_ID = :oid",
                    {"oid": int(request.form["order_id"])}, fetch=True
                )
                old_date = None
                if old and old[0][0]:
                    old_date = old[0][0]
                    if hasattr(old_date, "date"):
                        old_date = old_date.date()
                query("""
                    UPDATE ORDERS
                    SET CUSTOMER_ID = :cid,
                        TOTAL_AMOUNT = :amount,
                        EMPLOYEE_ID = :eid,
                        ORDER_DATE = :order_date,
                        STATUS = :status
                    WHERE ORDER_ID = :oid
                """, {
                    "cid": int(request.form["customer_id"]),
                    "amount": float(request.form["total_amount"]),
                    "eid": int(request.form["employee_id"]),
                    "order_date": parse_order_date(
                        request.form.get("order_date"), old_date),
                    "status": request.form.get("status"),
                    "oid": int(request.form["order_id"]),
                })
                flash(t("Order updated successfully."))

            elif action == "delete":
                query(
                    "DELETE FROM ORDERS WHERE ORDER_ID = :oid",
                    {"oid": int(request.form["order_id"])}
                )
                flash(t("Order deleted successfully."))

        except PastDateError:
            flash(t("Order date cannot be an old date. Choose today or a future date."))
        except (ValueError, KeyError):
            flash(t(INVALID_INPUT))
        except oracledb.Error as e:
            flash(friendly_error(e, "order"))

        return redirect(url_for("orders"))

    # SEARCH
    search = request.args.get("search", "").strip()

    if search:
        rows = query("""
            SELECT ORDER_ID, CUSTOMER_ID, TOTAL_AMOUNT,
                   EMPLOYEE_ID, ORDER_DATE, STATUS
            FROM ORDERS
            WHERE LOWER(STATUS) LIKE LOWER(:search)
            ORDER BY ORDER_ID
        """, {"search": f"%{search}%"}, fetch=True)
    else:
        rows = query("""
            SELECT ORDER_ID, CUSTOMER_ID, TOTAL_AMOUNT,
                   EMPLOYEE_ID, ORDER_DATE, STATUS
            FROM ORDERS
            ORDER BY ORDER_ID
        """, fetch=True)

    customer_list = query(
        "SELECT CUSTOMER_ID, CUSTOMER_NAME FROM CUSTOMER ORDER BY CUSTOMER_ID",
        fetch=True
    )
    employee_list = query(
        "SELECT EMPLOYEE_ID, EMPLOYEE_NAME FROM EMPLOYEE ORDER BY EMPLOYEE_ID",
        fetch=True
    )

    # EDIT
    edit_order = None
    edit_id = request.args.get("edit")

    if edit_id and edit_id.isdigit() and session.get("role") == "ADMIN":
        result = query("""
            SELECT ORDER_ID, CUSTOMER_ID, TOTAL_AMOUNT,
                   EMPLOYEE_ID, ORDER_DATE, STATUS
            FROM ORDERS WHERE ORDER_ID = :oid
        """, {"oid": int(edit_id)}, fetch=True)
        if result:
            edit_order = result[0]

    return render_template(
        "orders.html",
        orders=rows,
        customer_list=customer_list,
        employee_list=employee_list,
        edit_order=edit_order,
        search=search,
        today=date.today().isoformat(),
    )


# ---------------- USER MANAGEMENT ----------------

@app.route("/users", methods=["GET", "POST"])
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
                dept = request.form.get("department", "").upper()
                dept = dept if role == "EMPLOYEE" and dept in DEPARTMENTS else None

                if not username or not password:
                    flash(t("Username and password are required."))
                elif role not in VALID_ROLES:
                    flash(t("Invalid user role."))
                elif query(
                    "SELECT USER_ID FROM USERS WHERE UPPER(USERNAME) = UPPER(:u)",
                    {"u": username}, fetch=True
                ):
                    flash(t("This username already exists."))
                else:
                    new_id = query(
                        "SELECT NVL(MAX(USER_ID), 0) + 1 FROM USERS", fetch=True
                    )[0][0]

                    query("""
                        INSERT INTO USERS (USER_ID, USERNAME, PASSWORD, PHONE, USER_ROLE,
                                           PASSWORD_VIEW, DEPARTMENT)
                        VALUES (:id, :u, :p, :ph, :r, :pv, :d)
                    """, {
                        "id": new_id,
                        "u": username,
                        "p": generate_password_hash(password),
                        "ph": phone,
                        "r": role,
                        "pv": seal(password),
                        "d": dept,
                    })
                    flash(t("User added. You can now add a photo."))
                    return redirect(url_for("view", kind="users", rid=new_id))

                return redirect(url_for("users"))

            # ---------- DELETE USER ----------
            if action == "delete":
                user_id = int(request.form["user_id"])

                other = query("""SELECT USER_ID FROM USERS WHERE UPPER(USER_ROLE) = 'ADMIN'
                    AND USER_ID <> :id ORDER BY USER_ID""", {"id": user_id}, fetch=True)
                if not other:
                    flash(t("The last admin cannot be deleted. Add another admin first."))
                else:
                    conn = get_connection()
                    cur = conn.cursor()
                    try:
                        # move this user's records to another admin, then delete
                        for table in ("PRODUCT", "CUSTOMER"):
                            cur.execute(f"UPDATE {table} SET USER_ID = :n WHERE USER_ID = :o",
                                        {"n": other[0][0], "o": user_id})
                        cur.execute("DELETE FROM USERS WHERE USER_ID = :id", {"id": user_id})
                        conn.commit()
                    finally:
                        cur.close()
                        conn.close()
                    remove_photo(user_id)
                    flash(t("User deleted successfully."))
                    if user_id == int(session["user_id"]):
                        session.clear()
                        return redirect(url_for("login"))

                return redirect(url_for("users"))

            # ---------- UPDATE USERNAME / ROLE / PASSWORD ----------
            user_id = int(request.form["user_id"])
            new_username = request.form.get("username", "").strip()
            role = request.form["user_role"]
            password = request.form.get("password", "").strip()
            dept = request.form.get("department", "").upper()
            dept = dept if role == "EMPLOYEE" and dept in DEPARTMENTS else None

            if not new_username:
                flash(t("Username cannot be empty."))
                return redirect(url_for("users"))

            if role not in VALID_ROLES:
                flash(t("Invalid user role."))
                return redirect(url_for("users"))

            if query(
                "SELECT USER_ID FROM USERS "
                "WHERE UPPER(USERNAME) = UPPER(:u) AND USER_ID <> :id",
                {"u": new_username, "id": user_id}, fetch=True
            ):
                flash(t("This username already exists."))
                return redirect(url_for("users"))

            current = query("SELECT PASSWORD_VIEW FROM USERS WHERE USER_ID = :id",
                            {"id": user_id}, fetch=True)
            # only change the password when the admin really typed a new one
            if password and current and password != unseal(current[0][0]):
                query("""
                    UPDATE USERS
                    SET USERNAME = :username, USER_ROLE = :role, DEPARTMENT = :dept,
                        PASSWORD = :password, PASSWORD_VIEW = :pv
                    WHERE USER_ID = :user_id
                """, {
                    "username": new_username,
                    "role": role,
                    "dept": dept,
                    "password": generate_password_hash(password),
                    "pv": seal(password),
                    "user_id": user_id,
                })
            else:
                query("""
                    UPDATE USERS
                    SET USERNAME = :username, USER_ROLE = :role, DEPARTMENT = :dept
                    WHERE USER_ID = :user_id
                """, {"username": new_username, "role": role, "dept": dept,
                      "user_id": user_id})

            # keep the session name correct if admin renamed own account
            if user_id == int(session.get("user_id")):
                session["username"] = new_username

            flash(t("User updated successfully."))

        except (ValueError, KeyError):
            flash(t(INVALID_INPUT))
        except oracledb.Error as e:
            flash(friendly_error(e, "user"))

        return redirect(url_for("users"))

    search = request.args.get("search", "").strip()

    if search:
        rows = query("""
            SELECT USER_ID, USERNAME, PHONE, USER_ROLE, PASSWORD_VIEW, DEPARTMENT
            FROM USERS
            WHERE LOWER(USERNAME) LIKE LOWER(:search)
            ORDER BY USER_ID
        """, {"search": f"%{search}%"}, fetch=True)
    else:
        rows = query("""
            SELECT USER_ID, USERNAME, PHONE, USER_ROLE, PASSWORD_VIEW, DEPARTMENT
            FROM USERS ORDER BY USER_ID
        """, fetch=True)

    rows = [(r[0], r[1], r[2], r[3], unseal(r[4]), r[5]) for r in rows]
    return render_template("users.html", users=rows, search=search)


@app.route("/users/<int:uid>/photo", methods=["POST"])
@admin_required
def user_photo(uid):
    if not query("SELECT 1 FROM USERS WHERE USER_ID = :id", {"id": uid}, fetch=True):
        abort(404)
    if request.form.get("action") == "remove":
        remove_photo(uid)
        flash(t("Photo removed."))
    else:
        save_photo(uid)
    if request.form.get("back") == "profiles":
        return redirect(url_for("profiles"))
    return redirect(url_for("view", kind="users", rid=uid))


# ---------------- PROFILE MANAGEMENT (admin only) ----------------

@app.route("/profiles")
@admin_required
def profiles():
    rows = query("""SELECT USER_ID, USERNAME, PHONE, USER_ROLE, DEPARTMENT
        FROM USERS ORDER BY USER_ID""", fetch=True)
    return render_template("profiles.html", users=rows)


@app.errorhandler(413)
def too_large(e):
    flash(t("The photo is too large. Maximum size is 2 MB."))
    return redirect(request.referrer or home_url())


@app.errorhandler(403)
def forbidden(e):
    if "user_id" not in session:
        return redirect(url_for("login"))
    flash(t("You do not have permission"))
    return redirect(home_url())


# ---------------- PRODUCT ----------------

@app.route("/product", methods=["GET", "POST"])
@permission_required("product")
def product():
    if request.method == "POST":

        if not can_edit("product"):
            flash(t("Only ADMIN can manage products."))
            return redirect(url_for("product"))

        action = request.form.get("action")

        try:
            if action == "add":
                insert_with_id(
                    "PRODUCT", "PRODUCT_ID",
                    ["USER_ID", "PRODUCT_NAME", "COLOR", "MODEL", "PRICE"],
                    {
                        "user_id": int(request.form["user_id"]),
                        "product_name": request.form["product_name"],
                        "color": request.form.get("color"),
                        "model": request.form.get("model"),
                        "price": float(request.form["price"]),
                    },
                )
                flash(t("Product added successfully."))

            elif action == "update":
                query("""
                    UPDATE PRODUCT
                    SET USER_ID = :user_id,
                        PRODUCT_NAME = :name,
                        COLOR = :color,
                        MODEL = :model,
                        PRICE = :price
                    WHERE PRODUCT_ID = :product_id
                """, {
                    "user_id": int(request.form["user_id"]),
                    "name": request.form["product_name"],
                    "color": request.form.get("color"),
                    "model": request.form.get("model"),
                    "price": float(request.form["price"]),
                    "product_id": int(request.form["product_id"]),
                })
                flash(t("Product updated successfully."))

            elif action == "delete":
                query(
                    "DELETE FROM PRODUCT WHERE PRODUCT_ID = :product_id",
                    {"product_id": int(request.form["product_id"])}
                )
                flash(t("Product deleted successfully."))

        except (ValueError, KeyError):
            flash(t(INVALID_INPUT))
        except oracledb.Error as e:
            flash(friendly_error(e, "product"))

        return redirect(url_for("product"))

    search = request.args.get("search", "").strip()

    if search:
        products = query("""
            SELECT PRODUCT_ID, USER_ID, PRODUCT_NAME, COLOR, MODEL, PRICE
            FROM PRODUCT
            WHERE LOWER(PRODUCT_NAME) LIKE LOWER(:search)
               OR LOWER(MODEL) LIKE LOWER(:search)
            ORDER BY PRODUCT_ID
        """, {"search": f"%{search}%"}, fetch=True)
    else:
        products = query("""
            SELECT PRODUCT_ID, USER_ID, PRODUCT_NAME, COLOR, MODEL, PRICE
            FROM PRODUCT ORDER BY PRODUCT_ID
        """, fetch=True)

    edit_product = None
    edit_id = request.args.get("edit")

    if edit_id and edit_id.isdigit() and can_edit("product"):
        result = query("""
            SELECT PRODUCT_ID, USER_ID, PRODUCT_NAME, COLOR, MODEL, PRICE
            FROM PRODUCT WHERE PRODUCT_ID = :product_id
        """, {"product_id": int(edit_id)}, fetch=True)
        if result:
            edit_product = result[0]

    return render_template(
        "product.html",
        products=products,
        edit_product=edit_product,
        search=search,
    )


# ---------------- CUSTOMER ----------------

@app.route("/customers", methods=["GET", "POST"])
@view_or_admin("customer")
def customers():
    if request.method == "POST":

        action = request.form.get("action")

        try:
            if action == "add":
                insert_with_id("CUSTOMER", "CUSTOMER_ID",
                    ["USER_ID", "CUSTOMER_NAME", "C_PHONE", "C_ADDRESS"], {
                    "user_id": int(session["user_id"]),
                    "customer_name": request.form["customer_name"],
                    "c_phone": request.form.get("phone"),
                    "c_address": request.form.get("address"),
                })
                flash(t("Customer added successfully."))

            elif action == "update":
                query("""
                    UPDATE CUSTOMER
                    SET CUSTOMER_NAME = :name,
                        C_PHONE = :phone,
                        C_ADDRESS = :address
                    WHERE CUSTOMER_ID = :customer_id
                """, {
                    "name": request.form["customer_name"],
                    "phone": request.form.get("phone"),
                    "address": request.form.get("address"),
                    "customer_id": int(request.form["customer_id"]),
                })
                flash(t("Customer updated successfully."))

            elif action == "delete":
                query(
                    "DELETE FROM CUSTOMER WHERE CUSTOMER_ID = :customer_id",
                    {"customer_id": int(request.form["customer_id"])}
                )
                flash(t("Customer deleted successfully."))

        except (ValueError, KeyError):
            flash(t(INVALID_INPUT))
        except oracledb.Error as e:
            flash(friendly_error(e, "customer"))

        return redirect(url_for("customers"))

    search = request.args.get("search", "").strip()

    if search:
        rows = query("""
            SELECT CUSTOMER_ID, USER_ID, CUSTOMER_NAME, C_PHONE, C_ADDRESS
            FROM CUSTOMER
            WHERE LOWER(CUSTOMER_NAME) LIKE LOWER(:search)
               OR LOWER(C_PHONE) LIKE LOWER(:search)
            ORDER BY CUSTOMER_ID
        """, {"search": f"%{search}%"}, fetch=True)
    else:
        rows = query("""
            SELECT CUSTOMER_ID, USER_ID, CUSTOMER_NAME, C_PHONE, C_ADDRESS
            FROM CUSTOMER ORDER BY CUSTOMER_ID
        """, fetch=True)

    edit_customer = None
    edit_id = request.args.get("edit")

    if edit_id and edit_id.isdigit() and session.get("role") == "ADMIN":
        result = query("""
            SELECT CUSTOMER_ID, USER_ID, CUSTOMER_NAME, C_PHONE, C_ADDRESS
            FROM CUSTOMER WHERE CUSTOMER_ID = :customer_id
        """, {"customer_id": int(edit_id)}, fetch=True)
        if result:
            edit_customer = result[0]

    return render_template(
        "customer.html",
        customers=rows,
        edit_customer=edit_customer,
        search=search,
    )


# ---------------- CHECKS / LOW STOCK / SALES ----------------

LOW_STOCK = 5


@app.before_request
def checks():
    if request.endpoint in (None, "static", "login", "logout", "register", "set_lang"):
        return
    if "user_id" in session:
        row = query("SELECT USER_ROLE, DEPARTMENT FROM USERS WHERE USER_ID = :id",
                    {"id": session["user_id"]}, fetch=True)
        if not row:
            session.clear()
            return redirect(url_for("login"))
        session["role"] = (row[0][0] or "").upper()
        session["dept"] = (row[0][1] or "").upper() or None
    if request.method != "POST":
        return
    problem = form_problem(request.form)
    if problem:
        flash(t(problem))
        return redirect(request.referrer or home_url())


PHONE_RE = re.compile(r"^\+?[0-9][0-9 \-]*$")
NAME_KEYS = ("name", "customer_name", "employee_name", "product_name")
PHONE_KEYS = ("phone", "e_phone", "c_phone")
MONEY_KEYS = ("price", "total_amount", "e_salary", "new_price")
MAX_MONEY = 100_000_000
MAX_QTY = 100_000


def form_problem(form):
    """Return a message when a submitted form has an illogical value, else None."""
    for key, value in form.items():
        value = (value or "").strip()
        if not value:
            continue
        if key == "quantity":
            if not value.isdigit() or not 1 <= int(value) <= MAX_QTY:
                return "Quantity must be a whole number from 1 to 100,000."
        elif key.endswith("_id"):
            if not value.isdigit() or int(value) < 1:
                return "ID, price, amount and salary must be greater than 0."
        elif key in MONEY_KEYS:
            try:
                ok = 0 < float(value) <= MAX_MONEY
            except ValueError:
                ok = False
            if not ok:
                return "ID, price, amount and salary must be greater than 0."
        elif key in PHONE_KEYS and not (
                PHONE_RE.match(value) and 7 <= len(re.sub(r"\D", "", value)) <= 15):
            return "Phone must contain 7 to 15 digits (only digits, +, - and spaces)."
        elif key in NAME_KEYS:
            if len(value) < 2 or len(value) > 100 or not any(c.isalpha() for c in value):
                return "Names must be 2-100 characters and contain letters."
        elif key == "username":
            if not 3 <= len(value) <= 30 or " " in value:
                return "Username must be 3-30 characters without spaces."
        elif key == "password":
            if not 4 <= len(value) <= 64:
                return "Password must be 4-64 characters."
        elif key in ("color", "model") and len(value) > 50:
            return "Color and model must be 50 characters or less."
        elif key == "address" and len(value) > 200:
            return "Address must be 200 characters or less."
    return None


def init_db():
    try:
        query("""CREATE TABLE SALES (
            SALE_ID NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            PRODUCT_ID NUMBER NOT NULL, PRODUCT_NAME VARCHAR2(400),
            MODEL VARCHAR2(400), COLOR VARCHAR2(400),
            CUSTOMER_NAME VARCHAR2(400), C_PHONE VARCHAR2(100),
            SOLD_BY VARCHAR2(400),
            QUANTITY NUMBER NOT NULL CHECK (QUANTITY > 0),
            PRICE NUMBER(12,2) NOT NULL, SALE_DATE DATE DEFAULT SYSDATE)""")
    except oracledb.DatabaseError as e:
        if "ORA-00955" not in str(e):   # table already exists
            raise
    try:
        query("ALTER TABLE SALES ADD ORIG_PRICE NUMBER(12,2)")
    except oracledb.DatabaseError as e:
        if "ORA-01430" not in str(e):   # column already exists
            raise
    try:
        query("ALTER TABLE USERS ADD PASSWORD_VIEW VARCHAR2(1000)")
    except oracledb.DatabaseError as e:
        if "ORA-01430" not in str(e):
            raise
    try:
        query("ALTER TABLE USERS ADD DEPARTMENT VARCHAR2(20)")
    except oracledb.DatabaseError as e:
        if "ORA-01430" not in str(e):
            raise


def low_stock():
    return query("""SELECT P.PRODUCT_NAME, S.QUANTITY FROM STOCK S
        JOIN PRODUCT P ON P.PRODUCT_ID = S.PRODUCT_ID
        WHERE S.QUANTITY <= :n ORDER BY S.QUANTITY""", {"n": LOW_STOCK}, fetch=True)


PIE_COLORS = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#00a8c6",
              "#f032e6", "#bcbd22", "#008080", "#9a6324", "#ff7f50", "#6a5acd"]


def sales_charts():
    totals = dict(query("""SELECT TO_CHAR(SALE_DATE, 'YYYY-MM'), SUM(QUANTITY * PRICE)
        FROM SALES GROUP BY TO_CHAR(SALE_DATE, 'YYYY-MM')""", fetch=True))
    today, months = date.today(), []
    for back in range(11, -1, -1):
        y, m = divmod(today.year * 12 + today.month - 1 - back, 12)
        key = f"{y}-{m + 1:02d}"
        months.append((key, float(totals.get(key, 0))))
    sold = query("""SELECT P.PRODUCT_NAME || ' ' || P.MODEL, NVL(SUM(S.QUANTITY), 0)
        FROM PRODUCT P LEFT JOIN SALES S ON S.PRODUCT_ID = P.PRODUCT_ID
        GROUP BY P.PRODUCT_ID, P.PRODUCT_NAME, P.MODEL ORDER BY 2 DESC""", fetch=True)
    total = sum(q for _, q in sold)
    pie, stops, start = [], [], 0
    for i, (name, q) in enumerate(sold):
        color = PIE_COLORS[i] if i < len(PIE_COLORS) else f"hsl({(i * 47) % 360},65%,50%)"
        pct = q * 100 / total if total else 0
        pie.append((name, q, round(pct, 1), color))
        stops.append(f"{color} {start:.2f}% {start + pct:.2f}%")
        start += pct
    return {"months": months, "pie": pie, "total": total,
            "gradient": ",".join(stops) if total else "#ece6da 0 100%"}


app.jinja_env.globals.update(low_stock=low_stock, sales_charts=sales_charts, next_id=next_id,
                             avatar=avatar, t=t, get_lang=get_lang, icon=icon, logo=logo,
                             bg_phones=phones, hero_phones=hero_phones, can=can, can_edit=can_edit, dept_label=dept_label)


@app.route("/sales", methods=["GET", "POST"])
@permission_required("sales")
def sales():
    if request.method == "POST":
        try:
            pid = int(request.form["product_id"])
            qty = int(request.form["quantity"])
            if qty <= 0:
                raise ValueError
            conn = get_connection()
            cur = conn.cursor()
            try:
                cur.execute("""UPDATE STOCK SET QUANTITY = QUANTITY - :q
                    WHERE PRODUCT_ID = :p AND QUANTITY >= :q""", {"q": qty, "p": pid})
                if cur.rowcount == 0:
                    flash(t("Not enough stock for this phone."))
                    return redirect(url_for("sales"))
                sid = cur.var(oracledb.NUMBER)
                cur.execute("""INSERT INTO SALES (PRODUCT_ID, PRODUCT_NAME, MODEL, COLOR,
                        CUSTOMER_NAME, C_PHONE, SOLD_BY, QUANTITY, PRICE)
                    SELECT PRODUCT_ID, PRODUCT_NAME, MODEL, COLOR, :cn, :cp, :sb, :q, PRICE
                    FROM PRODUCT WHERE PRODUCT_ID = :p""",
                    {"cn": request.form["customer_name"], "cp": request.form.get("c_phone"),
                     "sb": session["username"], "q": qty, "p": pid})
                cur.execute("SELECT MAX(SALE_ID) FROM SALES WHERE PRODUCT_ID = :p AND SOLD_BY = :sb",
                            {"p": pid, "sb": session["username"]})
                sale_id = int(cur.fetchone()[0])
                conn.commit()
            finally:
                cur.close()
                conn.close()
            flash(t("Sale completed."))
            return redirect(url_for("invoice", sid=sale_id))
        except (ValueError, KeyError):
            flash(t(INVALID_INPUT))
        except oracledb.Error as e:
            flash(friendly_error(e, "sale"))
        return redirect(url_for("sales"))

    phones = query("""SELECT P.PRODUCT_ID, P.PRODUCT_NAME, P.MODEL, P.PRICE, S.QUANTITY
        FROM PRODUCT P JOIN STOCK S ON S.PRODUCT_ID = P.PRODUCT_ID
        WHERE S.QUANTITY > 0 ORDER BY P.PRODUCT_NAME""", fetch=True)
    rows = query("""SELECT SALE_ID, PRODUCT_NAME, CUSTOMER_NAME, QUANTITY,
        QUANTITY * PRICE, SALE_DATE FROM SALES ORDER BY SALE_ID DESC""", fetch=True)
    return render_template("sales.html", phones=phones, sales=rows)


@app.route("/invoice/<int:sid>", methods=["GET", "POST"])
@permission_required("sales")
def invoice(sid):
    if request.method == "POST":
        price = request.form.get("new_price", "").strip()
        if price:
            try:
                p = float(price)
                old = query("SELECT NVL(ORIG_PRICE, PRICE) FROM SALES WHERE SALE_ID = :id",
                            {"id": sid}, fetch=True)
                if not old or not 0 < p <= float(old[0][0]):
                    raise ValueError
                query("""UPDATE SALES SET ORIG_PRICE = NVL(ORIG_PRICE, PRICE), PRICE = :p
                    WHERE SALE_ID = :id""", {"p": p, "id": sid})
            except ValueError:
                flash(t("Your price must be above 0 and not higher than the original price."))
        return redirect(url_for("invoice", sid=sid))
    rows = query("""SELECT SALE_ID, SALE_DATE, CUSTOMER_NAME, C_PHONE, SOLD_BY,
        PRODUCT_NAME, MODEL, COLOR, QUANTITY, PRICE,
        NVL(ORIG_PRICE, PRICE) FROM SALES WHERE SALE_ID = :id""",
        {"id": sid}, fetch=True)
    if not rows:
        abort(404)
    return render_template("invoice.html", s=rows[0])


# ---------------- VIEW DETAILS ----------------

VIEWS = {
    "product": ("product", """SELECT P.*, (SELECT SUM(QUANTITY) FROM STOCK S
        WHERE S.PRODUCT_ID = P.PRODUCT_ID) AS IN_STOCK FROM PRODUCT P WHERE PRODUCT_ID = :id"""),
    "stock": ("stock", """SELECT S.*, P.PRODUCT_NAME, P.MODEL, P.COLOR, P.PRICE FROM STOCK S
        JOIN PRODUCT P ON P.PRODUCT_ID = S.PRODUCT_ID WHERE S.STOCK_ID = :id"""),
    "orders": ("orders", """SELECT O.*, C.CUSTOMER_NAME, E.EMPLOYEE_NAME FROM ORDERS O
        LEFT JOIN CUSTOMER C ON C.CUSTOMER_ID = O.CUSTOMER_ID
        LEFT JOIN EMPLOYEE E ON E.EMPLOYEE_ID = O.EMPLOYEE_ID WHERE O.ORDER_ID = :id"""),
    "customers": ("customer", "SELECT * FROM CUSTOMER WHERE CUSTOMER_ID = :id"),
    "employees": ("employee", "SELECT * FROM EMPLOYEE WHERE EMPLOYEE_ID = :id"),
    "users": ("users", "SELECT USER_ID, USERNAME, PHONE, USER_ROLE, DEPARTMENT FROM USERS WHERE USER_ID = :id"),
}


@app.route("/view/<kind>/<int:rid>")
@login_required
def view(kind, rid):
    if kind not in VIEWS:
        abort(404)
    section, sql = VIEWS[kind]
    if not can(section):
        abort(403)
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(sql, {"id": rid})
        row = cur.fetchone()
        if not row:
            abort(404)
        fields = [(d[0].replace("_", " ").title(), v) for d, v in zip(cur.description, row)]
    finally:
        cur.close()
        conn.close()
    user = None
    if kind == "users":
        secret = query("SELECT PASSWORD_VIEW FROM USERS WHERE USER_ID = :id",
                       {"id": rid}, fetch=True)
        user = {"id": rid, "password": unseal(secret[0][0]) if secret else ""}
    return render_template("view.html", kind=kind, fields=fields, user=user)


# ---------------- RUN ----------------

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
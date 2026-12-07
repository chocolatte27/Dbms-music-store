
"""Member 3 - Customer & Employee Management."""

from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_connection

customers_bp = Blueprint(
    "customers",
    __name__,
    url_prefix="/customers"
)


# Database query helper
def query(sql, params=()):
    conn = get_connection()

    try:
        cur = conn.cursor(dictionary=True, buffered=True)
        cur.execute(sql, params)
        rows = cur.fetchall()
        return rows

    finally:
        conn.close()
def execute(sql, params=()):
    conn = get_connection()

    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()

    finally:
        conn.close()


# 1. Display and search customers
@customers_bp.route("/")
def customers():
    employees = query("""
    SELECT EmployeeId, FirstName, LastName
    FROM Employee
    ORDER BY FirstName
""")

    search = request.args.get("q", "").strip()
    country = request.args.get("country", "").strip()

    sql = """
        SELECT
            c.CustomerId,
            c.FirstName,
            c.LastName,
            c.Email,
            c.Country,
            CONCAT(e.FirstName, ' ', e.LastName) AS SupportRep
        FROM Customer c
        LEFT JOIN Employee e
        ON c.SupportRepId = e.EmployeeId
        WHERE 1=1
    """

    params = []

    if search:
        sql += """
            AND CONCAT(c.FirstName, ' ', c.LastName) LIKE %s
        """
        params.append("%" + search + "%")

    if country:
        sql += " AND c.Country = %s"
        params.append(country)

    sql += " ORDER BY c.CustomerId"

    rows = query(sql, tuple(params))

    countries = query(
        "SELECT DISTINCT Country FROM Customer ORDER BY Country"
    )

    return render_template(
        "customers.html",
        customers=rows,
        countries=countries,
        employees=employees,
        search=search,
        selected_country=country
    )


# 2. Add a customer

@customers_bp.route("/add", methods=["POST"])
def add_customer():
    first = request.form.get("first_name", "").strip()
    last = request.form.get("last_name", "").strip()
    email = request.form.get("email", "").strip()
    country = request.form.get("country", "").strip()
    support_rep = request.form.get("support_rep", "").strip()

    if not first or not last or not email:
        flash("First name, last name and email are required.", "error")
        return redirect(url_for("customers.customers"))

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO Customer
            (FirstName, LastName, Email, Country, SupportRepId)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            first, last, email,
            country or None,
            int(support_rep) if support_rep else None
        ))
        conn.commit()
        flash("Customer added successfully!", "ok")
    except Exception as exc:
        conn.rollback()
        flash(f"Could not add customer: {exc}", "error")
    finally:
        conn.close()

    return redirect(url_for("customers.customers"))


# 3. Edit a customer
@customers_bp.route("/edit/<int:customer_id>", methods=["POST"])
def edit_customer(customer_id):

    first = request.form.get("first_name", "").strip()
    last = request.form.get("last_name", "").strip()
    email = request.form.get("email", "").strip()

    if not first or not last or not email:
        flash("All three fields are required.", "error")
        return redirect(url_for("customers.customers"))

    conn = get_connection()

    try:
        cur = conn.cursor()

        cur.execute(
            """
            UPDATE Customer
            SET FirstName = %s,
                LastName = %s,
                Email = %s
            WHERE CustomerId = %s
            """,
            (first, last, email, customer_id)
        )

        conn.commit()
        flash("Customer updated successfully!", "ok")

    except Exception as exc:
        conn.rollback()
        flash(f"Could not update customer: {exc}", "error")

    finally:
        conn.close()

    return redirect(url_for("customers.customers"))


# 4. Display employees and their managers
@customers_bp.route("/employees")
def employees():

    rows = query(
        """
        SELECT
            e.EmployeeId,
            e.FirstName,
            e.LastName,
            e.Title,
            e.Email,
            m.FirstName AS Manager
        FROM Employee e
        LEFT JOIN Employee m
        ON e.ReportsTo = m.EmployeeId
        ORDER BY e.EmployeeId
        """
    )

    return render_template(
        "employees.html",
        employees=rows
    )
@customers_bp.route("/purchase-history")
def purchase_history():
    purchases = query("""
        SELECT
            c.CustomerId,
            c.FirstName,
            c.LastName,
            c.Email,
            i.InvoiceId,
            i.InvoiceDate,
            i.Total
        FROM Customer c
        LEFT JOIN Invoice i
            ON c.CustomerId = i.CustomerId
        ORDER BY c.CustomerId, i.InvoiceDate DESC
    """)

    return render_template(
        "purchase_history.html",
        purchases=purchases
    )
@customers_bp.route("/employees/add", methods=["POST"])
def add_employee():
    first_name = request.form.get("first_name")
    last_name = request.form.get("last_name")
    title = request.form.get("title")
    email = request.form.get("email")
    reports_to = request.form.get("reports_to") or None

    try:
        next_id = query("""
            SELECT COALESCE(MAX(EmployeeId), 0) + 1 AS next_id
            FROM Employee
        """)[0]["next_id"]

        execute("""
    INSERT INTO Employee
    (EmployeeId, FirstName, LastName, Title, Email, ReportsTo)
    VALUES (%s, %s, %s, %s, %s, %s)
""", (next_id, first_name, last_name, title, email, reports_to))

        return redirect(url_for("customers.employees"))

    except Exception as e:
        return f"Could not add employee: {e}"
@customers_bp.route("/employees/edit/<int:employee_id>", methods=["GET", "POST"])
def edit_employee(employee_id):
    if request.method == "POST":
        first_name = request.form.get("first_name")
        last_name = request.form.get("last_name")
        title = request.form.get("title")
        email = request.form.get("email")
        reports_to = request.form.get("reports_to") or None

        try:
            execute("""
                UPDATE Employee
                SET FirstName=%s, LastName=%s, Title=%s,
                    Email=%s, ReportsTo=%s
                WHERE EmployeeId=%s
            """, (first_name, last_name, title, email,
                  reports_to, employee_id))

            return redirect(url_for("customers.employees"))

        except Exception as e:
            return f"Could not update employee: {e}"

    employee = query("""
        SELECT * FROM Employee
        WHERE EmployeeId = %s
    """, (employee_id,))

    employees = query("""
        SELECT EmployeeId, FirstName, LastName
        FROM Employee
        WHERE EmployeeId != %s
        ORDER BY FirstName
    """, (employee_id,))

    return render_template(
        "edit_employee.html",
        employee=employee[0],
        employees=employees
    )
@customers_bp.route("/employees/delete/<int:employee_id>", methods=["POST"])
def delete_employee(employee_id):
    try:
        execute("""
            DELETE FROM Employee
            WHERE EmployeeId = %s
        """, (employee_id,))

        return redirect(url_for("customers.employees"))

    except Exception as e:
        return f"Could not delete employee: {e}"
@customers_bp.route("/delete/<int:customer_id>", methods=["POST"])
def delete_customer(customer_id):
    try:
        invoices = query(
            "SELECT InvoiceId FROM Invoice WHERE CustomerId = %s",
            (customer_id,)
        )

        if invoices:
            return redirect(url_for("customers.customers"))

        execute(
            "DELETE FROM Customer WHERE CustomerId = %s",
            (customer_id,)
        )

        return redirect(url_for("customers.customers"))

    except Exception as e:
        return f"Could not delete customer: {e}"   
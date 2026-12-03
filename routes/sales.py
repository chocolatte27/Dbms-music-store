"""Member 4 - Invoice & Sales Management (tables: Invoice, InvoiceLine)."""
import re

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from db import get_connection

sales_bp = Blueprint("sales", __name__, url_prefix="/sales")


# ---------- helpers ----------------------------------------------------------
def query(sql, params=(), one=False):
    """Run a SELECT and return a list of dicts (or one dict / None if one=True)."""
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True, buffered=True)
        cur.execute(sql, params)
        rows = cur.fetchall()
    finally:
        conn.close()
    if one:
        return rows[0] if rows else None
    return rows


@sales_bp.app_template_filter("money")
def money(value):
    return f"{float(value or 0):,.2f}"


@sales_bp.app_template_filter("day")
def day(value):
    return value.strftime("%d %b %Y") if value else ""


# ---------- 1. invoice list (with search / per-customer view) ---------------
@sales_bp.route("/")
def invoices():
    q = request.args.get("q", "").strip()
    customer_id = request.args.get("customer_id", type=int)

    where, params = "WHERE 1=1", []
    if q:
        where += " AND CONCAT(c.FirstName, ' ', c.LastName) LIKE %s"
        params.append(f"%{q}%")
    if customer_id:
        where += " AND c.CustomerId = %s"
        params.append(customer_id)

    rows = query(
        f"""SELECT i.InvoiceId, i.InvoiceDate, c.CustomerId,
                   CONCAT(c.FirstName, ' ', c.LastName) AS CustomerName,
                   i.BillingCountry, i.Total
            FROM Invoice i JOIN Customer c ON c.CustomerId = i.CustomerId
            {where}
            ORDER BY i.InvoiceDate DESC, i.InvoiceId DESC LIMIT 200""",
        tuple(params),
    )
    stats = query(
        f"""SELECT COUNT(*) AS Invoices, SUM(i.Total) AS Spent
            FROM Invoice i JOIN Customer c ON c.CustomerId = i.CustomerId {where}""",
        tuple(params), one=True,
    )
    customer_name = None
    if customer_id:
        c = query("SELECT CONCAT(FirstName, ' ', LastName) AS Name FROM Customer WHERE CustomerId = %s",
                  (customer_id,), one=True)
        customer_name = c["Name"] if c else None

    return render_template("sales.html", view="list", rows=rows, stats=stats, q=q,
                           customer_name=customer_name)


# ---------- 2. invoice detail ------------------------------------------------
@sales_bp.route("/invoice/<int:invoice_id>")
def invoice_detail(invoice_id):
    inv = query(
        """SELECT i.*, CONCAT(c.FirstName, ' ', c.LastName) AS CustomerName
           FROM Invoice i JOIN Customer c ON c.CustomerId = i.CustomerId
           WHERE i.InvoiceId = %s""",
        (invoice_id,), one=True,
    )
    if not inv:
        abort(404)
    lines = query(
        """SELECT t.Name AS TrackName, ar.Name AS Artist, il.UnitPrice, il.Quantity,
                  il.UnitPrice * il.Quantity AS LineTotal
           FROM InvoiceLine il
           JOIN Track t        ON t.TrackId = il.TrackId
           LEFT JOIN Album al  ON al.AlbumId = t.AlbumId
           LEFT JOIN Artist ar ON ar.ArtistId = al.ArtistId
           WHERE il.InvoiceId = %s ORDER BY il.InvoiceLineId""",
        (invoice_id,),
    )
    return render_template("sales.html", view="detail", inv=inv, lines=lines)


# ---------- 3. add invoice (the transaction) ---------------------------------
@sales_bp.route("/add", methods=["GET", "POST"])
def add_invoice():
    selected_customer = None

    if request.method == "POST":
        selected_customer = request.form.get("customer_id", type=int)
        simulate_failure = request.form.get("simulate_failure") == "on"

        lines = []
        for track_raw, qty_raw in zip(request.form.getlist("track"), request.form.getlist("quantity")):
            if not track_raw.strip():
                continue
            m = re.match(r"\s*(\d+)", track_raw)
            if not m:
                flash(f"Could not read a track from \u201c{track_raw}\u201d. Pick one from the list.", "error")
                lines = None
                break
            qty = int(qty_raw) if qty_raw.strip().isdigit() else 1
            lines.append((int(m.group(1)), max(qty, 1)))

        if lines is not None and (not selected_customer or not lines):
            flash("Choose a customer and at least one track.", "error")
        elif lines is not None:
            conn = get_connection()
            try:
                conn.start_transaction()
                cur = conn.cursor(dictionary=True, buffered=True)

                # 1) invoice header, billing details copied from the customer
                cur.execute(
                    """INSERT INTO Invoice (CustomerId, InvoiceDate, BillingAddress, BillingCity,
                                            BillingState, BillingCountry, BillingPostalCode, Total)
                       SELECT CustomerId, NOW(), Address, City, State, Country, PostalCode, 0
                       FROM Customer WHERE CustomerId = %s""",
                    (selected_customer,),
                )
                if cur.rowcount == 0:
                    raise ValueError("Customer not found.")
                invoice_id = cur.lastrowid

                # 2) invoice lines
                for track_id, qty in lines:
                    cur.execute("SELECT UnitPrice FROM Track WHERE TrackId = %s", (track_id,))
                    track = cur.fetchone()
                    if track is None:
                        raise ValueError(f"Track {track_id} does not exist.")
                    cur.execute(
                        """INSERT INTO InvoiceLine (InvoiceId, TrackId, UnitPrice, Quantity)
                           VALUES (%s, %s, %s, %s)""",
                        (invoice_id, track_id, track["UnitPrice"], qty),
                    )

                # optional: force a failure to demonstrate ROLLBACK
                if simulate_failure:
                    raise RuntimeError("Simulated failure after the invoice and its lines were inserted.")

                # 3) total = sum of the lines
                cur.execute(
                    """UPDATE Invoice
                       SET Total = (SELECT SUM(UnitPrice * Quantity) FROM InvoiceLine WHERE InvoiceId = %s)
                       WHERE InvoiceId = %s""",
                    (invoice_id, invoice_id),
                )
                conn.commit()
                flash(f"Invoice #{invoice_id} saved.", "ok")
                return redirect(url_for("sales.invoice_detail", invoice_id=invoice_id))
            except Exception as exc:  # any error -> undo everything
                conn.rollback()
                flash(f"Invoice not saved. Everything was rolled back. Reason: {exc}", "error")
            finally:
                conn.close()

    customers = query("""SELECT CustomerId, CONCAT(FirstName, ' ', LastName) AS Name, Country
                         FROM Customer ORDER BY LastName, FirstName""")
    tracks = query("SELECT TrackId, Name, UnitPrice FROM Track ORDER BY Name")
    return render_template("sales.html", view="add", customers=customers, tracks=tracks,
                           selected_customer=selected_customer)


# ---------- 4. sales reports --------------------------------------------------
@sales_bp.route("/reports")
def reports():
    summary = query("""SELECT ROUND(SUM(Total), 2) AS Revenue, COUNT(*) AS Invoices,
                              ROUND(AVG(Total), 2) AS AvgInvoice FROM Invoice""", one=True)
    by_country = query("""SELECT BillingCountry AS Country, COUNT(*) AS Invoices, ROUND(SUM(Total), 2) AS Revenue
                          FROM Invoice GROUP BY BillingCountry ORDER BY Revenue DESC LIMIT 10""")
    by_year = query("""SELECT YEAR(InvoiceDate) AS Year, COUNT(*) AS Invoices, ROUND(SUM(Total), 2) AS Revenue
                       FROM Invoice GROUP BY YEAR(InvoiceDate) ORDER BY Year""")
    top_customers = query("""SELECT c.CustomerId, CONCAT(c.FirstName, ' ', c.LastName) AS Name, c.Country,
                                    ROUND(SUM(i.Total), 2) AS Spent
                             FROM Customer c JOIN Invoice i ON i.CustomerId = c.CustomerId
                             GROUP BY c.CustomerId, c.FirstName, c.LastName, c.Country
                             ORDER BY Spent DESC LIMIT 10""")
    top_tracks = query("""SELECT t.Name AS Track, SUM(il.Quantity) AS Purchased
                          FROM InvoiceLine il JOIN Track t ON t.TrackId = il.TrackId
                          GROUP BY t.TrackId, t.Name ORDER BY Purchased DESC, t.Name LIMIT 10""")
    max_country = max((float(r["Revenue"]) for r in by_country), default=1) or 1
    max_year = max((float(r["Revenue"]) for r in by_year), default=1) or 1
    return render_template("sales.html", view="reports", summary=summary, by_country=by_country,
                           by_year=by_year, top_customers=top_customers, top_tracks=top_tracks,
                           max_country=max_country, max_year=max_year)

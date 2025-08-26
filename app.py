import sqlite3
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "dev-secret-change-me"

DB_PATH = Path("data/inventory.db")
DB_PATH.parent.mkdir(exist_ok=True)

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# Safety net if init_db.py was skipped
with get_conn() as _c:
    _c.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        sku TEXT NOT NULL UNIQUE,
        price REAL,
        quantity INTEGER,
        category TEXT
    );
    """)
    _c.commit()

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact")
def contact():
    return render_template("contact.html")

@app.route("/inventory", methods=["GET", "POST"])
def inventory():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        sku = (request.form.get("sku") or "").strip()
        price = request.form.get("price") or None
        qty   = request.form.get("quantity") or None
        cat   = (request.form.get("category") or "").strip()

        if not name or not sku:
            flash("Name and SKU are required.", "error")
            return redirect(url_for("inventory"))

        # Normalize numeric fields
        try:
            price = float(price) if price not in (None, "",) else None
        except ValueError:
            flash("Price must be a number.", "error")
            return redirect(url_for("inventory"))

        try:
            qty = int(qty) if qty not in (None, "",) else None
        except ValueError:
            flash("Quantity must be an integer.", "error")
            return redirect(url_for("inventory"))

        try:
            with get_conn() as conn:
                conn.execute(
                    "INSERT INTO products(name, sku, price, quantity, category) VALUES (?, ?, ?, ?, ?)",
                    (name, sku, price, qty, cat or None),
                )
                conn.commit()
            flash("Product added.", "success")
        except sqlite3.IntegrityError:
            flash("SKU already exists. Use a unique SKU.", "error")
        except Exception as ex:
            flash(f"Error: {ex}", "error")

        return redirect(url_for("inventory"))

    # --- BONUS FEATURES: Search + Sort ---
    search = request.args.get("search", "").strip()
    sort = request.args.get("sort", "")

    query = "SELECT id, name, sku, price, quantity, category FROM products"
    params = ()

    if search:
        query += " WHERE name LIKE ? OR sku LIKE ?"
        params = (f"%{search}%", f"%{search}%")

    if sort in ("price", "quantity"):
        query += f" ORDER BY {sort} ASC"
    else:
        query += " ORDER BY id DESC"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()

    return render_template("inventory.html", products=rows, search=search)

# BONUS: Delete
@app.route("/delete/<int:pid>")
def delete_product(pid):
    try:
        with get_conn() as conn:
            conn.execute("DELETE FROM products WHERE id = ?", (pid,))
            conn.commit()
        flash("Product deleted.", "success")
    except Exception as ex:
        flash(f"Error deleting: {ex}", "error")
    return redirect(url_for("inventory"))

# BONUS: Edit
@app.route("/edit/<int:pid>", methods=["GET", "POST"])
def edit_product(pid):
    with get_conn() as conn:
        if request.method == "POST":
            name = request.form.get("name")
            sku = request.form.get("sku")
            price = request.form.get("price") or None
            qty = request.form.get("quantity") or None
            cat = request.form.get("category") or None

            try:
                price = float(price) if price else None
                qty = int(qty) if qty else None
            except ValueError:
                flash("Invalid number entered.", "error")
                return redirect(url_for("edit_product", pid=pid))

            conn.execute(
                "UPDATE products SET name=?, sku=?, price=?, quantity=?, category=? WHERE id=?",
                (name, sku, price, qty, cat, pid),
            )
            conn.commit()
            flash("Product updated.", "success")
            return redirect(url_for("inventory"))

        row = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    return render_template("edit.html", product=row)

if __name__ == "__main__":
    app.run(debug=True)

import os
from flask import Flask, render_template, redirect, request, url_for, jsonify

app = Flask(__name__)

# Toggle DB usage (handy for blue deployment without DB)
DB_ENABLED = os.getenv("DB_ENABLED", "true").lower() == "true"

if DB_ENABLED:
    # If you ever want to avoid system MySQL libs, you can switch to PyMySQL:
    # import pymysql; pymysql.install_as_MySQLdb()
    from flask_mysqldb import MySQL

    app.config['MYSQL_DB']       = os.getenv("MYSQL_DB", "employee_db")
    app.config['MYSQL_USER']     = os.getenv("MYSQL_USER", "root")
    app.config['MYSQL_PASSWORD'] = os.getenv("MYSQL_PASSWORD", "root")

    # IMPORTANT: default to the K8s Service name, not localhost
    app.config['MYSQL_HOST']     = os.getenv("MYSQL_HOST", "mysqlservice")
    app.config['MYSQL_PORT']     = int(os.getenv("MYSQL_PORT", "3306"))

    # Disable autocommit by default; we commit only for DML
    app.config['MYSQL_AUTOCOMMIT'] = False

    mysql = MySQL(app)

# -------------------- Routes --------------------

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/add")
def addEmployee():
    return render_template("registration.html")

@app.route("/reg", methods=["POST"])
def register():
    if not DB_ENABLED:
        return redirect(url_for("index"))

    eid     = request.form["eid"]
    ename   = request.form["ename"]
    esal    = request.form["esal"]
    eaddr   = request.form["eaddr"]
    egender = request.form["egender"]

    con = mysql.connection
    cur = con.cursor()
    try:
        query = "INSERT INTO employee(eid, ename, esal, eaddr, egender) VALUES (%s, %s, %s, %s, %s)"
        cur.execute(query, (eid, ename, esal, eaddr, egender))
        con.commit()
    finally:
        cur.close()

    return redirect(url_for("index"))

@app.route("/show")
def show():
    if not DB_ENABLED:
        return render_template("show.html", employee=[])

    cur = mysql.connection.cursor()
    try:
        cur.execute("SELECT * FROM employee")
        employee = cur.fetchall()
        # no commit() for SELECT
    finally:
        cur.close()

    return render_template("show.html", employee=employee)

@app.route("/delete/<int:eid>")
def deleteEmloyee(eid):
    if DB_ENABLED:
        con = mysql.connection
        cur = con.cursor()
        try:
            cur.execute("DELETE FROM employee WHERE eid=%s", (eid,))
            con.commit()
        finally:
            cur.close()
    return redirect(url_for("show"))

@app.route("/edit/<int:eid>")
def editEmloyee(eid):
    if not DB_ENABLED:
        return render_template("edit.html", emp=None)

    cur = mysql.connection.cursor()
    try:
        cur.execute("SELECT * FROM employee WHERE eid=%s", (eid,))
        employee = cur.fetchone()
    finally:
        cur.close()

    return render_template("edit.html", emp=employee)

@app.route("/update", methods=["POST"])
def updateEmployee():
    if DB_ENABLED:
        eid     = request.form["eid"]
        ename   = request.form["ename"]
        esal    = request.form["esal"]
        eaddr   = request.form["eaddr"]
        egender = request.form["egender"]

        con = mysql.connection
        cur = con.cursor()
        try:
            cur.execute(
                "UPDATE employee SET ename=%s, esal=%s, eaddr=%s, egender=%s WHERE eid=%s",
                (ename, esal, eaddr, egender, eid),
            )
            con.commit()
        finally:
            cur.close()

    return redirect(url_for("show"))

@app.route("/health")
def health():
    if not DB_ENABLED:
        return jsonify(status="ok", db="disabled"), 200
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT 1")
        cur.close()
        return jsonify(status="ok", db="up"), 200
    except Exception as e:
        return jsonify(status="degraded", db_error=str(e)), 500

if __name__ == "__main__":
    # In containers, don’t use debug=True; bind to 0.0.0.0 and use PORT env if present
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)

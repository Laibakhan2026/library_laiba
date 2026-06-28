from flask import Flask, render_template, request, redirect, url_for, flash
from flask_wtf.csrf import CSRFProtect
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'library_secret_key_2024'
app.config['WTF_CSRF_ENABLED'] = True

csrf = CSRFProtect(app)

DATABASE = 'library.db'


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS books (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        title     TEXT    NOT NULL,
        author    TEXT    NOT NULL,
        genre     TEXT,
        price     REAL    DEFAULT 0,
        quantity  INTEGER DEFAULT 1,
        available INTEGER DEFAULT 1,
        added_on  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS members (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        name      TEXT NOT NULL,
        email     TEXT UNIQUE NOT NULL,
        phone     TEXT,
        joined_on TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS issues (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id     INTEGER NOT NULL,
        member_id   INTEGER NOT NULL,
        issue_date  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        return_date TIMESTAMP,
        status      TEXT DEFAULT 'issued',
        FOREIGN KEY (book_id)   REFERENCES books(id),
        FOREIGN KEY (member_id) REFERENCES members(id)
    )''')

    conn.commit()
    conn.close()


# ── DASHBOARD ────────────────────────────────────────────────────────────────

@app.route('/')
def dashboard():
    conn = get_db()
    total_books   = conn.execute('SELECT COUNT(*) FROM books').fetchone()[0]
    total_members = conn.execute('SELECT COUNT(*) FROM members').fetchone()[0]
    active_issues = conn.execute("SELECT COUNT(*) FROM issues WHERE status='issued'").fetchone()[0]
    total_returns = conn.execute("SELECT COUNT(*) FROM issues WHERE status='returned'").fetchone()[0]

    recent_issues = conn.execute('''
        SELECT i.id, b.title, m.name, i.issue_date, i.status
        FROM issues i
        JOIN books   b ON i.book_id   = b.id
        JOIN members m ON i.member_id = m.id
        ORDER BY i.issue_date DESC LIMIT 6
    ''').fetchall()

    low_stock = conn.execute(
        'SELECT * FROM books WHERE available <= 1 ORDER BY available ASC LIMIT 5'
    ).fetchall()

    conn.close()
    return render_template('dashboard.html',
                           total_books=total_books,
                           total_members=total_members,
                           active_issues=active_issues,
                           total_returns=total_returns,
                           recent_issues=recent_issues,
                           low_stock=low_stock)


# ── BOOKS ─────────────────────────────────────────────────────────────────────

@app.route('/books')
def books_index():
    conn  = get_db()
    books = conn.execute('SELECT * FROM books ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('books/index.html', books=books)


@app.route('/books/create', methods=['GET', 'POST'])
def books_create():
    if request.method == 'POST':
        title    = request.form.get('title', '').strip()
        author   = request.form.get('author', '').strip()
        genre    = request.form.get('genre', '').strip()
        price    = request.form.get('price', '0').strip()
        quantity = request.form.get('quantity', '1').strip()

        errors = []
        if not title:
            errors.append('Book title is required.')
        if not author:
            errors.append('Author name is required.')
        if price and not price.replace('.', '', 1).isdigit():
            errors.append('Price must be a numeric value.')
        if quantity and not quantity.isdigit():
            errors.append('Quantity must be a whole number.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return redirect(url_for('books_create'))

        conn = get_db()
        conn.execute(
            'INSERT INTO books (title, author, genre, price, quantity, available) VALUES (?,?,?,?,?,?)',
            (title, author, genre, float(price or 0), int(quantity or 1), int(quantity or 1))
        )
        conn.commit()
        conn.close()
        flash('Book added successfully.', 'success')
        return redirect(url_for('books_index'))

    return render_template('books/create.html')


@app.route('/books/edit/<int:id>', methods=['GET', 'POST'])
def books_edit(id):
    conn = get_db()
    book = conn.execute('SELECT * FROM books WHERE id=?', (id,)).fetchone()

    if book is None:
        conn.close()
        flash('Book not found.', 'danger')
        return redirect(url_for('books_index'))

    if request.method == 'POST':
        title    = request.form.get('title', '').strip()
        author   = request.form.get('author', '').strip()
        genre    = request.form.get('genre', '').strip()
        price    = request.form.get('price', '0').strip()
        quantity = request.form.get('quantity', '1').strip()

        errors = []
        if not title:
            errors.append('Book title is required.')
        if not author:
            errors.append('Author name is required.')
        if price and not price.replace('.', '', 1).isdigit():
            errors.append('Price must be a numeric value.')
        if quantity and not quantity.isdigit():
            errors.append('Quantity must be a whole number.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            conn.close()
            return redirect(url_for('books_edit', id=id))

        conn.execute(
            'UPDATE books SET title=?, author=?, genre=?, price=?, quantity=? WHERE id=?',
            (title, author, genre, float(price or 0), int(quantity or 1), id)
        )
        conn.commit()
        conn.close()
        flash('Book updated successfully.', 'success')
        return redirect(url_for('books_index'))

    conn.close()
    return render_template('books/edit.html', book=book)


@app.route('/books/delete/<int:id>', methods=['POST'])
def books_delete(id):
    conn = get_db()
    conn.execute('DELETE FROM books WHERE id=?', (id,))
    conn.commit()
    conn.close()
    flash('Book deleted successfully.', 'success')
    return redirect(url_for('books_index'))


# ── MEMBERS ───────────────────────────────────────────────────────────────────

@app.route('/members')
def members_index():
    conn    = get_db()
    members = conn.execute('SELECT * FROM members ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('members/index.html', members=members)


@app.route('/members/create', methods=['GET', 'POST'])
def members_create():
    if request.method == 'POST':
        name  = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()

        errors = []
        if not name:
            errors.append('Member name is required.')
        if not email:
            errors.append('Email address is required.')
        elif '@' not in email:
            errors.append('Please enter a valid email address.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return redirect(url_for('members_create'))

        conn = get_db()
        try:
            conn.execute('INSERT INTO members (name, email, phone) VALUES (?,?,?)',
                         (name, email, phone))
            conn.commit()
            flash('Member registered successfully.', 'success')
        except sqlite3.IntegrityError:
            flash('This email address is already registered.', 'danger')
        finally:
            conn.close()
        return redirect(url_for('members_index'))

    return render_template('members/create.html')


@app.route('/members/edit/<int:id>', methods=['GET', 'POST'])
def members_edit(id):
    conn   = get_db()
    member = conn.execute('SELECT * FROM members WHERE id=?', (id,)).fetchone()

    if member is None:
        conn.close()
        flash('Member not found.', 'danger')
        return redirect(url_for('members_index'))

    if request.method == 'POST':
        name  = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()

        errors = []
        if not name:
            errors.append('Member name is required.')
        if not email:
            errors.append('Email address is required.')
        elif '@' not in email:
            errors.append('Please enter a valid email address.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            conn.close()
            return redirect(url_for('members_edit', id=id))

        conn.execute('UPDATE members SET name=?, email=?, phone=? WHERE id=?',
                     (name, email, phone, id))
        conn.commit()
        conn.close()
        flash('Member updated successfully.', 'success')
        return redirect(url_for('members_index'))

    conn.close()
    return render_template('members/edit.html', member=member)


@app.route('/members/delete/<int:id>', methods=['POST'])
def members_delete(id):
    conn = get_db()
    conn.execute('DELETE FROM members WHERE id=?', (id,))
    conn.commit()
    conn.close()
    flash('Member deleted successfully.', 'success')
    return redirect(url_for('members_index'))


# ── ISSUES ────────────────────────────────────────────────────────────────────

@app.route('/issues')
def issues_index():
    conn   = get_db()
    issues = conn.execute('''
        SELECT i.id, b.title AS book_title, m.name AS member_name,
               i.issue_date, i.return_date, i.status
        FROM issues i
        JOIN books   b ON i.book_id   = b.id
        JOIN members m ON i.member_id = m.id
        ORDER BY i.id DESC
    ''').fetchall()
    conn.close()
    return render_template('issues/index.html', issues=issues)


@app.route('/issues/create', methods=['GET', 'POST'])
def issues_create():
    conn    = get_db()
    books   = conn.execute('SELECT * FROM books WHERE available > 0').fetchall()
    members = conn.execute('SELECT * FROM members').fetchall()

    if request.method == 'POST':
        book_id   = request.form.get('book_id')
        member_id = request.form.get('member_id')

        if not book_id or not member_id:
            flash('Please select both a book and a member.', 'danger')
            conn.close()
            return redirect(url_for('issues_create'))

        conn.execute('INSERT INTO issues (book_id, member_id) VALUES (?,?)',
                     (book_id, member_id))
        conn.execute('UPDATE books SET available = available - 1 WHERE id=?', (book_id,))
        conn.commit()
        conn.close()
        flash('Book issued successfully.', 'success')
        return redirect(url_for('issues_index'))

    conn.close()
    return render_template('issues/create.html', books=books, members=members)


@app.route('/issues/return/<int:id>', methods=['POST'])
def issues_return(id):
    conn  = get_db()
    issue = conn.execute('SELECT * FROM issues WHERE id=?', (id,)).fetchone()
    conn.execute("UPDATE issues SET status='returned', return_date=? WHERE id=?",
                 (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), id))
    conn.execute('UPDATE books SET available = available + 1 WHERE id=?', (issue['book_id'],))
    conn.commit()
    conn.close()
    flash('Book returned successfully.', 'success')
    return redirect(url_for('issues_index'))


# ── DATABASE VIEW ─────────────────────────────────────────────────────────────

@app.route('/database')
def database_view():
    conn    = get_db()
    books   = conn.execute('SELECT * FROM books').fetchall()
    members = conn.execute('SELECT * FROM members').fetchall()
    issues  = conn.execute('''
        SELECT i.id, b.title AS book_title, m.name AS member_name,
               i.issue_date, i.return_date, i.status
        FROM issues i
        JOIN books   b ON i.book_id   = b.id
        JOIN members m ON i.member_id = m.id
        ORDER BY i.id DESC
    ''').fetchall()
    conn.close()
    return render_template('database.html', books=books, members=members, issues=issues)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)

import sqlite3
import hashlib
from datetime import datetime

DB_NAME = "pizzashop.db"


def get_conn():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def init_db():
    with get_conn() as conn:
        cur = conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'cashier', 'client')),
                created_at TEXT NOT NULL
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL,
                description TEXT DEFAULT '',
                image_path TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                source TEXT NOT NULL CHECK(source IN ('client', 'pos')),
                status TEXT NOT NULL DEFAULT 'Новий',
                payment_method TEXT NOT NULL,
                discount REAL NOT NULL DEFAULT 0,
                total_price REAL NOT NULL,
                comment TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER,
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                price_at_moment REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
            )
        """)

        # Тестові акаунти, якщо база порожня
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        default_users = [
            ("admin", hash_password("admin123"), "admin", now),
            ("cashier", hash_password("cashier123"), "cashier", now),
            ("client", hash_password("client123"), "client", now),
        ]
        cur.executemany(
            "INSERT OR IGNORE INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
            default_users,
        )

        # Стартове меню, якщо таблиця products порожня
        cur.execute("SELECT COUNT(*) FROM products")
        if cur.fetchone()[0] == 0:
            default_products = [
                ("Маргарита", "Піци", 210.0, "Томатний соус, моцарела, базилік", "", 1),
                ("Пепероні", "Піци", 250.0, "Томатний соус, моцарела, ковбаса пепероні", "", 1),
                ("4 Сири", "Піци", 280.0, "Моцарела, горгонзола, пармезан, чеддер", "", 1),
                ("Кола 0.5л", "Напої", 45.0, "Охолоджений газований напій", "", 1),
                ("Американо", "Напої", 55.0, "Свіжозварена кава 200 мл", "", 1),
                ("Часниковий соус", "Соуси", 25.0, "Класичний білий соус 50 г", "", 1),
            ]
            cur.executemany(
                "INSERT INTO products (name, category, price, description, image_path, is_active) VALUES (?, ?, ?, ?, ?, ?)",
                default_products,
            )


# --- КОРИСТУВАЧІ ---
def authenticate(username: str, password: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, username, role FROM users WHERE username = ? AND password_hash = ?",
            (username.strip(), hash_password(password)),
        ).fetchone()
        return dict(row) if row else None


def register_client(username: str, password: str):
    username = username.strip()
    if not username or len(password) < 4:
        return False, "Логін не має бути порожнім, пароль — від 4 символів."
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, 'client', ?)",
                (username, hash_password(password), now),
            )
        return True, "Акаунт створено! Тепер можна увійти."
    except sqlite3.IntegrityError:
        return False, "Такий логін уже зайнятий."


# --- ТОВАРИ ---
def get_products(only_active=True, category=None):
    query = "SELECT * FROM products WHERE 1=1"
    params = []
    if only_active:
        query += " AND is_active = 1"
    if category and category != "Усі":
        query += " AND category = ?"
        params.append(category)
    query += " ORDER BY category, name"
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(query, params).fetchall()]


def add_product(name: str, category: str, price: float, description: str = "", image_path: str = ""):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO products (name, category, price, description, image_path, is_active) VALUES (?, ?, ?, ?, ?, 1)",
            (name.strip(), category.strip(), float(price), description.strip(), image_path.strip()),
        )


def update_product(product_id: int, name: str, category: str, price: float, description: str, is_active: int = 1):
    with get_conn() as conn:
        conn.execute(
            """UPDATE products
               SET name = ?, category = ?, price = ?, description = ?, is_active = ?
               WHERE id = ?""",
            (name.strip(), category.strip(), float(price), description.strip(), int(is_active), product_id),
        )


def delete_product(product_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))


# --- ВІДГУКИ ---
def add_review(user_id: int | None, username: str, text: str) -> int:
    clean_text = text.strip()
    clean_user = (username or "гість").strip()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO reviews (user_id, username, text, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, clean_user, clean_text, now_str),
        )
        return cur.lastrowid


def get_reviews(limit: int = 100) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, username, text, created_at
            FROM reviews
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


# --- ЗАМОВЛЕННЯ ---
def create_order(user_id, source: str, items: list, payment_method: str, discount: float = 0.0, comment: str = ""):
    """items: список словників {'id': int, 'name': str, 'qty': int, 'price': float}"""
    raw_total = sum(item["qty"] * item["price"] for item in items)
    total_price = max(0.0, round(raw_total - float(discount), 2))
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO orders (user_id, source, status, payment_method, discount, total_price, comment, created_at)
               VALUES (?, ?, 'Новий', ?, ?, ?, ?, ?)""",
            (user_id, source, payment_method, float(discount), total_price, comment.strip(), now),
        )
        order_id = cur.lastrowid

        for item in items:
            cur.execute(
                """INSERT INTO order_items (order_id, product_id, product_name, quantity, price_at_moment)
                   VALUES (?, ?, ?, ?, ?)""",
                (order_id, item["id"], item["name"], int(item["qty"]), float(item["price"])),
            )
    return order_id


def get_orders(status=None, user_id=None):
    query = """
        SELECT o.*, u.username
        FROM orders o
        LEFT JOIN users u ON o.user_id = u.id
        WHERE 1=1
    """
    params = []
    if status and status != "Усі":
        query += " AND o.status = ?"
        params.append(status)
    if user_id is not None:
        query += " AND o.user_id = ?"
        params.append(user_id)
    query += " ORDER BY o.id DESC"
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(query, params).fetchall()]


def get_order_details(order_id: int):
    with get_conn() as conn:
        order = conn.execute(
            """SELECT o.*, u.username
               FROM orders o
               LEFT JOIN users u ON o.user_id = u.id
               WHERE o.id = ?""",
            (order_id,),
        ).fetchone()
        if not order:
            return None, []
        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (order_id,)
        ).fetchall()
        return dict(order), [dict(i) for i in items]


def update_order_status(order_id: int, new_status: str):
    with get_conn() as conn:
        conn.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))


def get_stats():
    today = datetime.now().strftime("%Y-%m-%d")
    with get_conn() as conn:
        total_rev = conn.execute(
            "SELECT COALESCE(SUM(total_price), 0) FROM orders WHERE status != 'Скасовано'"
        ).fetchone()[0]
        today_rev = conn.execute(
            "SELECT COALESCE(SUM(total_price), 0) FROM orders WHERE status != 'Скасовано' AND created_at LIKE ?",
            (f"{today}%",),
        ).fetchone()[0]
        done_count = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE status = 'Готов'"
        ).fetchone()[0]
        cancelled_count = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE status = 'Скасовано'"
        ).fetchone()[0]
        top_items = conn.execute(
            """SELECT product_name, SUM(quantity) as total_qty
               FROM order_items oi
               JOIN orders o ON oi.order_id = o.id
               WHERE o.status != 'Скасовано'
               GROUP BY product_name
               ORDER BY total_qty DESC
               LIMIT 3"""
        ).fetchall()
        return {
            "total_rev": total_rev,
            "today_rev": today_rev,
            "done_count": done_count,
            "cancelled_count": cancelled_count,
            "top_items": [dict(r) for r in top_items],
        }


if __name__ == "__main__":
    init_db()
    print("Базу даних pizzashop.db успішно створено!")
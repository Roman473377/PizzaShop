import os
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

import database as db
import receipt as rc

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

STATUSES = ["Новий", "Готується", "Готов", "Скасовано"]


class PizzaShopApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("PizzaShop — POS / CRM")
        self.geometry("1180x740")
        self.minsize(980, 640)

        db.init_db()

        self.current_user = None
        self.cart = {}  # product_id -> {"id": int, "name": str, "price": float, "qty": int}

        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True)

        self.show_auth_screen()

    def _clear_container(self):
        for w in self.container.winfo_children():
            w.destroy()

    def _make_header(self, title_text: str, subtitle_text: str = ""):
        bar = ctk.CTkFrame(self.container, corner_radius=10)
        bar.pack(fill="x", padx=14, pady=(12, 8))

        left = ctk.CTkFrame(bar, fg_color="transparent")
        left.pack(side="left", padx=14, pady=10)

        ctk.CTkLabel(left, text=title_text, font=ctk.CTkFont(size=20, weight="bold")).pack(anchor="w")
        if subtitle_text:
            ctk.CTkLabel(left, text=subtitle_text, font=ctk.CTkFont(size=12), text_color="gray70").pack(anchor="w")

        ctk.CTkButton(
            bar,
            text="Вийти з акаунта",
            width=130,
            fg_color="#3b3b3b",
            hover_color="#525252",
            command=self.logout,
        ).pack(side="right", padx=14, pady=10)

    def logout(self):
        self.current_user = None
        self.cart.clear()
        self.show_auth_screen()

    def _route_by_role(self):
        role = self.current_user["role"]
        self.cart.clear()
        if role == "client":
            self.show_client_screen()
        elif role == "cashier":
            self.show_pos_screen()
        elif role == "admin":
            self.show_admin_screen()
        else:
            messagebox.showerror("Помилка", f"Невідома роль: {role}")
            self.logout()

    # =========================================================
    # 1. ВХІД ТА РЕЄСТРАЦІЯ
    # =========================================================
    def show_auth_screen(self):
        self._clear_container()

        card = ctk.CTkFrame(self.container, width=420, corner_radius=14)
        card.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(card, text="PIZZASHOP", font=ctk.CTkFont(size=26, weight="bold")).pack(pady=(24, 4))
        ctk.CTkLabel(
            card,
            text="Замовлення, каса та керування меню",
            font=ctk.CTkFont(size=13),
            text_color="gray70",
        ).pack(pady=(0, 14))

        tabs = ctk.CTkTabview(card, width=370, height=270)
        tabs.pack(padx=24, pady=(0, 10))
        tab_login = tabs.add("Вхід")
        tab_reg = tabs.add("Реєстрація")

        # --- Вкладка Вхід ---
        login_user = ctk.CTkEntry(tab_login, placeholder_text="Логін", width=310)
        login_user.pack(pady=(18, 10))

        login_pass = ctk.CTkEntry(tab_login, placeholder_text="Пароль", show="*", width=310)
        login_pass.pack(pady=(0, 14))

        login_msg = ctk.CTkLabel(tab_login, text="", text_color="#ff6b6b", font=ctk.CTkFont(size=12))
        login_msg.pack(pady=(0, 6))

        def do_login(_event=None):
            user = db.authenticate(login_user.get(), login_pass.get())
            if not user:
                login_msg.configure(text="Невірний логін або пароль.")
                return
            self.current_user = user
            self._route_by_role()

        login_pass.bind("<Return>", do_login)
        ctk.CTkButton(tab_login, text="Увійти", width=310, height=36, command=do_login).pack()

        # --- Вкладка Реєстрація ---
        reg_user = ctk.CTkEntry(tab_reg, placeholder_text="Новий логін", width=310)
        reg_user.pack(pady=(16, 10))

        reg_pass = ctk.CTkEntry(tab_reg, placeholder_text="Пароль (мін. 4 символи)", show="*", width=310)
        reg_pass.pack(pady=(0, 14))

        reg_msg = ctk.CTkLabel(tab_reg, text="", font=ctk.CTkFont(size=12))
        reg_msg.pack(pady=(0, 6))

        def do_register():
            ok, msg = db.register_client(reg_user.get(), reg_pass.get())
            reg_msg.configure(text=msg, text_color="#51cf66" if ok else "#ff6b6b")
            if ok:
                reg_user.delete(0, "end")
                reg_pass.delete(0, "end")

        ctk.CTkButton(tab_reg, text="Створити клієнтський акаунт", width=310, height=36, command=do_register).pack()

        hint = ctk.CTkLabel(
            card,
            text="Тестові акаунти:\nАдмін: admin / admin123   |   Каса: cashier / cashier123\nКлієнт: client / client123",
            font=ctk.CTkFont(size=11),
            text_color="gray65",
            justify="center",
        )
        hint.pack(pady=(4, 20))

    # =========================================================
    # 2. КЛІЄНТСЬКИЙ РЕЖИМ
    # =========================================================
    def show_client_screen(self):
        self._clear_container()
        self._make_header(
            "PizzaShop — Меню та замовлення",
            f"Клієнт: {self.current_user['username']}",
        )

        notebook = ctk.CTkTabview(self.container)
        notebook.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        tab_menu = notebook.add("Меню та кошик")
        tab_orders = notebook.add("Мої замовлення")
        tab_reviews = notebook.add("Відгуки")

        self._build_client_menu_tab(tab_menu)
        self._build_client_orders_tab(tab_orders)
        self._build_client_reviews_tab(tab_reviews)

    def _build_client_menu_tab(self, parent):
        parent.grid_columnconfigure(0, weight=3)
        parent.grid_columnconfigure(1, weight=2)
        parent.grid_rowconfigure(1, weight=1)

        # Фільтр категорій
        cat_bar = ctk.CTkFrame(parent, fg_color="transparent")
        cat_bar.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))

        selected_cat = tk.StringVar(value="Усі")
        cards_scroll = ctk.CTkScrollableFrame(parent, label_text="Позиції меню")
        cards_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=(4, 8))

        # Правий блок — кошик
        cart_panel = ctk.CTkFrame(parent, corner_radius=12)
        cart_panel.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=8, pady=8)

        ctk.CTkLabel(cart_panel, text="Ваш кошик", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(14, 6))
        cart_items_scroll = ctk.CTkScrollableFrame(cart_panel, height=300)
        cart_items_scroll.pack(fill="both", expand=True, padx=12, pady=6)

        comment_entry = ctk.CTkEntry(cart_panel, placeholder_text="Коментар (наприклад, без цибулі)")
        comment_entry.pack(fill="x", padx=12, pady=(6, 6))

        pay_var = tk.StringVar(value="Готівка")
        ctk.CTkSegmentedButton(cart_panel, values=["Готівка", "Картка"], variable=pay_var).pack(
            fill="x", padx=12, pady=(0, 8)
        )

        total_lbl = ctk.CTkLabel(cart_panel, text="Разом: 0.00 грн", font=ctk.CTkFont(size=17, weight="bold"))
        total_lbl.pack(pady=(2, 8))

        def render_cart():
            for w in cart_items_scroll.winfo_children():
                w.destroy()

            if not self.cart:
                ctk.CTkLabel(cart_items_scroll, text="Кошик порожній", text_color="gray65").pack(pady=30)
                total_lbl.configure(text="Разом: 0.00 грн")
                return

            total = 0.0
            for pid, item in list(self.cart.items()):
                line_sum = round(item["price"] * item["qty"], 2)
                total += line_sum

                row = ctk.CTkFrame(cart_items_scroll)
                row.pack(fill="x", pady=4, padx=2)

                ctk.CTkLabel(
                    row,
                    text=f"{item['name']} ({line_sum:.2f} грн)",
                    font=ctk.CTkFont(size=13, weight="bold"),
                    anchor="w",
                ).pack(side="left", padx=8, pady=6)

                ctk.CTkButton(
                    row, text="✕", width=28, fg_color="#7f1d1d", hover_color="#991b1b",
                    command=lambda p=pid: (self.cart.pop(p, None), render_cart())
                ).pack(side="right", padx=(2, 6), pady=6)

                ctk.CTkButton(
                    row, text="+", width=28,
                    command=lambda p=pid: (self.cart[p].__setitem__("qty", self.cart[p]["qty"] + 1), render_cart())
                ).pack(side="right", padx=2, pady=6)

                ctk.CTkLabel(row, text=str(item["qty"]), width=24).pack(side="right", padx=2)

                def _dec(p=pid):
                    if self.cart[p]["qty"] > 1:
                        self.cart[p]["qty"] -= 1
                    else:
                        self.cart.pop(p, None)
                    render_cart()

                ctk.CTkButton(row, text="-", width=28, command=_dec).pack(side="right", padx=2, pady=6)

            total_lbl.configure(text=f"Разом: {total:.2f} грн")

        def add_to_cart(prod: dict):
            pid = prod["id"]
            if pid in self.cart:
                self.cart[pid]["qty"] += 1
            else:
                self.cart[pid] = {
                    "id": pid,
                    "name": prod["name"],
                    "price": float(prod["price"]),
                    "qty": 1,
                }
            render_cart()

        def render_menu():
            for w in cards_scroll.winfo_children():
                w.destroy()
            products = db.get_products(only_active=True, category=selected_cat.get())
            if not products:
                ctk.CTkLabel(cards_scroll, text="У цій категорії поки немає позицій.", text_color="gray65").pack(pady=20)
                return
            for p in products:
                card = ctk.CTkFrame(cards_scroll, corner_radius=10)
                card.pack(fill="x", padx=4, pady=5)

                info = ctk.CTkFrame(card, fg_color="transparent")
                info.pack(side="left", fill="both", expand=True, padx=12, pady=10)

                ctk.CTkLabel(info, text=f"{p['name']}  •  {p['price']:.2f} грн", font=ctk.CTkFont(size=15, weight="bold")).pack(
                    anchor="w"
                )
                if p.get("description"):
                    ctk.CTkLabel(info, text=p["description"], font=ctk.CTkFont(size=12), text_color="gray70", wraplength=420).pack(
                        anchor="w", pady=(2, 0)
                    )

                ctk.CTkButton(
                    card,
                    text="+ Додати",
                    width=105,
                    command=lambda item=p: add_to_cart(item),
                ).pack(side="right", padx=12, pady=10)

        def submit_order():
            if not self.cart:
                messagebox.showwarning("Кошик порожній", "Додайте хоча б одну позицію до замовлення.")
                return
            order_id = db.create_order(
                user_id=self.current_user["id"],
                source="client",
                items=list(self.cart.values()),
                payment_method=pay_var.get(),
                discount=0.0,
                comment=comment_entry.get(),
            )
            self.cart.clear()
            comment_entry.delete(0, "end")
            render_cart()
            messagebox.showinfo("Замовлення оформлено", f"Замовлення #{order_id} успішно створено!")

        categories = ["Усі", "Піци", "Напої", "Соуси"]
        for c in categories:
            ctk.CTkRadioButton(
                cat_bar,
                text=c,
                variable=selected_cat,
                value=c,
                command=render_menu,
            ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            cart_panel,
            text="Оформити замовлення",
            height=42,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#1f7a4c",
            hover_color="#26965e",
            command=submit_order,
        ).pack(fill="x", padx=12, pady=(0, 14))

        render_menu()
        render_cart()

    def _build_client_orders_tab(self, parent):
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=(10, 4))

        scroll = ctk.CTkScrollableFrame(parent)
        scroll.pack(fill="both", expand=True, padx=10, pady=8)

        def refresh_orders():
            for w in scroll.winfo_children():
                w.destroy()
            orders = db.get_orders(user_id=self.current_user["id"])
            if not orders:
                ctk.CTkLabel(scroll, text="У вас ще немає замовлень.", text_color="gray65").pack(pady=24)
                return
            for o in orders:
                _, items = db.get_order_details(o["id"])
                items_str = ", ".join(f"{i['product_name']} x{i['quantity']}" for i in items)

                box = ctk.CTkFrame(scroll, corner_radius=10)
                box.pack(fill="x", pady=5, padx=4)
                ctk.CTkLabel(
                    box,
                    text=f"Замовлення #{o['id']}  |  Статус: {o['status']}  |  Сума: {o['total_price']:.2f} грн",
                    font=ctk.CTkFont(size=14, weight="bold"),
                ).pack(anchor="w", padx=12, pady=(8, 2))
                ctk.CTkLabel(
                    box,
                    text=f"Дата: {o['created_at']}  |  Оплата: {o['payment_method']}\nСклад: {items_str}",
                    font=ctk.CTkFont(size=12),
                    text_color="gray75",
                    justify="left",
                ).pack(anchor="w", padx=12, pady=(0, 8))

        ctk.CTkButton(top, text="Оновити список", width=140, command=refresh_orders).pack(side="left")
        refresh_orders()

    def _build_client_reviews_tab(self, parent):
        form_card = ctk.CTkFrame(parent, corner_radius=12)
        form_card.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkLabel(
            form_card,
            text="Залишити відгук",
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(anchor="w", padx=14, pady=(10, 4))

        review_box = ctk.CTkTextbox(form_card, height=76)
        review_box.pack(fill="x", padx=14, pady=(0, 8))

        list_scroll = ctk.CTkScrollableFrame(parent)
        list_scroll.pack(fill="both", expand=True, padx=12, pady=(4, 12))

        def render_reviews():
            for w in list_scroll.winfo_children():
                w.destroy()
            reviews = db.get_reviews()
            if not reviews:
                ctk.CTkLabel(list_scroll, text="Відгуків поки немає.", text_color="gray65").pack(pady=24)
                return

            for r in reviews:
                card = ctk.CTkFrame(list_scroll, corner_radius=10)
                card.pack(fill="x", pady=5, padx=4)

                ctk.CTkLabel(
                    card,
                    text=f"{r['username']}  •  {r['created_at']}",
                    font=ctk.CTkFont(size=12, weight="bold"),
                    text_color="#60a5fa",
                ).pack(anchor="w", padx=12, pady=(8, 2))

                ctk.CTkLabel(
                    card,
                    text=r["text"],
                    font=ctk.CTkFont(size=13),
                    justify="left",
                    wraplength=760,
                ).pack(anchor="w", padx=12, pady=(0, 8))

        def submit_review():
            txt = review_box.get("1.0", "end").strip()
            if not txt:
                messagebox.showwarning("Порожній відгук", "Напишіть текст відгуку.")
                return
            user = self.current_user or {}
            login = user.get("username") or user.get("login") or "гість"
            db.add_review(user_id=user.get("id"), username=login, text=txt)
            review_box.delete("1.0", "end")
            render_reviews()
            messagebox.showinfo("Дякуємо", "Відгук додано.")

        ctk.CTkButton(
            form_card,
            text="Надіслати відгук",
            width=160,
            command=submit_review,
        ).pack(anchor="e", padx=14, pady=(0, 12))

        render_reviews()

    # =========================================================
    # 3. КАСА (POS) ТА ДРУК ЧЕКІВ
    # =========================================================
    def show_pos_screen(self):
        self._clear_container()
        self._make_header(
            "PizzaShop — Каса (POS)",
            f"Касир: {self.current_user['username']}  |  Ч/Б друк чеків",
        )

        notebook = ctk.CTkTabview(self.container)
        notebook.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        tab_pos = notebook.add("Новий чек")
        tab_active = notebook.add("Активні замовлення")

        self._build_pos_new_tab(tab_pos)
        self._build_pos_orders_tab(tab_active)

    def _build_pos_new_tab(self, parent):
        parent.grid_columnconfigure(0, weight=3)
        parent.grid_columnconfigure(1, weight=2)
        parent.grid_rowconfigure(1, weight=1)

        cat_var = tk.StringVar(value="Усі")
        cat_bar = ctk.CTkFrame(parent, fg_color="transparent")
        cat_bar.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))

        search_entry = ctk.CTkEntry(cat_bar, placeholder_text="Пошук товару...", width=210)
        search_entry.pack(side="right", padx=(8, 0))

        grid_scroll = ctk.CTkScrollableFrame(parent, label_text="Швидкий вибір позицій")
        grid_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=(4, 8))

        # Права колонка каси
        pos_panel = ctk.CTkFrame(parent, corner_radius=12)
        pos_panel.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=8, pady=8)

        ctk.CTkLabel(pos_panel, text="Поточний чек", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(12, 4))
        lines_scroll = ctk.CTkScrollableFrame(pos_panel, height=220)
        lines_scroll.pack(fill="both", expand=True, padx=12, pady=4)

        disc_entry = ctk.CTkEntry(pos_panel, placeholder_text="Знижка, грн (наприклад, 20)")
        disc_entry.pack(fill="x", padx=12, pady=4)

        pay_var = tk.StringVar(value="Готівка")
        ctk.CTkSegmentedButton(pos_panel, values=["Готівка", "Картка"], variable=pay_var).pack(
            fill="x", padx=12, pady=4
        )

        cash_entry = ctk.CTkEntry(pos_panel, placeholder_text="Отримано готівкою, грн")
        cash_entry.pack(fill="x", padx=12, pady=4)

        change_lbl = ctk.CTkLabel(pos_panel, text="Решта: 0.00 грн", font=ctk.CTkFont(size=13), text_color="gray75")
        change_lbl.pack(pady=2)

        total_lbl = ctk.CTkLabel(pos_panel, text="До сплати: 0.00 грн", font=ctk.CTkFont(size=17, weight="bold"))
        total_lbl.pack(pady=(2, 6))

        def _calc_totals(*_args):
            raw = sum(i["price"] * i["qty"] for i in self.cart.values())
            try:
                disc = max(0.0, float(disc_entry.get().strip().replace(",", ".") or 0))
            except ValueError:
                disc = 0.0
            due = max(0.0, round(raw - disc, 2))
            total_lbl.configure(text=f"До сплати: {due:.2f} грн")

            if pay_var.get() == "Готівка":
                try:
                    paid = float(cash_entry.get().strip().replace(",", ".") or 0)
                except ValueError:
                    paid = 0.0
                change = max(0.0, round(paid - due, 2))
                change_lbl.configure(text=f"Решта: {change:.2f} грн")
            else:
                change_lbl.configure(text="Безготівковий розрахунок")

        disc_entry.bind("<KeyRelease>", _calc_totals)
        cash_entry.bind("<KeyRelease>", _calc_totals)
        pay_var.trace_add("write", _calc_totals)

        def render_lines():
            for w in lines_scroll.winfo_children():
                w.destroy()
            if not self.cart:
                ctk.CTkLabel(lines_scroll, text="Оберіть позиції зліва", text_color="gray65").pack(pady=24)
                _calc_totals()
                return

            for pid, item in list(self.cart.items()):
                row = ctk.CTkFrame(lines_scroll)
                row.pack(fill="x", pady=3, padx=2)
                ctk.CTkLabel(
                    row,
                    text=f"{item['name']}  x{item['qty']}  = {item['price']*item['qty']:.2f} грн",
                    font=ctk.CTkFont(size=13),
                ).pack(side="left", padx=8, pady=6)
                ctk.CTkButton(
                    row, text="✕", width=26, fg_color="#7f1d1d", hover_color="#991b1b",
                    command=lambda p=pid: (self.cart.pop(p, None), render_lines())
                ).pack(side="right", padx=6, pady=6)
                ctk.CTkButton(
                    row, text="+", width=26,
                    command=lambda p=pid: (self.cart[p].__setitem__("qty", self.cart[p]["qty"] + 1), render_lines())
                ).pack(side="right", padx=2, pady=6)
            _calc_totals()

        def add_pos_item(prod: dict):
            pid = prod["id"]
            if pid in self.cart:
                self.cart[pid]["qty"] += 1
            else:
                self.cart[pid] = {
                    "id": pid,
                    "name": prod["name"],
                    "price": float(prod["price"]),
                    "qty": 1,
                }
            render_lines()

        def render_tiles(*_args):
            for w in grid_scroll.winfo_children():
                w.destroy()
            query = search_entry.get().strip().lower()
            products = db.get_products(only_active=True, category=cat_var.get())
            if query:
                products = [
                    p for p in products
                    if query in str(p["name"]).lower() or query in str(p.get("description") or "").lower()
                ]
            if not products:
                ctk.CTkLabel(grid_scroll, text="Нічого не знайдено.", text_color="gray65").grid(
                    row=0, column=0, columnspan=3, pady=24
                )
                return

            cols = 3
            for idx, p in enumerate(products):
                r, c = divmod(idx, cols)
                btn = ctk.CTkButton(
                    grid_scroll,
                    text=f"{p['name']}\n{p['price']:.2f} грн",
                    height=82,
                    font=ctk.CTkFont(size=14, weight="bold"),
                    command=lambda item=p: add_pos_item(item),
                )
                btn.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
            for c in range(cols):
                grid_scroll.grid_columnconfigure(c, weight=1)

        search_entry.bind("<KeyRelease>", render_tiles)

        def checkout_and_print():
            if not self.cart:
                messagebox.showwarning("Порожній чек", "Додайте хоча б одну позицію.")
                return
            try:
                disc = max(0.0, float(disc_entry.get().strip().replace(",", ".") or 0))
            except ValueError:
                messagebox.showerror("Помилка", "Некоректне значення знижки.")
                return

            paid_cash = None
            if pay_var.get() == "Готівка":
                raw_cash = cash_entry.get().strip().replace(",", ".")
                if raw_cash:
                    try:
                        paid_cash = float(raw_cash)
                    except ValueError:
                        messagebox.showerror("Помилка", "Некоректна сума отриманої готівки.")
                        return

            order_id = db.create_order(
                user_id=self.current_user["id"],
                source="pos",
                items=list(self.cart.values()),
                payment_method=pay_var.get(),
                discount=disc,
                comment="Оформлено на касі",
            )
            order, items = db.get_order_details(order_id)
            ok, p_msg = rc.print_receipt_direct(order, items, paid_cash=paid_cash)
            messagebox.showinfo("Готово", p_msg) if ok else messagebox.showwarning("Увага", p_msg)

            self.cart.clear()
            disc_entry.delete(0, "end")
            cash_entry.delete(0, "end")
            render_lines()

        for c in ["Усі", "Піци", "Напої", "Соуси"]:
            ctk.CTkRadioButton(cat_bar, text=c, variable=cat_var, value=c, command=render_tiles).pack(
                side="left", padx=(0, 12)
            )

        ctk.CTkButton(
            pos_panel,
            text="Оформити і друкувати чек",
            height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#1f7a4c",
            hover_color="#26965e",
            command=checkout_and_print,
        ).pack(fill="x", padx=12, pady=(4, 12))

        render_tiles()
        render_lines()

    def _build_pos_orders_tab(self, parent):
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=(10, 4))

        search_order = ctk.CTkEntry(top, placeholder_text="Пошук за #ID, статусом або назвою...", width=280)
        search_order.pack(side="left", padx=(0, 8))

        scroll = ctk.CTkScrollableFrame(parent)
        scroll.pack(fill="both", expand=True, padx=10, pady=8)

        def refresh(*_args):
            for w in scroll.winfo_children():
                w.destroy()
            query = search_order.get().strip().lower().lstrip("#")
            orders = db.get_orders()
            shown = 0
            for o in orders:
                _, items = db.get_order_details(o["id"])
                items_str = ", ".join(f"{i['product_name']} x{i['quantity']}" for i in items)

                if query:
                    haystack = f"{o['id']} {o['status']} {o['payment_method']} {items_str}".lower()
                    if query not in haystack:
                        continue

                shown += 1
                row = ctk.CTkFrame(scroll, corner_radius=10)
                row.pack(fill="x", pady=4, padx=4)

                left = ctk.CTkFrame(row, fg_color="transparent")
                left.pack(side="left", fill="both", expand=True, padx=10, pady=8)

                ctk.CTkLabel(
                    left,
                    text=f"#{o['id']}  |  {o['total_price']:.2f} грн  |  {o['payment_method']}  |  {o['created_at']}",
                    font=ctk.CTkFont(size=13, weight="bold"),
                ).pack(anchor="w")
                ctk.CTkLabel(left, text=items_str, font=ctk.CTkFont(size=12), text_color="gray75").pack(anchor="w")

                status_var = tk.StringVar(value=o["status"])
                ctk.CTkOptionMenu(
                    row,
                    values=STATUSES,
                    variable=status_var,
                    width=130,
                    command=lambda val, oid=o["id"]: db.update_order_status(oid, val),
                ).pack(side="right", padx=6, pady=8)

                def _reprint(oid=o["id"]):
                    order, o_items = db.get_order_details(oid)
                    ok, msg = rc.print_receipt_direct(order, o_items)
                    messagebox.showinfo("Друк чека", msg) if ok else messagebox.showwarning("Помилка", msg)

                ctk.CTkButton(row, text="Друк чека", width=95, command=_reprint).pack(side="right", padx=4, pady=8)

            if shown == 0:
                ctk.CTkLabel(scroll, text="Замовлень за запитом не знайдено.", text_color="gray65").pack(pady=24)

        search_order.bind("<KeyRelease>", refresh)
        ctk.CTkButton(top, text="Оновити", width=120, command=refresh).pack(side="left")
        refresh()

    # =========================================================
    # 4. АДМІН-ПАНЕЛЬ
    # =========================================================
    def show_admin_screen(self):
        self._clear_container()
        self._make_header(
            "PizzaShop — Адмін-панель",
            f"Адміністратор: {self.current_user['username']}",
        )

        notebook = ctk.CTkTabview(self.container)
        notebook.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        tab_orders = notebook.add("Замовлення")
        tab_menu = notebook.add("Меню")
        tab_stats = notebook.add("Статистика")
        tab_reviews = notebook.add("Відгуки")

        self._build_admin_orders_tab(tab_orders)
        self._build_admin_menu_tab(tab_menu)
        self._build_admin_stats_tab(tab_stats)
        self._build_admin_reviews_tab(tab_reviews)

    def _build_admin_orders_tab(self, parent):
        filter_bar = ctk.CTkFrame(parent, fg_color="transparent")
        filter_bar.pack(fill="x", padx=10, pady=(10, 4))

        status_filter = tk.StringVar(value="Усі")
        scroll = ctk.CTkScrollableFrame(parent)
        scroll.pack(fill="both", expand=True, padx=10, pady=8)

        def load_orders():
            for w in scroll.winfo_children():
                w.destroy()
            orders = db.get_orders(status=status_filter.get())
            if not orders:
                ctk.CTkLabel(scroll, text="Замовлень за цим фільтром немає.", text_color="gray65").pack(pady=24)
                return

            for o in orders:
                _, items = db.get_order_details(o["id"])
                items_str = ", ".join(f"{i['product_name']} x{i['quantity']}" for i in items)

                card = ctk.CTkFrame(scroll, corner_radius=10)
                card.pack(fill="x", pady=5, padx=4)

                info = ctk.CTkFrame(card, fg_color="transparent")
                info.pack(side="left", fill="both", expand=True, padx=12, pady=8)

                ctk.CTkLabel(
                    info,
                    text=f"Замовлення #{o['id']}  |  {o['total_price']:.2f} грн  |  {o['payment_method']}  |  {o['created_at']}",
                    font=ctk.CTkFont(size=14, weight="bold"),
                ).pack(anchor="w")
                ctk.CTkLabel(info, text=f"Склад: {items_str}", font=ctk.CTkFont(size=12), text_color="gray75").pack(
                    anchor="w"
                )
                if o.get("comment"):
                    ctk.CTkLabel(
                        info, text=f"Коментар: {o['comment']}", font=ctk.CTkFont(size=12), text_color="#fbbf24"
                    ).pack(anchor="w")

                st_var = tk.StringVar(value=o["status"])
                ctk.CTkOptionMenu(
                    card,
                    values=STATUSES,
                    variable=st_var,
                    width=130,
                    command=lambda val, oid=o["id"]: db.update_order_status(oid, val),
                ).pack(side="right", padx=8, pady=8)

                def _print_check(oid=o["id"]):
                    order, o_items = db.get_order_details(oid)
                    ok, msg = rc.print_receipt_direct(order, o_items)
                    messagebox.showinfo("Друк", msg) if ok else messagebox.showwarning("Помилка", msg)

                ctk.CTkButton(card, text="Друк", width=85, command=_print_check).pack(side="right", padx=6, pady=8)

        for st in ["Усі"] + STATUSES:
            ctk.CTkRadioButton(
                filter_bar, text=st, variable=status_filter, value=st, command=load_orders
            ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(filter_bar, text="Оновити", width=110, command=load_orders).pack(side="right")
        load_orders()

    def _build_admin_menu_tab(self, parent):
        parent.grid_columnconfigure(0, weight=3)
        parent.grid_columnconfigure(1, weight=2)
        parent.grid_rowconfigure(0, weight=1)

        list_scroll = ctk.CTkScrollableFrame(parent, label_text="Усі позиції меню")
        list_scroll.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

        form = ctk.CTkFrame(parent, corner_radius=12)
        form.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)

        editing_id = {"id": None}
        form_title = ctk.CTkLabel(form, text="Додати позицію", font=ctk.CTkFont(size=17, weight="bold"))
        form_title.pack(pady=(14, 8))

        name_e = ctk.CTkEntry(form, placeholder_text="Назва (наприклад, Діабло)")
        name_e.pack(fill="x", padx=14, pady=5)

        cat_menu = ctk.CTkOptionMenu(form, values=["Піци", "Напої", "Соуси", "Закуски"])
        cat_menu.pack(fill="x", padx=14, pady=5)

        price_e = ctk.CTkEntry(form, placeholder_text="Ціна, грн (наприклад, 240)")
        price_e.pack(fill="x", padx=14, pady=5)

        desc_e = ctk.CTkEntry(form, placeholder_text="Опис / склад")
        desc_e.pack(fill="x", padx=14, pady=5)

        active_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(form, text="Активна в меню", variable=active_var).pack(anchor="w", padx=14, pady=6)

        def clear_form():
            editing_id["id"] = None
            form_title.configure(text="Додати позицію")
            name_e.delete(0, "end")
            cat_menu.set("Піци")
            price_e.delete(0, "end")
            desc_e.delete(0, "end")
            active_var.set(True)

        def start_edit(p: dict):
            editing_id["id"] = p["id"]
            form_title.configure(text=f"Редагування #{p['id']}")
            name_e.delete(0, "end")
            name_e.insert(0, p["name"])
            cat_menu.set(p["category"])
            price_e.delete(0, "end")
            price_e.insert(0, str(p["price"]))
            desc_e.delete(0, "end")
            desc_e.insert(0, p.get("description") or "")
            active_var.set(bool(p.get("is_active", 1)))

        def save_product():
            name = name_e.get().strip()
            if not name:
                messagebox.showwarning("Помилка", "Вкажіть назву позиції.")
                return
            try:
                price = float(price_e.get().strip().replace(",", "."))
                if price <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Помилка", "Вкажіть коректну додатну ціну.")
                return

            if editing_id["id"] is None:
                db.add_product(name, cat_menu.get(), price, desc_e.get())
                messagebox.showinfo("Готово", "Позицію додано до меню.")
            else:
                db.update_product(
                    editing_id["id"],
                    name,
                    cat_menu.get(),
                    price,
                    desc_e.get(),
                    1 if active_var.get() else 0,
                )
                messagebox.showinfo("Готово", "Позицію оновлено.")
            clear_form()
            render_products()

        def remove_product(pid: int):
            if messagebox.askyesno("Підтвердження", "Видалити цю позицію з меню?"):
                db.delete_product(pid)
                if editing_id["id"] == pid:
                    clear_form()
                render_products()

        def render_products():
            for w in list_scroll.winfo_children():
                w.destroy()
            for p in db.get_products(only_active=False):
                row = ctk.CTkFrame(list_scroll, corner_radius=8)
                row.pack(fill="x", pady=4, padx=4)

                status_tag = "" if p["is_active"] else " [ПРИХОВАНО]"
                txt = ctk.CTkFrame(row, fg_color="transparent")
                txt.pack(side="left", fill="both", expand=True, padx=10, pady=8)

                ctk.CTkLabel(
                    txt,
                    text=f"{p['name']} ({p['category']}) — {p['price']:.2f} грн{status_tag}",
                    font=ctk.CTkFont(size=13, weight="bold"),
                ).pack(anchor="w")
                if p.get("description"):
                    ctk.CTkLabel(txt, text=p["description"], font=ctk.CTkFont(size=12), text_color="gray70").pack(
                        anchor="w"
                    )

                ctk.CTkButton(
                    row,
                    text="Видалити",
                    width=80,
                    fg_color="#7f1d1d",
                    hover_color="#991b1b",
                    command=lambda pid=p["id"]: remove_product(pid),
                ).pack(side="right", padx=6, pady=8)

                ctk.CTkButton(
                    row,
                    text="Змінити",
                    width=80,
                    command=lambda item=p: start_edit(item),
                ).pack(side="right", padx=2, pady=8)

        ctk.CTkButton(
            form,
            text="Зберегти позицію",
            height=38,
            fg_color="#1f7a4c",
            hover_color="#26965e",
            command=save_product,
        ).pack(fill="x", padx=14, pady=(10, 6))

        ctk.CTkButton(
            form,
            text="Очистити форму",
            height=32,
            fg_color="#374151",
            hover_color="#4b5563",
            command=clear_form,
        ).pack(fill="x", padx=14, pady=(0, 14))

        render_products()

    def _build_admin_stats_tab(self, parent):
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(12, 6))

        body = ctk.CTkFrame(parent, corner_radius=12)
        body.pack(fill="both", expand=True, padx=12, pady=8)

        def refresh_stats():
            for w in body.winfo_children():
                w.destroy()
            st = db.get_stats()

            ctk.CTkLabel(body, text="Ключові показники", font=ctk.CTkFont(size=18, weight="bold")).pack(
                anchor="w", padx=18, pady=(16, 10)
            )
            ctk.CTkLabel(
                body,
                text=f"Виручка за сьогодні: {st['today_rev']:.2f} грн\n"
                     f"Загальна виручка (без скасованих): {st['total_rev']:.2f} грн\n"
                     f"Виконано замовлень («Готов»): {st['done_count']}\n"
                     f"Скасовано замовлень: {st['cancelled_count']}",
                font=ctk.CTkFont(size=15),
                justify="left",
            ).pack(anchor="w", padx=18, pady=(0, 16))

            ctk.CTkLabel(body, text="Топ-3 популярні позиції", font=ctk.CTkFont(size=16, weight="bold")).pack(
                anchor="w", padx=18, pady=(6, 6)
            )
            if not st["top_items"]:
                ctk.CTkLabel(body, text="Поки немає продажів.", text_color="gray65").pack(anchor="w", padx=18)
            else:
                for idx, item in enumerate(st["top_items"], start=1):
                    ctk.CTkLabel(
                        body,
                        text=f"{idx}. {item['product_name']} — {item['total_qty']} шт.",
                        font=ctk.CTkFont(size=14),
                    ).pack(anchor="w", padx=24, pady=2)

        ctk.CTkButton(top, text="Оновити статистику", width=160, command=refresh_stats).pack(side="left")
        refresh_stats()

    def _build_admin_reviews_tab(self, parent):
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(10, 4))

        scroll = ctk.CTkScrollableFrame(parent)
        scroll.pack(fill="both", expand=True, padx=12, pady=8)

        def refresh():
            for w in scroll.winfo_children():
                w.destroy()
            reviews = db.get_reviews()
            if not reviews:
                ctk.CTkLabel(scroll, text="Відгуків поки немає.", text_color="gray65").pack(pady=24)
                return

            for r in reviews:
                card = ctk.CTkFrame(scroll, corner_radius=10)
                card.pack(fill="x", pady=5, padx=4)

                ctk.CTkLabel(
                    card,
                    text=f"#{r['id']}  |  Логін: {r['username']}  |  {r['created_at']}",
                    font=ctk.CTkFont(size=12, weight="bold"),
                ).pack(anchor="w", padx=12, pady=(8, 2))

                ctk.CTkLabel(
                    card,
                    text=r["text"],
                    font=ctk.CTkFont(size=13),
                    justify="left",
                    wraplength=820,
                ).pack(anchor="w", padx=12, pady=(0, 8))

        ctk.CTkButton(top, text="Оновити", width=110, command=refresh).pack(side="right")
        refresh()


if __name__ == "__main__":
    app = PizzaShopApp()
    app.mainloop()
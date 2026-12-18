from datetime import datetime
import win32print
import win32ui
import win32con
import textwrap


def _wrap_line(text: str, max_chars: int = 26) -> list[str]:
    if not text:
        return []
    return textwrap.wrap(text, width=max_chars) 


def format_receipt_lines(order: dict, items: list, paid_cash: float = None) -> list[str]:
    lines = [
        "          PIZZASHOP",
        "   Фіскальний / внутрішній чек",
        "-" * 36,
        f"Замовлення: #{order['id']}",
        f"Дата: {order['created_at']}",
        f"Джерело: {'Каса (POS)' if order.get('source') == 'pos' else 'Клієнт'} ({order.get('username') or 'гість'})",
        f"Статус: {order['status']}",
        "-" * 36,
    ]

    for item in items:
        name = str(item["product_name"])[:34]
        qty = int(item["quantity"])
        price = float(item["price_at_moment"])
        line_sum = round(qty * price, 2)
        for line in _wrap_line(name):
            lines.append(line)
        lines.append(f"  {qty} x {price:.2f} = {line_sum:.2f} грн")

    lines.append("-" * 36)

    discount = float(order.get("discount") or 0.0)
    total = float(order["total_price"])
    if discount > 0:
        lines.append(f"Знижка: -{discount:.2f} грн")
    lines.append(f"РАЗОМ: {total:.2f} грн")
    lines.append(f"Оплата: {order['payment_method']}")

    if paid_cash is not None and order["payment_method"] == "Готівка":
        change = max(0.0, round(float(paid_cash) - total, 2))
        lines.append(f"Отримано: {float(paid_cash):.2f} грн")
        lines.append(f"Решта: {change:.2f} грн")

    if order.get("comment"):
        lines.append("-" * 36)
        lines.append(f"Коментар: {str(order['comment'])[:32]}")

    lines.extend([
        "-" * 36,
        "     Дякуємо за замовлення!",
        f"     Друк: {datetime.now().strftime('%H:%M:%S')}",
    ])
    return lines


def print_receipt_direct(order: dict, items: list, paid_cash: float = None, printer_name: str = None) -> tuple[bool, str]:
    try:
        target_printer = printer_name or win32print.GetDefaultPrinter()
        lines = format_receipt_lines(order, items, paid_cash=paid_cash)

        hdc = win32ui.CreateDC()
        hdc.CreatePrinterDC(target_printer)

        hdc.StartDoc(f"PizzaShop Check #{order['id']}")
        hdc.StartPage()

        # Моноширинный шрифт, чтобы столбцы и "---" шли ровно
        font = win32ui.CreateFont({
            "name": "Consolas",
            "height": 176,
            "weight": win32con.FW_NORMAL,
        })
        hdc.SelectObject(font)

        x = 120
        y = 120
        line_step = 176

        for line in lines:
            hdc.TextOut(x, y, line)
            y += line_step

        hdc.EndPage()
        hdc.EndDoc()
        hdc.DeleteDC()
        return True, f"Чек #{order['id']} відправлено на принтер: {target_printer}"
    except Exception as e:
        return False, f"Помилка друку: {e}"
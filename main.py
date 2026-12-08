import os
import sqlite3
import datetime
import random
import traceback
import urllib.parse
from pathlib import Path
import flet as ft

# =====================================================================
# 1. محرك قاعدة البيانات (SQLite) - متوافق مع بيئة أندرويد
# =====================================================================
APP_DIR_NAME = "personal_productivity_app"
DB_FILE_NAME = "personal_assistant_v4.db"


def get_storage_path() -> Path:
    cwd = Path(os.getcwd())
    app_dir = cwd / APP_DIR_NAME
    try:
        app_dir.mkdir(parents=True, exist_ok=True)
        return app_dir
    except Exception:
        return cwd


DB_NAME = str(get_storage_path() / DB_FILE_NAME)


def connect_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = DELETE")
    return conn


def init_db():
    with connect_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS app_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                link TEXT DEFAULT '',
                period TEXT NOT NULL,
                category TEXT NOT NULL,
                completed INTEGER DEFAULT 0,
                completed_date TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS units (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            );

            CREATE TABLE IF NOT EXISTS expense_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                unit TEXT NOT NULL,
                weekly_budget REAL DEFAULT 0,
                repeat_count INTEGER DEFAULT 1,
                repeat_type TEXT NOT NULL,
                last_bought_date TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS expense_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER,
                item_name TEXT NOT NULL,
                quantity REAL DEFAULT 1,
                amount REAL NOT NULL,
                log_date TEXT NOT NULL,
                notes TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS debts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                debt_type TEXT NOT NULL,
                person_name TEXT NOT NULL,
                amount REAL NOT NULL,
                due_date TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_date TEXT NOT NULL,
                is_settled INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS shopping_list (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                is_checked INTEGER DEFAULT 0,
                created_date TEXT NOT NULL
            );
        """
        )

        # الوحدات الافتراضية
        default_units = [
            "مبلغ مقطوع",
            "كيلو",
            "حبة",
            "لتر",
            "ربطة",
            "كرتون",
            "علبة",
        ]
        for u in default_units:
            conn.execute("INSERT OR IGNORE INTO units (name) VALUES (?)", (u,))

        # تهيئة المهام الروتينية الافتراضية مرة واحدة فقط عند أول إنشاء
        seeded_tasks = conn.execute(
            "SELECT value FROM app_state WHERE key = 'default_tasks_seeded'"
        ).fetchone()
        if not seeded_tasks:
            default_routine_tasks = [
                # مهام روحية (يومية)
                ("قراءة ورد قرآني", "", "يومية", "🕊️ مهام روحية"),
                ("أداء صلاة النافلة (4 نوافل يومياً)", "", "يومية", "🕊️ مهام روحية"),
                ("أذكار الصباح (النصف الأول من اليوم)", "", "يومية", "🕊️ مهام روحية"),
                ("أذكار المساء (النصف الثاني من اليوم)", "", "يومية", "🕊️ مهام روحية"),
                # مهام بدنية وصحية (يومية)
                ("رياضة المشي", "", "يومية", "💪 مهام بدنية وصحية"),
                ("تمرين الضغط", "", "يومية", "💪 مهام بدنية وصحية"),
                ("تمرين السكوات", "", "يومية", "💪 مهام بدنية وصحية"),
                ("شرب الماء بانتظام", "", "يومية", "💪 مهام بدنية وصحية"),
                # مهام تطويرية (يومية)
                ("قراءة 10 صفحات من كتاب يومياً", "", "يومية", "📚 مهام تعليمية"),
                # مهام اجتماعية (أسبوعية - مرتين كأقل تقدير)
                (
                    "الاطمئنان على الوالدين (مرتين أسبوعياً كأقل تقدير)",
                    "",
                    "أسبوعية",
                    "🤝 مهام اجتماعية",
                ),
                (
                    "الاطمئنان على الأجداد والجدات (مرتين أسبوعياً كأقل تقدير)",
                    "",
                    "أسبوعية",
                    "🤝 مهام اجتماعية",
                ),
            ]
            conn.executemany(
                """
                INSERT INTO tasks (title, link, period, category, completed, completed_date)
                VALUES (?, ?, ?, ?, 0, '')
                """,
                default_routine_tasks,
            )
            conn.execute(
                "INSERT OR REPLACE INTO app_state(key, value) VALUES('default_tasks_seeded', '1')"
            )

        # بنود المصروفات الافتراضية إذا كان الجدول فارغاً
        exp_count = conn.execute(
            "SELECT COUNT(*) as c FROM expense_items"
        ).fetchone()["c"]
        if exp_count == 0:
            default_expenses = [
                ("مصروف الأولاد", "مبلغ مقطوع", 15000, 6, "يومي"),
                ("الوقود", "لتر", 20000, 2, "نصف أسبوعي"),
                ("الأسماك والدجاج", "كيلو", 25000, 2, "نصف أسبوعي"),
                ("الخضار", "كيلو", 10000, 2, "نصف أسبوعي"),
                ("الفواكه", "كيلو", 12000, 1, "أسبوعي"),
                ("اللبن والزبادي", "علبة", 7000, 7, "يومي"),
            ]
            conn.executemany(
                """
                INSERT INTO expense_items (name, unit, weekly_budget, repeat_count, repeat_type, last_bought_date)
                VALUES (?, ?, ?, ?, ?, '')
                """,
                default_expenses,
            )


# --- دوال مساعدة للتواريخ (بداية الأسبوع من يوم السبت) ---
def get_saturday_week_range():
    today = datetime.date.today()
    days_since_saturday = (today.weekday() - 5) % 7
    saturday = today - datetime.timedelta(days=days_since_saturday)
    friday = saturday + datetime.timedelta(days=6)
    return saturday.isoformat(), friday.isoformat()


def get_month_range():
    today = datetime.date.today()
    first_day = today.replace(day=1)
    return first_day.isoformat(), today.isoformat()


def is_item_due_for_shopping(last_bought_str: str, repeat_type: str) -> bool:
    if not last_bought_str:
        return True
    try:
        last_date = datetime.date.fromisoformat(last_bought_str)
        today = datetime.date.today()
        diff_days = (today - last_date).days
        if repeat_type == "يومي":
            return diff_days >= 1
        elif repeat_type == "نصف أسبوعي":
            return diff_days >= 3
        elif repeat_type == "أسبوعي":
            return diff_days >= 7
        elif repeat_type == "شهري":
            return diff_days >= 30
        return True
    except Exception:
        return True


# =====================================================================
# 2. الواجهة الرئيسية للتطبيق
# =====================================================================
MORNING_MESSAGES = [
    "🌅 بركة يومك في بكورك! ابدأ بعادة واحدة الآن.",
    "☀️ صباح الهمة! خطوات صغيرة ثابتة تصنع الفارق.",
]
AFTERNOON_MESSAGES = [
    "🌤️ منتصف اليوم فرصة لمراجعة الأذكار والماء والمهام.",
    "☕ استراحة قصيرة ثم استكمال ما تبقى بهدوء.",
]
EVENING_MESSAGES = [
    "🌙 هدوء المساء وقت الأذكار والاطمئنان على الأهل.",
    "✨ ما أنجزته اليوم رصيد حقيقي؛ غداً نواصل التحسين.",
]

categories = [
    ("🕊️ مهام روحية", ft.colors.PURPLE_50, ft.colors.PURPLE_900),
    ("💪 مهام بدنية وصحية", ft.colors.GREEN_50, ft.colors.GREEN_900),
    ("🚀 مهام تطويرية", ft.colors.BLUE_50, ft.colors.BLUE_900),
    ("📚 مهام تعليمية", ft.colors.ORANGE_50, ft.colors.ORANGE_900),
    ("🤝 مهام اجتماعية", ft.colors.TEAL_50, ft.colors.TEAL_900),
    ("💰 مهام اقتصادية", ft.colors.AMBER_50, ft.colors.AMBER_900),
]


def main(page: ft.Page):
    page.title = "المساعد الشخصي والمالي"
    page.rtl = True
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = ft.colors.BLUE_50
    page.padding = 0
    page.spacing = 0

    try:
        init_db()

        def get_points():
            with connect_db() as conn:
                r = conn.execute(
                    "SELECT value FROM app_state WHERE key='points'"
                ).fetchone()
                return int(r["value"]) if r else 0

        def set_points(val):
            with connect_db() as conn:
                conn.execute(
                    "INSERT INTO app_state(key, value) VALUES('points', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (str(val),),
                )

        def send_to_whatsapp(text_content: str):
            encoded = urllib.parse.quote(text_content)
            wa_url = f"https://wa.me/?text={encoded}"
            page.set_clipboard(text_content)
            page.launch_url(wa_url)
            page.open(
                ft.SnackBar(
                    content=ft.Text(
                        "تم نسخ النص وفتح واتساب للإرسال المباشر."
                    )
                )
            )

        current_context = {"category": "", "period": "يومية"}
        points_text = ft.Text(
            f"{get_points()} نقطة", weight=ft.FontWeight.BOLD, size=12
        )

        def get_time_based_message():
            h = datetime.datetime.now().hour
            if 4 <= h < 11:
                return random.choice(MORNING_MESSAGES)
            elif 14 <= h < 18:
                return random.choice(AFTERNOON_MESSAGES)
            else:
                return random.choice(EVENING_MESSAGES)

        banner_tip = ft.Text(
            get_time_based_message(),
            size=12,
            weight=ft.FontWeight.BOLD,
            color=ft.colors.BLUE_900,
            expand=True,
        )

        # =================================================================
        # شاشة الإعدادات (إدارة الوحدات)
        # =================================================================
        new_unit_input = ft.TextField(
            label="اسم الوحدة الجديدة (مثلاً: كيس، درزن)", expand=True
        )
        units_chips_row = ft.Row(wrap=True, spacing=8)

        def refresh_units_ui():
            units_chips_row.controls.clear()
            with connect_db() as conn:
                rows = conn.execute("SELECT name FROM units").fetchall()
                for r in rows:
                    units_chips_row.controls.append(
                        ft.Chip(
                            label=ft.Text(r["name"]), bgcolor=ft.colors.BLUE_50
                        )
                    )
            page.update()

        def add_new_unit(e):
            val = new_unit_input.value.strip()
            if not val:
                return
            with connect_db() as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO units (name) VALUES (?)", (val,)
                )
            new_unit_input.value = ""
            refresh_units_ui()
            page.open(ft.SnackBar(content=ft.Text(f"تمت إضافة الوحدة: {val}")))

        settings_sheet = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    "⚙️ الإعدادات - وحدات القياس",
                                    size=18,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.colors.BLUE_900,
                                ),
                                ft.IconButton(
                                    icon=ft.icons.CLOSE,
                                    on_click=lambda e: page.close(settings_sheet),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Divider(),
                        ft.Row(
                            [
                                new_unit_input,
                                ft.IconButton(
                                    icon=ft.icons.ADD_CIRCLE,
                                    icon_color=ft.colors.BLUE_700,
                                    icon_size=32,
                                    on_click=add_new_unit,
                                ),
                            ]
                        ),
                        ft.Text(
                            "الوحدات المتاحة حالياً:",
                            weight=ft.FontWeight.BOLD,
                            size=13,
                        ),
                        ft.Container(
                            content=ft.Column(
                                [units_chips_row], scroll=ft.ScrollMode.AUTO
                            ),
                            height=250,
                        ),
                    ]
                ),
                padding=20,
                height=450,
                bgcolor=ft.colors.WHITE,
                border_radius=ft.border_radius.only(
                    top_left=20, top_right=20
                ),
            ),
            dismissible=True,
        )

        # =================================================================
        # قائمة التسوق المنزلية السريعة (للأسرة وواتساب)
        # =================================================================
        quick_shop_input = ft.TextField(
            label="أضف غرضاً للقائمة (أو الصق قائمة الأسرة)",
            expand=True,
        )
        quick_shop_list_col = ft.Column(
            spacing=8, scroll=ft.ScrollMode.AUTO, height=280
        )

        def refresh_quick_shopping_list():
            quick_shop_list_col.controls.clear()
            with connect_db() as conn:
                rows = conn.execute(
                    "SELECT * FROM shopping_list ORDER BY id DESC"
                ).fetchall()
                if not rows:
                    quick_shop_list_col.controls.append(
                        ft.Container(
                            content=ft.Text(
                                "قائمة التسوق فارغة حالياً.",
                                color=ft.colors.GREY_600,
                            ),
                            padding=15,
                            alignment=ft.alignment.center,
                        )
                    )
                else:
                    for r in rows:
                        def on_check_change(e, row_id=r["id"]):
                            checked_val = 1 if e.control.value else 0
                            with connect_db() as c:
                                c.execute(
                                    "UPDATE shopping_list SET is_checked = ? WHERE id = ?",
                                    (checked_val, row_id),
                                )
                            refresh_quick_shopping_list()

                        quick_shop_list_col.controls.append(
                            ft.Container(
                                content=ft.Row(
                                    [
                                        ft.Checkbox(
                                            value=bool(r["is_checked"]),
                                            on_change=on_check_change,
                                        ),
                                        ft.Text(
                                            r["title"],
                                            size=14,
                                            weight=ft.FontWeight.BOLD
                                            if not r["is_checked"]
                                            else ft.FontWeight.NORMAL,
                                            color=ft.colors.GREY_500
                                            if r["is_checked"]
                                            else ft.colors.BLUE_900,
                                            expand=True,
                                        ),
                                    ]
                                ),
                                bgcolor=ft.colors.BLUE_50,
                                padding=6,
                                border_radius=8,
                            )
                        )
            page.update()

        def add_quick_shopping_items(e):
            raw = quick_shop_input.value.strip()
            if not raw:
                return
            # يدعم إضافة سطر واحد أو عدة أسطر دفعة واحدة
            lines = [
                line.strip(" -•،")
                for line in raw.splitlines()
                if line.strip(" -•،")
            ]
            today_str = datetime.date.today().isoformat()
            with connect_db() as conn:
                for item_txt in lines:
                    conn.execute(
                        "INSERT INTO shopping_list (title, is_checked, created_date) VALUES (?, 0, ?)",
                        (item_txt, today_str),
                    )
            quick_shop_input.value = ""
            refresh_quick_shopping_list()

        def clear_checked_shopping_items(e):
            with connect_db() as conn:
                conn.execute("DELETE FROM shopping_list WHERE is_checked = 1")
            refresh_quick_shopping_list()
            page.open(
                ft.SnackBar(content=ft.Text("تم حذف العناصر المحددة."))
            )

        def share_quick_shopping_whatsapp(e):
            with connect_db() as conn:
                rows = conn.execute(
                    "SELECT * FROM shopping_list ORDER BY id ASC"
                ).fetchall()
            if not rows:
                page.open(
                    ft.SnackBar(content=ft.Text("القائمة فارغة للإرسال."))
                )
                return
            msg_lines = ["🛒 *قائمة التسوق المطلوبة:*"]
            for idx, r in enumerate(rows, 1):
                mark = "✅" if r["is_checked"] else "▫️"
                msg_lines.append(f"{idx}. {mark} {r['title']}")
            send_to_whatsapp("\n".join(msg_lines))

        quick_shopping_sheet = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    "📝 قائمة التسوق المنزلية",
                                    size=18,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.colors.BLUE_900,
                                ),
                                ft.IconButton(
                                    icon=ft.icons.CLOSE,
                                    on_click=lambda e: page.close(
                                        quick_shopping_sheet
                                    ),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Row(
                            [
                                quick_shop_input,
                                ft.IconButton(
                                    icon=ft.icons.ADD_BOX,
                                    icon_color=ft.colors.BLUE_700,
                                    icon_size=30,
                                    on_click=add_quick_shopping_items,
                                ),
                            ]
                        ),
                        quick_shop_list_col,
                        ft.Row(
                            [
                                ft.OutlinedButton(
                                    "حذف المحدد",
                                    icon=ft.icons.DELETE_SWEEP,
                                    on_click=clear_checked_shopping_items,
                                ),
                                ft.ElevatedButton(
                                    "إرسال واتساب",
                                    icon=ft.icons.SEND,
                                    bgcolor=ft.colors.GREEN_700,
                                    color=ft.colors.WHITE,
                                    on_click=share_quick_shopping_whatsapp,
                                    expand=True,
                                ),
                            ],
                            spacing=8,
                        ),
                    ]
                ),
                padding=18,
                height=520,
                bgcolor=ft.colors.WHITE,
                border_radius=ft.border_radius.only(
                    top_left=20, top_right=20
                ),
            ),
            dismissible=True,
        )

        # =================================================================
        # شاشة المصروفات الأسبوعية + تعديل السقف + قائمة التسوق + الديون
        # =================================================================
        expenses_table_container = ft.Column(
            scroll=ft.ScrollMode.AUTO, expand=True
        )
        shopping_list_col = ft.Column(
            spacing=10, scroll=ft.ScrollMode.AUTO, height=350
        )

        # --- نافذة تسجيل شراء بند من قائمة الثلاثة خطوط ---
        buy_item_state = {"id": None, "name": "", "unit": ""}
        buy_qty_input = ft.TextField(
            label="الكمية المشتراة",
            value="1",
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        buy_amount_input = ft.TextField(
            label="المبلغ المدفوع", keyboard_type=ft.KeyboardType.NUMBER
        )
        buy_notes_input = ft.TextField(label="ملاحظات (اختياري)")

        def confirm_purchase(e):
            if not buy_amount_input.value:
                buy_amount_input.error_text = "أدخل المبلغ"
                page.update()
                return
            try:
                qty = float(buy_qty_input.value or 1)
                amt = float(buy_amount_input.value)
            except ValueError:
                buy_amount_input.error_text = "أرقام فقط"
                page.update()
                return

            today_str = datetime.date.today().isoformat()
            with connect_db() as conn:
                conn.execute(
                    """
                    INSERT INTO expense_logs (item_id, item_name, quantity, amount, log_date, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                """,
                    (
                        buy_item_state["id"],
                        buy_item_state["name"],
                        qty,
                        amt,
                        today_str,
                        buy_notes_input.value,
                    ),
                )
                conn.execute(
                    "UPDATE expense_items SET last_bought_date = ? WHERE id = ?",
                    (today_str, buy_item_state["id"]),
                )

            buy_amount_input.value = ""
            buy_qty_input.value = "1"
            buy_notes_input.value = ""
            page.close(purchase_dialog)
            refresh_shopping_list()
            refresh_expenses_table()
            page.open(
                ft.SnackBar(
                    content=ft.Text(
                        f"✅ تم تسجيل شراء ({buy_item_state['name']}) بنجاح!"
                    )
                )
            )

        purchase_dialog = ft.AlertDialog(
            title=ft.Text("تسجيل عملية شراء", color=ft.colors.BLUE_900),
            content=ft.Column(
                [buy_qty_input, buy_amount_input, buy_notes_input],
                tight=True,
                spacing=10,
            ),
            actions=[
                ft.TextButton(
                    "إلغاء", on_click=lambda e: page.close(purchase_dialog)
                ),
                ft.ElevatedButton(
                    "حفظ المصروف",
                    on_click=confirm_purchase,
                    bgcolor=ft.colors.GREEN_700,
                    color=ft.colors.WHITE,
                ),
            ],
        )

        def open_purchase_dialog(item_id, item_name, unit):
            buy_item_state["id"] = item_id
            buy_item_state["name"] = item_name
            buy_item_state["unit"] = unit
            purchase_dialog.title = ft.Text(
                f"شراء: {item_name} ({unit})", color=ft.colors.BLUE_900
            )
            page.open(purchase_dialog)

        # --- قائمة التسوق الذكية (الثلاثة خطوط العلوية) ---
        shopping_sheet = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    "🛒 المطلوب شراؤه الآن",
                                    size=18,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.colors.BLUE_900,
                                ),
                                ft.IconButton(
                                    icon=ft.icons.CLOSE,
                                    on_click=lambda e: page.close(
                                        shopping_sheet
                                    ),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Text(
                            "البنود المستحقة حسب دورتها الزمنية (تختفي عند الشراء وتعود في موعدها):",
                            size=11,
                            color=ft.colors.GREY_700,
                        ),
                        ft.Divider(),
                        shopping_list_col,
                    ]
                ),
                padding=20,
                height=500,
                bgcolor=ft.colors.WHITE,
                border_radius=ft.border_radius.only(
                    top_left=20, top_right=20
                ),
            ),
            dismissible=True,
        )

        def refresh_shopping_list():
            shopping_list_col.controls.clear()
            with connect_db() as conn:
                items = conn.execute("SELECT * FROM expense_items").fetchall()
                due_count = 0
                for it in items:
                    if is_item_due_for_shopping(
                        it["last_bought_date"], it["repeat_type"]
                    ):
                        due_count += 1
                        shopping_list_col.controls.append(
                            ft.Card(
                                color=ft.colors.BLUE_50,
                                content=ft.ListTile(
                                    leading=ft.Icon(
                                        ft.icons.SHOPPING_CART_CHECKOUT,
                                        color=ft.colors.BLUE_800,
                                    ),
                                    title=ft.Text(
                                        it["name"], weight=ft.FontWeight.BOLD
                                    ),
                                    subtitle=ft.Text(
                                        f"التكرار: {it['repeat_type']} | الوحدة: {it['unit']}"
                                    ),
                                    trailing=ft.ElevatedButton(
                                        "شراء",
                                        bgcolor=ft.colors.BLUE_700,
                                        color=ft.colors.WHITE,
                                        on_click=lambda e, i=it["id"], n=it[
                                            "name"
                                        ], u=it["unit"]: open_purchase_dialog(
                                            i, n, u
                                        ),
                                    ),
                                ),
                            )
                        )
                if due_count == 0:
                    shopping_list_col.controls.append(
                        ft.Container(
                            content=ft.Text(
                                "🎉 ممتاز! تم شراء جميع البنود المستحقة لهذه الفترة.",
                                color=ft.colors.GREEN_800,
                                weight=ft.FontWeight.BOLD,
                            ),
                            padding=20,
                            alignment=ft.alignment.center,
                        )
                    )
            page.update()

        def open_shopping_sheet(e):
            refresh_shopping_list()
            page.open(shopping_sheet)

        # --- نافذة إضافة / تعديل بند مصروفات ---
        editing_expense_id = {"id": None}
        exp_name_input = ft.TextField(label="اسم البند (مثلاً: خبز، غاز)")
        exp_unit_dropdown = ft.Dropdown(label="الوحدة")
        exp_budget_input = ft.TextField(
            label="موازنة الأسبوع (السقف المقدر)",
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        exp_repeat_count_input = ft.TextField(
            label="عدد التكرارات", value="1", keyboard_type=ft.KeyboardType.NUMBER
        )
        exp_repeat_type_dropdown = ft.Dropdown(
            label="نوع التكرار",
            value="أسبوعي",
            options=[
                ft.dropdown.Option("يومي"),
                ft.dropdown.Option("نصف أسبوعي"),
                ft.dropdown.Option("أسبوعي"),
                ft.dropdown.Option("شهري"),
            ],
        )

        def load_units_into_dropdown(selected_unit=None):
            with connect_db() as conn:
                units = conn.execute("SELECT name FROM units").fetchall()
                exp_unit_dropdown.options = [
                    ft.dropdown.Option(u["name"]) for u in units
                ]
                if selected_unit and any(
                    u["name"] == selected_unit for u in units
                ):
                    exp_unit_dropdown.value = selected_unit
                elif units:
                    exp_unit_dropdown.value = units[0]["name"]

        def open_add_expense_item_dialog(e):
            editing_expense_id["id"] = None
            add_expense_item_dialog.title = ft.Text(
                "إضافة بند مصروف جديد", color=ft.colors.BLUE_900
            )
            exp_name_input.value = ""
            exp_budget_input.value = ""
            exp_repeat_count_input.value = "1"
            exp_repeat_type_dropdown.value = "أسبوعي"
            load_units_into_dropdown()
            page.open(add_expense_item_dialog)

        def open_edit_expense_item_dialog(item_row):
            editing_expense_id["id"] = item_row["id"]
            add_expense_item_dialog.title = ft.Text(
                f"تعديل البند: {item_row['name']}", color=ft.colors.BLUE_900
            )
            exp_name_input.value = item_row["name"]
            exp_budget_input.value = f"{float(item_row['weekly_budget'] or 0):g}"
            exp_repeat_count_input.value = str(item_row["repeat_count"] or 1)
            exp_repeat_type_dropdown.value = item_row["repeat_type"] or "أسبوعي"
            load_units_into_dropdown(item_row["unit"])
            page.open(add_expense_item_dialog)

        def save_expense_item(e):
            if not exp_name_input.value.strip():
                exp_name_input.error_text = "مطلوب"
                page.update()
                return
            try:
                budget = float(exp_budget_input.value or 0)
                rcount = int(float(exp_repeat_count_input.value or 1))
            except ValueError:
                exp_budget_input.error_text = "أدخل أرقاماً صحيحة"
                page.update()
                return

            with connect_db() as conn:
                if editing_expense_id["id"] is None:
                    conn.execute(
                        """
                        INSERT INTO expense_items (name, unit, weekly_budget, repeat_count, repeat_type, last_bought_date)
                        VALUES (?, ?, ?, ?, ?, '')
                    """,
                        (
                            exp_name_input.value.strip(),
                            exp_unit_dropdown.value,
                            budget,
                            rcount,
                            exp_repeat_type_dropdown.value,
                        ),
                    )
                    msg = "تمت إضافة البند الجديد للموازنة!"
                else:
                    conn.execute(
                        """
                        UPDATE expense_items
                        SET name = ?, unit = ?, weekly_budget = ?, repeat_count = ?, repeat_type = ?
                        WHERE id = ?
                    """,
                        (
                            exp_name_input.value.strip(),
                            exp_unit_dropdown.value,
                            budget,
                            rcount,
                            exp_repeat_type_dropdown.value,
                            editing_expense_id["id"],
                        ),
                    )
                    msg = "تم تحديث السقف وبيانات البند بنجاح!"

            page.close(add_expense_item_dialog)
            refresh_expenses_table()
            page.open(ft.SnackBar(content=ft.Text(msg)))

        add_expense_item_dialog = ft.AlertDialog(
            title=ft.Text("إضافة بند مصروف جديد", color=ft.colors.BLUE_900),
            content=ft.Column(
                [
                    exp_name_input,
                    exp_unit_dropdown,
                    exp_budget_input,
                    exp_repeat_count_input,
                    exp_repeat_type_dropdown,
                ],
                tight=True,
                spacing=8,
                scroll=ft.ScrollMode.AUTO,
            ),
            actions=[
                ft.TextButton(
                    "إلغاء",
                    on_click=lambda e: page.close(add_expense_item_dialog),
                ),
                ft.ElevatedButton(
                    "حفظ",
                    on_click=save_expense_item,
                    bgcolor=ft.colors.BLUE_700,
                    color=ft.colors.WHITE,
                ),
            ],
        )

        # --- نافذة الديون (ديون علي / ديون لي) ---
        debt_state = {"type": "ON_ME"}
        debt_amount_input = ft.TextField(
            label="مبلغ الدين", keyboard_type=ft.KeyboardType.NUMBER
        )
        debt_person_input = ft.TextField(label="اسم الشخص")
        debt_due_input = ft.TextField(
            label="موعد الاستحقاق (مثلاً: 2026-12-15)",
            value=datetime.date.today().isoformat(),
        )
        debt_notes_input = ft.TextField(
            label="البيان / التفاصيل", multiline=True, min_lines=2
        )

        def save_debt(e):
            if not debt_amount_input.value or not debt_person_input.value:
                debt_person_input.error_text = "أدخل الاسم والمبلغ"
                page.update()
                return
            try:
                amt = float(debt_amount_input.value)
            except ValueError:
                debt_amount_input.error_text = "أدخل رقماً صحيحاً"
                page.update()
                return

            with connect_db() as conn:
                conn.execute(
                    """
                    INSERT INTO debts (debt_type, person_name, amount, due_date, notes, created_date)
                    VALUES (?, ?, ?, ?, ?, ?)
                """,
                    (
                        debt_state["type"],
                        debt_person_input.value.strip(),
                        amt,
                        debt_due_input.value.strip(),
                        debt_notes_input.value.strip(),
                        datetime.date.today().isoformat(),
                    ),
                )

            debt_amount_input.value = ""
            debt_person_input.value = ""
            debt_notes_input.value = ""
            page.close(debt_dialog)
            label = "دين عليك" if debt_state["type"] == "ON_ME" else "دين لك"
            page.open(
                ft.SnackBar(
                    content=ft.Text(f"✅ تم حفظ ({label}) في السجل بنجاح!")
                )
            )

        debt_dialog = ft.AlertDialog(
            title=ft.Text("تسجيل دين", color=ft.colors.BLUE_900),
            content=ft.Column(
                [
                    debt_amount_input,
                    debt_person_input,
                    debt_due_input,
                    debt_notes_input,
                    ft.Row(
                        [
                            ft.ElevatedButton(
                                "حفظ البيانات",
                                icon=ft.icons.SAVE,
                                bgcolor=ft.colors.BLUE_800,
                                color=ft.colors.WHITE,
                                on_click=save_debt,
                                expand=True,
                            )
                        ]
                    ),
                ],
                tight=True,
                spacing=10,
            ),
            actions=[
                ft.TextButton(
                    "إغلاق", on_click=lambda e: page.close(debt_dialog)
                )
            ],
        )

        def open_debt_dialog(d_type):
            debt_state["type"] = d_type
            if d_type == "ON_ME":
                debt_dialog.title = ft.Text(
                    "🔴 تسجيل: ديون عليّ", color=ft.colors.RED_800
                )
                debt_person_input.label = "اسم الشخص الذي له الدين (الدائن)"
            else:
                debt_dialog.title = ft.Text(
                    "🟢 تسجيل: ديون لي", color=ft.colors.GREEN_800
                )
                debt_person_input.label = "اسم الشخص الذي عليه الدين (المدين)"
            page.open(debt_dialog)

        # --- جدول التجميع الأسبوعي للمصروفات (يبدأ من يوم السبت) ---
        def refresh_expenses_table():
            expenses_table_container.controls.clear()
            sat_str, fri_str = get_saturday_week_range()

            header_info = ft.Container(
                content=ft.Text(
                    f"📅 التجميع الأسبوعي (من السبت {sat_str} إلى الجمعة {fri_str})",
                    size=12,
                    weight=ft.FontWeight.BOLD,
                    color=ft.colors.BLUE_900,
                ),
                bgcolor=ft.colors.BLUE_100,
                padding=8,
                border_radius=8,
            )

            rows = []
            total_budget = 0
            total_actual = 0

            with connect_db() as conn:
                items = conn.execute("SELECT * FROM expense_items").fetchall()
                for it in items:
                    res = conn.execute(
                        """
                        SELECT COALESCE(SUM(amount), 0) as total, GROUP_CONCAT(notes, ' | ') as all_notes
                        FROM expense_logs
                        WHERE item_id = ? AND log_date >= ? AND log_date <= ?
                    """,
                        (it["id"], sat_str, fri_str),
                    ).fetchone()

                    actual = float(res["total"] or 0)
                    budget = float(it["weekly_budget"] or 0)
                    notes = res["all_notes"] or "-"
                    if len(notes) > 16:
                        notes = notes[:13] + "..."

                    total_budget += budget
                    total_actual += actual

                    is_over = actual > budget and budget > 0
                    actual_color = (
                        ft.colors.RED_700 if is_over else ft.colors.GREEN_800
                    )

                    rows.append(
                        ft.DataRow(
                            cells=[
                                ft.DataCell(
                                    ft.Row(
                                        [
                                            ft.Text(
                                                it["name"],
                                                weight=ft.FontWeight.BOLD,
                                                size=12,
                                            ),
                                            ft.IconButton(
                                                icon=ft.icons.EDIT,
                                                icon_size=16,
                                                icon_color=ft.colors.BLUE_700,
                                                tooltip="تعديل البند والسقف",
                                                on_click=lambda e, row_obj=dict(
                                                    it
                                                ): open_edit_expense_item_dialog(
                                                    row_obj
                                                ),
                                            ),
                                        ],
                                        spacing=2,
                                    )
                                ),
                                ft.DataCell(
                                    ft.Text(f"{budget:,.0f}", size=12)
                                ),
                                ft.DataCell(
                                    ft.Text(
                                        f"{actual:,.0f}",
                                        color=actual_color,
                                        weight=ft.FontWeight.BOLD,
                                        size=12,
                                    )
                                ),
                                ft.DataCell(
                                    ft.Text(
                                        notes, size=11, color=ft.colors.GREY_700
                                    )
                                ),
                            ]
                        )
                    )

                rows.append(
                    ft.DataRow(
                        color=ft.colors.AMBER_50,
                        cells=[
                            ft.DataCell(
                                ft.Text(
                                    "الإجمالي",
                                    weight=ft.FontWeight.BOLD,
                                    size=12,
                                )
                            ),
                            ft.DataCell(
                                ft.Text(
                                    f"{total_budget:,.0f}",
                                    weight=ft.FontWeight.BOLD,
                                    size=12,
                                )
                            ),
                            ft.DataCell(
                                ft.Text(
                                    f"{total_actual:,.0f}",
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.colors.BLUE_900,
                                    size=12,
                                )
                            ),
                            ft.DataCell(
                                ft.Text(
                                    f"المتبقي: {total_budget - total_actual:,.0f}",
                                    size=11,
                                    weight=ft.FontWeight.BOLD,
                                )
                            ),
                        ],
                    )
                )

            data_table = ft.DataTable(
                column_spacing=12,
                heading_row_color=ft.colors.BLUE_800,
                heading_text_style=ft.TextStyle(
                    color=ft.colors.WHITE, weight=ft.FontWeight.BOLD, size=12
                ),
                border=ft.border.all(1, ft.colors.BLUE_200),
                border_radius=8,
                columns=[
                    ft.DataColumn(ft.Text("البند")),
                    ft.DataColumn(ft.Text("السقف المقدر")),
                    ft.DataColumn(ft.Text("المصروف الفعلي")),
                    ft.DataColumn(ft.Text("ملاحظات")),
                ],
                rows=rows,
            )

            expenses_table_container.controls.extend(
                [header_info, ft.Row([data_table], scroll=ft.ScrollMode.AUTO)]
            )
            page.update()

        # =================================================================
        # نظام التقارير الاحترافية (المهام + المصروفات + الديون)
        # =================================================================
        report_view_col = ft.Column(
            spacing=12, scroll=ft.ScrollMode.AUTO, height=360
        )
        last_generated_report_text = {"text": ""}

        def copy_report_to_clipboard(e):
            if last_generated_report_text["text"]:
                page.set_clipboard(last_generated_report_text["text"])
                page.open(
                    ft.SnackBar(
                        content=ft.Text(
                            "📄 تم نسخ التقرير الاحترافي للحافظة بنجاح!"
                        )
                    )
                )

        def send_report_whatsapp(e):
            if last_generated_report_text["text"]:
                send_to_whatsapp(last_generated_report_text["text"])

        def generate_report_content(report_scope: str, domain: str):
            report_view_col.controls.clear()
            today = datetime.date.today()
            today_str = today.isoformat()
            sat_str, fri_str = get_saturday_week_range()
            month_start, _ = get_month_range()

            if report_scope == "يومي":
                start_d, end_d = today_str, today_str
            elif report_scope == "أسبوعي":
                start_d, end_d = sat_str, fri_str
            else:
                start_d, end_d = month_start, today_str

            lines = [
                f"📊 *التقرير ال{report_scope}* ({start_d} إلى {end_d})",
                "=" * 26,
            ]

            with connect_db() as conn:
                if domain == "TASKS":
                    all_tasks = conn.execute("SELECT * FROM tasks").fetchall()
                    total_t = len(all_tasks)
                    done_t = sum(1 for t in all_tasks if t["completed"] == 1)
                    ratio = (done_t / total_t * 100) if total_t > 0 else 0

                    period_done = conn.execute(
                        """
                        SELECT title, category, period, completed_date FROM tasks
                        WHERE completed = 1 AND completed_date >= ? AND completed_date <= ?
                    """,
                        (start_d, end_d),
                    ).fetchall()

                    lines.append(
                        f"✅ نسبة الإنجاز العام: {ratio:.1f}% ({done_t} من {total_t})"
                    )
                    lines.append(f"🏆 النقاط المكتسبة: {get_points()} نقطة")
                    lines.append("\n📌 المهام المنجزة في هذه الفترة:")
                    if not period_done:
                        lines.append(
                            "- لا توجد مهام مسجلة كمنجزة في هذا النطاق."
                        )
                    for pt in period_done:
                        lines.append(
                            f"- [{pt['period']}] {pt['title']} ({pt['category']})"
                        )

                    report_view_col.controls.extend(
                        [
                            ft.Row(
                                [
                                    ft.Container(
                                        content=ft.Column(
                                            [
                                                ft.Text("الإنجاز"),
                                                ft.Text(
                                                    f"{ratio:.0f}%",
                                                    size=20,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=ft.colors.GREEN_800,
                                                ),
                                            ],
                                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        bgcolor=ft.colors.GREEN_50,
                                        padding=12,
                                        border_radius=10,
                                        expand=True,
                                    ),
                                    ft.Container(
                                        content=ft.Column(
                                            [
                                                ft.Text("المنجزة"),
                                                ft.Text(
                                                    f"{done_t}/{total_t}",
                                                    size=20,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=ft.colors.BLUE_800,
                                                ),
                                            ],
                                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        bgcolor=ft.colors.BLUE_50,
                                        padding=12,
                                        border_radius=10,
                                        expand=True,
                                    ),
                                ]
                            ),
                            ft.ProgressBar(
                                value=ratio / 100,
                                color=ft.colors.GREEN,
                                height=10,
                            ),
                            ft.Text(
                                "سجل الإنجازات التفصيلي:",
                                weight=ft.FontWeight.BOLD,
                            ),
                        ]
                    )
                    for pt in period_done:
                        report_view_col.controls.append(
                            ft.Text(
                                f"• {pt['title']} ({pt['completed_date']})",
                                size=12,
                            )
                        )

                else:
                    exp_sum = conn.execute(
                        """
                        SELECT COALESCE(SUM(amount), 0) as s FROM expense_logs
                        WHERE log_date >= ? AND log_date <= ?
                    """,
                        (start_d, end_d),
                    ).fetchone()["s"]

                    exp_by_item = conn.execute(
                        """
                        SELECT item_name, SUM(quantity) as q, SUM(amount) as a
                        FROM expense_logs WHERE log_date >= ? AND log_date <= ?
                        GROUP BY item_name
                    """,
                        (start_d, end_d),
                    ).fetchall()

                    debts_on_me = conn.execute(
                        """
                        SELECT COALESCE(SUM(amount), 0) as s FROM debts
                        WHERE debt_type='ON_ME' AND created_date >= ? AND created_date <= ?
                    """,
                        (start_d, end_d),
                    ).fetchone()["s"]

                    debts_for_me = conn.execute(
                        """
                        SELECT COALESCE(SUM(amount), 0) as s FROM debts
                        WHERE debt_type='FOR_ME' AND created_date >= ? AND created_date <= ?
                    """,
                        (start_d, end_d),
                    ).fetchone()["s"]

                    all_debts_list = conn.execute(
                        """
                        SELECT * FROM debts WHERE created_date >= ? AND created_date <= ?
                    """,
                        (start_d, end_d),
                    ).fetchall()

                    lines.append(f"💸 إجمالي المصروفات: {exp_sum:,.0f}")
                    for ei in exp_by_item:
                        lines.append(
                            f"  * {ei['item_name']}: {ei['a']:,.0f} (الكمية: {ei['q']})"
                        )
                    lines.append(f"\n🔴 إجمالي ديون عليّ: {debts_on_me:,.0f}")
                    lines.append(f"🟢 إجمالي ديون لي: {debts_for_me:,.0f}")
                    for dl in all_debts_list:
                        t_lbl = "عليّ" if dl["debt_type"] == "ON_ME" else "لي"
                        lines.append(
                            f"  * [{t_lbl}] {dl['person_name']}: {dl['amount']:,.0f} | استحقاق: {dl['due_date']} ({dl['notes']})"
                        )

                    report_view_col.controls.extend(
                        [
                            ft.Row(
                                [
                                    ft.Container(
                                        content=ft.Column(
                                            [
                                                ft.Text(
                                                    "المصروفات", size=11
                                                ),
                                                ft.Text(
                                                    f"{exp_sum:,.0f}",
                                                    size=16,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=ft.colors.BLUE_900,
                                                ),
                                            ],
                                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        bgcolor=ft.colors.BLUE_50,
                                        padding=10,
                                        border_radius=8,
                                        expand=True,
                                    ),
                                    ft.Container(
                                        content=ft.Column(
                                            [
                                                ft.Text(
                                                    "ديون عليّ", size=11
                                                ),
                                                ft.Text(
                                                    f"{debts_on_me:,.0f}",
                                                    size=16,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=ft.colors.RED_800,
                                                ),
                                            ],
                                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        bgcolor=ft.colors.RED_50,
                                        padding=10,
                                        border_radius=8,
                                        expand=True,
                                    ),
                                    ft.Container(
                                        content=ft.Column(
                                            [
                                                ft.Text("ديون لي", size=11),
                                                ft.Text(
                                                    f"{debts_for_me:,.0f}",
                                                    size=16,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=ft.colors.GREEN_800,
                                                ),
                                            ],
                                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        bgcolor=ft.colors.GREEN_50,
                                        padding=10,
                                        border_radius=8,
                                        expand=True,
                                    ),
                                ]
                            ),
                            ft.Divider(),
                            ft.Text(
                                "تفصيل المصروفات:",
                                weight=ft.FontWeight.BOLD,
                                size=13,
                            ),
                        ]
                    )
                    for ei in exp_by_item:
                        report_view_col.controls.append(
                            ft.Text(
                                f"• {ei['item_name']}: {ei['a']:,.0f} (كمية: {ei['q']})",
                                size=12,
                            )
                        )

                    report_view_col.controls.append(
                        ft.Text(
                            "سجل الديون في الفترة:",
                            weight=ft.FontWeight.BOLD,
                            size=13,
                        )
                    )
                    for dl in all_debts_list:
                        icon = "🔴" if dl["debt_type"] == "ON_ME" else "🟢"
                        report_view_col.controls.append(
                            ft.Text(
                                f"{icon} {dl['person_name']} | المبلغ: {dl['amount']:,.0f} | الاستحقاق: {dl['due_date']}",
                                size=12,
                            )
                        )

            last_generated_report_text["text"] = "\n".join(lines)
            page.update()

        unified_reports_sheet = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    "📊 مركز التقارير الاحترافية",
                                    size=18,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.colors.BLUE_900,
                                ),
                                ft.IconButton(
                                    icon=ft.icons.CLOSE,
                                    on_click=lambda e: page.close(
                                        unified_reports_sheet
                                    ),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Divider(),
                        report_view_col,
                        ft.Row(
                            [
                                ft.OutlinedButton(
                                    "نسخ النص",
                                    icon=ft.icons.COPY,
                                    on_click=copy_report_to_clipboard,
                                ),
                                ft.ElevatedButton(
                                    "إرسال عبر واتساب",
                                    icon=ft.icons.SEND,
                                    bgcolor=ft.colors.GREEN_700,
                                    color=ft.colors.WHITE,
                                    on_click=send_report_whatsapp,
                                    expand=True,
                                ),
                            ],
                            spacing=8,
                        ),
                    ]
                ),
                padding=20,
                height=560,
                bgcolor=ft.colors.WHITE,
                border_radius=ft.border_radius.only(
                    top_left=20, top_right=20
                ),
            ),
            dismissible=True,
        )

        def open_report(scope: str, domain: str):
            generate_report_content(scope, domain)
            page.open(unified_reports_sheet)

        # =================================================================
        # إدارة المهام (الإضافة، العرض، التحديث في SQLite)
        # =================================================================
        achievements_list = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO)

        def toggle_task_completion(e):
            cb = e.control
            task_id = cb.data
            is_done = 1 if cb.value else 0
            today_str = datetime.date.today().isoformat() if is_done else ""
            pts = get_points()

            with connect_db() as conn:
                conn.execute(
                    "UPDATE tasks SET completed = ?, completed_date = ? WHERE id = ?",
                    (is_done, today_str, task_id),
                )

            if is_done:
                pts += 10
                page.open(
                    ft.SnackBar(content=ft.Text("🎉 ممتاز! كسبت +10 نقاط."))
                )
            else:
                pts = max(0, pts - 10)

            set_points(pts)
            points_text.value = f"{pts} نقطة"
            refresh_category_tasks_view()
            page.update()

        def update_drawer_achievements():
            achievements_list.controls.clear()
            with connect_db() as conn:
                all_t = conn.execute("SELECT * FROM tasks").fetchall()
                if not all_t:
                    achievements_list.controls.append(
                        ft.Text(
                            "لا توجد مهام مسجلة.", color=ft.colors.GREY_600
                        )
                    )
                for task in all_t:
                    cb = ft.Checkbox(
                        label=f"[{task['period']}] {task['title']}",
                        value=bool(task["completed"]),
                        data=task["id"],
                        on_change=toggle_task_completion,
                    )
                    achievements_list.controls.append(
                        ft.Container(
                            content=cb,
                            padding=5,
                            bgcolor=ft.colors.BLUE_50,
                            border_radius=5,
                        )
                    )
            page.update()

        drawer = ft.NavigationDrawer(
            controls=[
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(
                                "🏆 سجل إنجاز المهام",
                                size=18,
                                weight=ft.FontWeight.BOLD,
                                color=ft.colors.BLUE_900,
                            ),
                            ft.Divider(),
                            achievements_list,
                        ]
                    ),
                    padding=15,
                )
            ]
        )

        task_title_input = ft.TextField(label="نص المهمة")
        task_link_input = ft.TextField(label="الرابط (اختياري)", expand=True)

        def paste_from_clipboard(e):
            try:
                clip = page.get_clipboard()
                if clip:
                    task_link_input.value = clip
                    page.update()
            except Exception:
                pass

        paste_btn = ft.IconButton(
            icon=ft.icons.CONTENT_PASTE,
            on_click=paste_from_clipboard,
            icon_color=ft.colors.BLUE_700,
        )
        task_period_dropdown = ft.Dropdown(
            label="التكرار",
            value="يومية",
            options=[
                ft.dropdown.Option("يومية"),
                ft.dropdown.Option("أسبوعية"),
                ft.dropdown.Option("شهرية"),
            ],
        )

        def save_new_task(e):
            if not task_title_input.value:
                return
            with connect_db() as conn:
                conn.execute(
                    """
                    INSERT INTO tasks (title, link, period, category, completed, completed_date)
                    VALUES (?, ?, ?, ?, 0, '')
                """,
                    (
                        task_title_input.value.strip(),
                        task_link_input.value.strip(),
                        task_period_dropdown.value,
                        current_context["category"],
                    ),
                )

            task_title_input.value = ""
            task_link_input.value = ""
            page.close(add_task_dialog)
            refresh_category_tasks_view()
            page.open(
                ft.SnackBar(
                    content=ft.Text("تم حفظ المهمة في قاعدة البيانات!")
                )
            )

        add_task_dialog = ft.AlertDialog(
            title=ft.Text("إضافة مهمة جديدة", color=ft.colors.BLUE_900),
            content=ft.Column(
                [
                    task_title_input,
                    ft.Row([task_link_input, paste_btn]),
                    task_period_dropdown,
                ],
                tight=True,
                spacing=10,
            ),
            actions=[
                ft.TextButton(
                    "إلغاء", on_click=lambda e: page.close(add_task_dialog)
                ),
                ft.ElevatedButton(
                    "حفظ",
                    on_click=save_new_task,
                    bgcolor=ft.colors.BLUE_700,
                    color=ft.colors.WHITE,
                ),
            ],
        )

        category_tasks_list = ft.Column(
            spacing=10, scroll=ft.ScrollMode.AUTO, height=320
        )

        category_sheet = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    "المهام",
                                    size=18,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.colors.BLUE_900,
                                ),
                                ft.IconButton(
                                    icon=ft.icons.CLOSE,
                                    on_click=lambda e: page.close(
                                        category_sheet
                                    ),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Divider(),
                        category_tasks_list,
                        ft.Row(
                            [
                                ft.ElevatedButton(
                                    "إضافة مهمة جديدة (+)",
                                    icon=ft.icons.ADD,
                                    bgcolor=ft.colors.BLUE_700,
                                    color=ft.colors.WHITE,
                                    on_click=lambda e: (
                                        setattr(
                                            task_period_dropdown,
                                            "value",
                                            current_context["period"],
                                        ),
                                        page.open(add_task_dialog),
                                    ),
                                    expand=True,
                                )
                            ]
                        ),
                    ]
                ),
                padding=20,
                height=520,
                bgcolor=ft.colors.WHITE,
                border_radius=ft.border_radius.only(
                    top_left=20, top_right=20
                ),
            ),
            dismissible=True,
        )

        def refresh_category_tasks_view():
            category_tasks_list.controls.clear()
            cat, per = current_context["category"], current_context["period"]
            with connect_db() as conn:
                filtered = conn.execute(
                    "SELECT * FROM tasks WHERE category = ? AND period = ?",
                    (cat, per),
                ).fetchall()

            if not filtered:
                category_tasks_list.controls.append(
                    ft.Container(
                        content=ft.Text(
                            "لا توجد مهام مضافة هنا.",
                            color=ft.colors.GREY_600,
                        ),
                        padding=20,
                        alignment=ft.alignment.center,
                    )
                )
            else:
                for t in filtered:
                    task_url = t["link"]
                    trailing_button = (
                        ft.IconButton(
                            icon=ft.icons.LINK,
                            icon_color=ft.colors.BLUE,
                            on_click=lambda e, u=task_url: page.launch_url(u),
                        )
                        if task_url
                        else None
                    )
                    task_card = ft.Card(
                        color=ft.colors.WHITE,
                        elevation=2,
                        content=ft.ListTile(
                            leading=ft.Checkbox(
                                value=bool(t["completed"]),
                                data=t["id"],
                                on_change=toggle_task_completion,
                            ),
                            title=ft.Text(
                                t["title"],
                                weight=ft.FontWeight.BOLD,
                                color=ft.colors.BLUE_900,
                            ),
                            subtitle=ft.Text(
                                "منجزة ✅"
                                if t["completed"]
                                else "قيد الانتظار ⏳",
                                color=ft.colors.GREEN
                                if t["completed"]
                                else ft.colors.ORANGE,
                            ),
                            trailing=trailing_button,
                        ),
                    )
                    category_tasks_list.controls.append(task_card)
            page.update()

        def open_category_sheet(category_name, period_name):
            current_context["category"] = category_name
            current_context["period"] = period_name
            refresh_category_tasks_view()
            page.open(category_sheet)

        def build_vertical_menu(period_name):
            menu_column = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO)
            for cat_name, bg_col, text_col in categories:
                menu_column.controls.append(
                    ft.Container(
                        content=ft.Row(
                            [
                                ft.Text(
                                    cat_name,
                                    size=16,
                                    weight=ft.FontWeight.BOLD,
                                    color=text_col,
                                ),
                                ft.Icon(
                                    ft.icons.ARROW_FORWARD_IOS,
                                    size=16,
                                    color=text_col,
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        bgcolor=ft.colors.WHITE,
                        padding=16,
                        border_radius=10,
                        border=ft.border.all(1, ft.colors.BLUE_100),
                        ink=True,
                        on_click=lambda e, c=cat_name, p=period_name: open_category_sheet(
                            c, p
                        ),
                    )
                )
            return ft.Container(content=menu_column, padding=15)

        # =================================================================
        # بناء شاشة المصروفات الكاملة (تبويب المصروفات)
        # =================================================================
        refresh_expenses_table()

        expenses_tab_content = ft.Container(
            padding=12,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.IconButton(
                                icon=ft.icons.FORMAT_LIST_BULLETED,
                                icon_color=ft.colors.BLUE_900,
                                bgcolor=ft.colors.WHITE,
                                tooltip="المطلوب شراؤه الآن (دوري)",
                                on_click=open_shopping_sheet,
                            ),
                            ft.IconButton(
                                icon=ft.icons.ADD_SHOPPING_CART,
                                icon_color=ft.colors.TEAL_800,
                                bgcolor=ft.colors.WHITE,
                                tooltip="قائمة التسوق للأسرة / واتساب",
                                on_click=lambda e: (
                                    refresh_quick_shopping_list(),
                                    page.open(quick_shopping_sheet),
                                ),
                            ),
                            ft.ElevatedButton(
                                "ديون عليّ",
                                icon=ft.icons.ARROW_UPWARD,
                                bgcolor=ft.colors.RED_700,
                                color=ft.colors.WHITE,
                                on_click=lambda e: open_debt_dialog("ON_ME"),
                                expand=True,
                            ),
                            ft.ElevatedButton(
                                "ديون لي",
                                icon=ft.icons.ARROW_DOWNWARD,
                                bgcolor=ft.colors.GREEN_700,
                                color=ft.colors.WHITE,
                                on_click=lambda e: open_debt_dialog("FOR_ME"),
                                expand=True,
                            ),
                        ],
                        spacing=6,
                    ),
                    expenses_table_container,
                    ft.Row(
                        [
                            ft.ElevatedButton(
                                "إضافة بند جديد (+)",
                                icon=ft.icons.ADD,
                                bgcolor=ft.colors.BLUE_800,
                                color=ft.colors.WHITE,
                                on_click=open_add_expense_item_dialog,
                                expand=True,
                            )
                        ]
                    ),
                ],
                spacing=10,
                expand=True,
            ),
        )

        # =================================================================
        # الهيدر الرئيسي والتبويبات وشريط التقارير السفلي
        # =================================================================
        motivation_header = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.IconButton(
                                icon=ft.icons.MENU,
                                tooltip="سجل المهام",
                                on_click=lambda e: (
                                    update_drawer_achievements(),
                                    page.open(drawer),
                                ),
                            ),
                            ft.Container(
                                content=ft.Row(
                                    [
                                        ft.Icon(
                                            ft.icons.STAR,
                                            color=ft.colors.AMBER_800,
                                            size=18,
                                        ),
                                        points_text,
                                    ]
                                ),
                                bgcolor=ft.colors.AMBER_50,
                                padding=5,
                                border_radius=15,
                            ),
                            ft.IconButton(
                                icon=ft.icons.SETTINGS,
                                tooltip="الإعدادات",
                                icon_color=ft.colors.BLUE_900,
                                on_click=lambda e: (
                                    refresh_units_ui(),
                                    page.open(settings_sheet),
                                ),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Row(
                        [
                            ft.Icon(
                                ft.icons.LIGHTBULB_OUTLINE,
                                color=ft.colors.AMBER_700,
                                size=18,
                            ),
                            banner_tip,
                        ]
                    ),
                ]
            ),
            bgcolor=ft.colors.WHITE,
            padding=12,
            border_radius=ft.border_radius.only(
                bottom_left=18, bottom_right=18
            ),
            border=ft.border.only(
                bottom=ft.BorderSide(2, ft.colors.BLUE_100)
            ),
        )

        active_tab_domain = {"domain": "TASKS"}

        def on_tab_change(e):
            active_tab_domain["domain"] = (
                "FINANCE" if e.control.selected_index == 3 else "TASKS"
            )

        tabs = ft.Tabs(
            selected_index=0,
            expand=True,
            label_color=ft.colors.BLUE_900,
            indicator_color=ft.colors.BLUE_700,
            on_change=on_tab_change,
            tabs=[
                ft.Tab(
                    text="يومية",
                    icon=ft.icons.TODAY,
                    content=build_vertical_menu("يومية"),
                ),
                ft.Tab(
                    text="أسبوعية",
                    icon=ft.icons.DATE_RANGE,
                    content=build_vertical_menu("أسبوعية"),
                ),
                ft.Tab(
                    text="شهرية",
                    icon=ft.icons.CALENDAR_MONTH,
                    content=build_vertical_menu("شهرية"),
                ),
                ft.Tab(
                    text="المصروفات",
                    icon=ft.icons.ACCOUNT_BALANCE_WALLET,
                    content=expenses_tab_content,
                ),
            ],
        )

        bottom_reports_bar = ft.Container(
            content=ft.Row(
                [
                    ft.ElevatedButton(
                        "تقرير يومي",
                        icon=ft.icons.TODAY,
                        bgcolor=ft.colors.BLUE_700,
                        color=ft.colors.WHITE,
                        on_click=lambda e: open_report(
                            "يومي", active_tab_domain["domain"]
                        ),
                        expand=True,
                    ),
                    ft.ElevatedButton(
                        "تقرير أسبوعي",
                        icon=ft.icons.VIEW_WEEK,
                        bgcolor=ft.colors.BLUE_800,
                        color=ft.colors.WHITE,
                        on_click=lambda e: open_report(
                            "أسبوعي", active_tab_domain["domain"]
                        ),
                        expand=True,
                    ),
                    ft.ElevatedButton(
                        "تقرير شهري",
                        icon=ft.icons.CALENDAR_MONTH,
                        bgcolor=ft.colors.BLUE_900,
                        color=ft.colors.WHITE,
                        on_click=lambda e: open_report(
                            "شهري", active_tab_domain["domain"]
                        ),
                        expand=True,
                    ),
                ],
                spacing=6,
            ),
            padding=8,
            bgcolor=ft.colors.WHITE,
            border=ft.border.only(top=ft.BorderSide(1, ft.colors.BLUE_100)),
        )

        page.add(motivation_header, tabs, bottom_reports_bar)

    except Exception:
        error_details = traceback.format_exc()
        page.add(
            ft.Container(
                content=ft.Column(
                    [
                        ft.Text(
                            "❌ حدث خطأ برمجي:",
                            color=ft.colors.RED_800,
                            weight=ft.FontWeight.BOLD,
                        ),
                        ft.Text(
                            error_details,
                            size=12,
                            color=ft.colors.RED_900,
                            selectable=True,
                        ),
                    ],
                    scroll=ft.ScrollMode.AUTO,
                ),
                bgcolor=ft.colors.RED_50,
                padding=20,
                border_radius=10,
                expand=True,
            )
        )
        page.update()


if __name__ == "__main__":
    ft.app(target=main)

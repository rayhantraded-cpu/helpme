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
DB_FILE_NAME = "personal_assistant_v5.db"


def get_storage_path() -> Path:
    """اختيار مسار تخزين ثابت قدر الإمكان مع fallback آمن دون أي انهيار."""
    candidates = []
    for env_var in ("FLET_APP_STORAGE_DATA", "ANDROID_DATA", "HOME"):
        val = os.environ.get(env_var)
        if val:
            candidates.append(Path(val) / APP_DIR_NAME)
    candidates.append(Path(os.getcwd()) / APP_DIR_NAME)

    for folder in candidates:
        try:
            folder.mkdir(parents=True, exist_ok=True)
            test_file = folder / ".write_test"
            test_file.write_text("ok", encoding="utf-8")
            test_file.unlink(missing_ok=True)
            return folder
        except Exception:
            continue

    return Path(os.getcwd())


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
                daily_target INTEGER DEFAULT 1,
                has_schedule INTEGER DEFAULT 0,
                scheduled_date TEXT DEFAULT '',
                scheduled_time TEXT DEFAULT '',
                is_priority INTEGER DEFAULT 0,
                flexible_habit INTEGER DEFAULT 0,
                min_target_desc TEXT DEFAULT '',
                habit_standard TEXT DEFAULT 'يومي',
                note TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS task_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                log_date TEXT NOT NULL,
                log_time TEXT DEFAULT '',
                units_done INTEGER DEFAULT 1,
                mode TEXT DEFAULT 'FULL',
                note TEXT DEFAULT ''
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
                phone_number TEXT DEFAULT '',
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

        seeded_tasks = conn.execute(
            "SELECT value FROM app_state WHERE key = 'default_tasks_seeded_v5'"
        ).fetchone()
        if not seeded_tasks:
            default_routine_tasks = [
                # مهام روحية (يومية)
                (
                    "قراءة ورد قرآني",
                    "",
                    "يومية",
                    "🕊️ مهام روحية",
                    1,
                    0,
                    "",
                    "",
                    1,
                    1,
                    "قراءة صفحة واحدة على الأقل",
                    "يومي",
                    "",
                ),
                (
                    "أداء صلاة النافلة (4 نوافل)",
                    "",
                    "يومية",
                    "🕊️ مهام روحية",
                    1,
                    0,
                    "",
                    "",
                    0,
                    1,
                    "ركعتان خفيفتان",
                    "يومي",
                    "",
                ),
                (
                    "أذكار الصباح (النصف الأول من اليوم)",
                    "",
                    "يومية",
                    "🕊️ مهام روحية",
                    1,
                    1,
                    "",
                    "07:30",
                    1,
                    1,
                    "أذكار مختصرة",
                    "يومي",
                    "",
                ),
                (
                    "أذكار المساء (النصف الثاني من اليوم)",
                    "",
                    "يومية",
                    "🕊️ مهام روحية",
                    1,
                    1,
                    "",
                    "16:30",
                    0,
                    1,
                    "أذكار مختصرة",
                    "يومي",
                    "",
                ),
                # مهام بدنية وصحية (يومية)
                (
                    "رياضة المشي",
                    "",
                    "يومية",
                    "💪 مهام بدنية وصحية",
                    1,
                    0,
                    "",
                    "",
                    1,
                    1,
                    "المشي 5 دقائق داخل المنزل أو الحي",
                    "5 مرات أسبوعياً",
                    "",
                ),
                (
                    "تمرين الضغط",
                    "",
                    "يومية",
                    "💪 مهام بدنية وصحية",
                    1,
                    0,
                    "",
                    "",
                    0,
                    1,
                    "5 عدات خفيفة",
                    "5 مرات أسبوعياً",
                    "",
                ),
                (
                    "تمرين السكوات",
                    "",
                    "يومية",
                    "💪 مهام بدنية وصحية",
                    1,
                    0,
                    "",
                    "",
                    0,
                    1,
                    "10 عدات خفيفة",
                    "5 مرات أسبوعياً",
                    "",
                ),
                (
                    "شرب الماء",
                    "",
                    "يومية",
                    "💪 مهام بدنية وصحية",
                    6,
                    0,
                    "",
                    "",
                    0,
                    1,
                    "كوبان من الماء على الأقل",
                    "يومي",
                    "",
                ),
                # مهام تطويرية (يومية)
                (
                    "قراءة 10 صفحات من كتاب",
                    "",
                    "يومية",
                    "📚 مهام تعليمية",
                    1,
                    0,
                    "",
                    "",
                    0,
                    1,
                    "قراءة صفحة واحدة فقط",
                    "20 مرة شهرياً",
                    "",
                ),
                # مهام اجتماعية (أسبوعية)
                (
                    "الاطمئنان على الوالدين (مرتان كأقل تقدير)",
                    "",
                    "أسبوعية",
                    "🤝 مهام اجتماعية",
                    2,
                    0,
                    "",
                    "",
                    0,
                    0,
                    "",
                    "أسبوعي",
                    "",
                ),
                (
                    "الاطمئنان على الأجداد والجدات (مرتان كأقل تقدير)",
                    "",
                    "أسبوعية",
                    "🤝 مهام اجتماعية",
                    2,
                    0,
                    "",
                    "",
                    0,
                    0,
                    "",
                    "أسبوعي",
                    "",
                ),
            ]
            conn.executemany(
                """
                INSERT INTO tasks (
                    title, link, period, category, daily_target,
                    has_schedule, scheduled_date, scheduled_time,
                    is_priority, flexible_habit, min_target_desc, habit_standard, note
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                default_routine_tasks,
            )
            conn.execute(
                "INSERT OR REPLACE INTO app_state(key, value) VALUES('default_tasks_seeded_v5', '1')"
            )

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


def ensure_daily_rollover():
    today_str = datetime.date.today().isoformat()
    with connect_db() as conn:
        last_active = conn.execute(
            "SELECT value FROM app_state WHERE key = 'last_active_date'"
        ).fetchone()
        if not last_active or last_active["value"] != today_str:
            conn.execute(
                "INSERT OR REPLACE INTO app_state(key, value) VALUES('last_active_date', ?)",
                (today_str,),
            )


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
        diff_days = (datetime.date.today() - last_date).days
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
    "🌅 بركة يومك في بكورك! ابدأ بخطوة واحدة واضحة.",
    "☀️ صباح الاتزان! خطوة صغيرة ثابتة تصنع الفارق.",
]
AFTERNOON_MESSAGES = [
    "🌤️ منتصف اليوم فرصة لمراجعة الأذكار وأهم مهامك.",
    "☕ وقفة هادئة ثم استكمال ما تبقى بمرونة.",
]
EVENING_MESSAGES = [
    "🌙 هدوء المساء وقت الأذكار والاطمئنان على الأهل.",
    "✨ أثر اليوم محفوظ؛ وغداً نستأنف بخطوات واعية.",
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
        ensure_daily_rollover()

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

        def send_to_whatsapp(text_content: str, phone: str = ""):
            encoded = urllib.parse.quote(text_content)
            clean_phone = "".join(ch for ch in (phone or "") if ch.isdigit())
            wa_url = (
                f"https://wa.me/{clean_phone}?text={encoded}"
                if clean_phone
                else f"https://wa.me/?text={encoded}"
            )
            page.set_clipboard(text_content)
            page.launch_url(wa_url)
            page.open(
                ft.SnackBar(content=ft.Text("تم نسخ النص وفتح واتساب."))
            )

        def call_phone(phone: str):
            clean_phone = "".join(
                ch for ch in (phone or "") if ch.isdigit() or ch == "+"
            )
            if not clean_phone:
                page.open(
                    ft.SnackBar(content=ft.Text("لا يوجد رقم جوال مسجل."))
                )
                return
            page.launch_url(f"tel:{clean_phone}")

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
        # شاشة المصروفات الأسبوعية + تعديل السقف + الديون وتذكير الاستحقاق
        # =================================================================
        expenses_table_container = ft.Column(
            scroll=ft.ScrollMode.AUTO, expand=True
        )
        shopping_list_col = ft.Column(
            spacing=10, scroll=ft.ScrollMode.AUTO, height=350
        )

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
                            "البنود المستحقة حسب دورتها الزمنية:",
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

        # --- الديون ---
        debt_state = {"type": "ON_ME"}
        debt_amount_input = ft.TextField(
            label="مبلغ الدين", keyboard_type=ft.KeyboardType.NUMBER
        )
        debt_person_input = ft.TextField(label="اسم الشخص")
        debt_phone_input = ft.TextField(
            label="رقم الجوال (اختياري)", keyboard_type=ft.KeyboardType.PHONE
        )
        debt_due_input = ft.TextField(
            label="موعد الاستحقاق (YYYY-MM-DD)",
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
                    INSERT INTO debts (debt_type, person_name, phone_number, amount, due_date, notes, created_date)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        debt_state["type"],
                        debt_person_input.value.strip(),
                        debt_phone_input.value.strip(),
                        amt,
                        debt_due_input.value.strip(),
                        debt_notes_input.value.strip(),
                        datetime.date.today().isoformat(),
                    ),
                )

            debt_amount_input.value = ""
            debt_person_input.value = ""
            debt_phone_input.value = ""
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
                    debt_phone_input,
                    debt_due_input,
                    debt_notes_input,
                    ft.ElevatedButton(
                        "حفظ البيانات",
                        icon=ft.icons.SAVE,
                        bgcolor=ft.colors.BLUE_800,
                        color=ft.colors.WHITE,
                        on_click=save_debt,
                    ),
                ],
                tight=True,
                spacing=8,
                scroll=ft.ScrollMode.AUTO,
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

        due_debts_col = ft.Column(
            spacing=8, scroll=ft.ScrollMode.AUTO, height=280
        )

        def postpone_debt_due_date(debt_id, days=3):
            with connect_db() as conn:
                row = conn.execute(
                    "SELECT due_date FROM debts WHERE id = ?", (debt_id,)
                ).fetchone()
                base_date = datetime.date.today()
                if row and row["due_date"]:
                    try:
                        parsed = datetime.date.fromisoformat(row["due_date"])
                        if parsed >= base_date:
                            base_date = parsed
                    except ValueError:
                        pass
                new_due = (
                    base_date + datetime.timedelta(days=days)
                ).isoformat()
                conn.execute(
                    "UPDATE debts SET due_date = ? WHERE id = ?",
                    (new_due, debt_id),
                )
            refresh_due_debts_dialog()
            page.open(
                ft.SnackBar(
                    content=ft.Text(f"تم تأجيل الموعد إلى {new_due}")
                )
            )

        def settle_debt(debt_id):
            with connect_db() as conn:
                conn.execute(
                    "UPDATE debts SET is_settled = 1 WHERE id = ?", (debt_id,)
                )
            refresh_due_debts_dialog()
            page.open(ft.SnackBar(content=ft.Text("تم تسوية الدين ✅")))

        debt_reminder_dialog = ft.AlertDialog(
            title=ft.Text(
                "🔔 تذكير باستحقاق الديون", color=ft.colors.BLUE_900
            ),
            content=due_debts_col,
            actions=[
                ft.TextButton(
                    "إغلاق",
                    on_click=lambda e: page.close(debt_reminder_dialog),
                )
            ],
        )

        def get_due_debts_rows():
            limit_date = (
                datetime.date.today() + datetime.timedelta(days=2)
            ).isoformat()
            with connect_db() as conn:
                return conn.execute(
                    """
                    SELECT * FROM debts
                    WHERE is_settled = 0 AND due_date != '' AND due_date <= ?
                    ORDER BY due_date ASC
                """,
                    (limit_date,),
                ).fetchall()

        def refresh_due_debts_dialog():
            due_debts_col.controls.clear()
            rows = get_due_debts_rows()
            if not rows:
                due_debts_col.controls.append(
                    ft.Text(
                        "لا توجد ديون مستحقة حالياً.",
                        color=ft.colors.GREEN_800,
                    )
                )
            for d in rows:
                t_lbl = "دين عليك 🔴" if d["debt_type"] == "ON_ME" else "دين لك 🟢"
                msg_txt = (
                    f"السلام عليكم {d['person_name']}، تذكير بموعد استحقاق مبلغ ({d['amount']:,.0f}) بتاريخ {d['due_date']}."
                )
                due_debts_col.controls.append(
                    ft.Card(
                        color=ft.colors.RED_50
                        if d["debt_type"] == "ON_ME"
                        else ft.colors.GREEN_50,
                        content=ft.Container(
                            padding=10,
                            content=ft.Column(
                                [
                                    ft.Text(
                                        f"{t_lbl} - {d['person_name']} ({d['amount']:,.0f})",
                                        weight=ft.FontWeight.BOLD,
                                        size=13,
                                    ),
                                    ft.Text(
                                        f"الاستحقاق: {d['due_date']} | الجوال: {d['phone_number'] or 'غير مسجل'}",
                                        size=11,
                                    ),
                                    ft.Row(
                                        [
                                            ft.IconButton(
                                                icon=ft.icons.CALL,
                                                icon_color=ft.colors.BLUE_800,
                                                tooltip="اتصال",
                                                on_click=lambda e, ph=d[
                                                    "phone_number"
                                                ]: call_phone(ph),
                                            ),
                                            ft.IconButton(
                                                icon=ft.icons.CHAT,
                                                icon_color=ft.colors.GREEN_700,
                                                tooltip="رسالة واتساب",
                                                on_click=lambda e, m=msg_txt, ph=d[
                                                    "phone_number"
                                                ]: send_to_whatsapp(m, ph),
                                            ),
                                            ft.TextButton(
                                                "تأجيل 3 أيام",
                                                on_click=lambda e, did=d[
                                                    "id"
                                                ]: postpone_debt_due_date(
                                                    did, 3
                                                ),
                                            ),
                                            ft.TextButton(
                                                "تسوية",
                                                on_click=lambda e, did=d[
                                                    "id"
                                                ]: settle_debt(did),
                                            ),
                                        ],
                                        wrap=True,
                                    ),
                                ],
                                spacing=4,
                            ),
                        ),
                    )
                )
            page.update()

        def refresh_expenses_table():
            expenses_table_container.controls.clear()
            sat_str, fri_str = get_saturday_week_range()

            header_info = ft.Container(
                content=ft.Text(
                    f"📅 التجميع الأسبوعي (السبت {sat_str} إلى الجمعة {fri_str})",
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
        # نظام التقارير وتصدير البرومبت التحليلي للذكاء الاصطناعي
        # =================================================================
        report_view_col = ft.Column(
            spacing=12, scroll=ft.ScrollMode.AUTO, height=350
        )
        last_generated_report_text = {"text": ""}

        def copy_report_to_clipboard(e):
            if last_generated_report_text["text"]:
                page.set_clipboard(last_generated_report_text["text"])
                page.open(
                    ft.SnackBar(
                        content=ft.Text("📄 تم نسخ التقرير / البرومبت بنجاح!")
                    )
                )

        def send_report_whatsapp(e):
            if last_generated_report_text["text"]:
                send_to_whatsapp(last_generated_report_text["text"])

        def build_ai_prompt_text(scope: str, start_d: str, end_d: str) -> str:
            with connect_db() as conn:
                tasks_rows = conn.execute("SELECT * FROM tasks").fetchall()
                logs_rows = conn.execute(
                    """
                    SELECT tl.*, t.title, t.period, t.category, t.daily_target, t.min_target_desc, t.habit_standard
                    FROM task_logs tl
                    JOIN tasks t ON tl.task_id = t.id
                    WHERE tl.log_date >= ? AND tl.log_date <= ?
                """,
                    (start_d, end_d),
                ).fetchall()

                exp_rows = conn.execute(
                    """
                    SELECT item_name, SUM(amount) as total_amt, SUM(quantity) as total_qty
                    FROM expense_logs
                    WHERE log_date >= ? AND log_date <= ?
                    GROUP BY item_name
                """,
                    (start_d, end_d),
                ).fetchall()

                debts_rows = conn.execute(
                    """
                    SELECT debt_type, person_name, amount, due_date, is_settled
                    FROM debts
                    WHERE is_settled = 0
                """
                ).fetchall()

            done_by_task = {}
            min_count = 0
            full_count = 0
            notes_list = []

            for lg in logs_rows:
                tid = lg["task_id"]
                done_by_task[tid] = done_by_task.get(tid, 0) + (
                    lg["units_done"] or 1
                )
                if lg["mode"] == "MIN":
                    min_count += 1
                else:
                    full_count += 1
                if lg["note"]:
                    notes_list.append(f"- {lg['title']}: {lg['note']}")

            task_lines = []
            for t in tasks_rows:
                achieved = done_by_task.get(t["id"], 0)
                line = (
                    f"- [{t['period']} | {t['category']}] {t['title']}: "
                    f"المسجل في الفترة={achieved} (الهدف={t['daily_target']})"
                )
                if t["flexible_habit"]:
                    line += (
                        f" | عادة مرنة (معيار: {t['habit_standard']}، حد أدنى: {t['min_target_desc'] or 'محدد'})"
                    )
                task_lines.append(line)

            exp_lines = [
                f"- {r['item_name']}: {r['total_amt']:,.0f} (كمية: {r['total_qty']})"
                for r in exp_rows
            ] or ["- لا توجد مصروفات مسجلة في هذه الفترة."]

            debt_lines = [
                f"- [{'عليّ' if d['debt_type'] == 'ON_ME' else 'لي'}] {d['person_name']}: {d['amount']:,.0f} (استحقاق: {d['due_date'] or 'غير محدد'})"
                for d in debts_rows
            ] or ["- لا توجد ديون قائمة غير مسواة."]

            scope_instruction = {
                "يومي": "تجميع أداء المهام اليومية والمصروفات لليوم.",
                "أسبوعي": "تجميع أداء المهام اليومية والأسبوعية خلال الأسبوع والمصروفات.",
                "شهري": "تجميع أداء المهام اليومية والأسبوعية والشهرية والعادات المرنة والمصروفات خلال الشهر.",
            }.get(scope, "")

            return (
                f"أنت مستشار تطوير ذات وانضباط مالي وتحليل سلوكي.\n"
                f"المطلوب ({scope} — من {start_d} إلى {end_d}): {scope_instruction}\n\n"
                f"1) ملخص الإنجاز:\n"
                f"- مرات الإنجاز الكامل: {full_count}\n"
                f"- مرات الإنجاز بالحد الأدنى (حماية الاستمرارية في الأيام الصعبة): {min_count}\n\n"
                f"2) تفاصيل المهام والعادات:\n"
                + "\n".join(task_lines)
                + "\n\n3) المصروفات المسجلة:\n"
                + "\n".join(exp_lines)
                + "\n\n4) الديون القائمة:\n"
                + "\n".join(debt_lines)
                + (
                    "\n\n5) ملاحظات وأثر الإنجاز:\n" + "\n".join(notes_list)
                    if notes_list
                    else ""
                )
                + "\n\nأعطني:\n"
                "- قراءة واضحة لنقاط القوة وأنماط التعثر أو التذبذب.\n"
                "- ملاحظات ونصائح عملية مختصرة وقابلة للتطبيق.\n"
                "- مقترحات محددة لتحسين المهام أو تعديل الحد الأدنى أو السقوف المالية دون إرهاق."
            )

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

            ai_prompt = build_ai_prompt_text(report_scope, start_d, end_d)
            lines = [
                f"📊 *التقرير ال{report_scope}* ({start_d} إلى {end_d})",
                "=" * 26,
            ]

            with connect_db() as conn:
                if domain == "TASKS":
                    all_tasks = conn.execute("SELECT * FROM tasks").fetchall()
                    logs = conn.execute(
                        """
                        SELECT tl.*, t.title, t.period, t.category, t.has_schedule, t.scheduled_date, t.scheduled_time
                        FROM task_logs tl
                        JOIN tasks t ON tl.task_id = t.id
                        WHERE tl.log_date >= ? AND tl.log_date <= ?
                        ORDER BY tl.id DESC
                    """,
                        (start_d, end_d),
                    ).fetchall()

                    total_units = sum(int(x["units_done"] or 1) for x in logs)
                    min_units = sum(
                        int(x["units_done"] or 1)
                        for x in logs
                        if x["mode"] == "MIN"
                    )

                    lines.append(
                        f"✅ إجمالي وحدات الإنجاز في الفترة: {total_units} (منها {min_units} بالحد الأدنى)"
                    )
                    lines.append(f"🏆 النقاط الحالية: {get_points()} نقطة")
                    lines.append("\n📌 سجل الإنجاز:")
                    if not logs:
                        lines.append("- لا توجد إنجازات مسجلة في هذه الفترة.")
                    for lg in logs:
                        sched_info = ""
                        if lg["has_schedule"]:
                            sched_info = f" | وقت/موعد: {lg['scheduled_date']} {lg['scheduled_time']}".strip()
                        mode_tag = (
                            " [حد أدنى]" if lg["mode"] == "MIN" else ""
                        )
                        lines.append(
                            f"- {lg['title']}{mode_tag} (+{lg['units_done']}){sched_info}"
                        )
                        if lg["note"]:
                            lines.append(f"   ملاحظة: {lg['note']}")

                    report_view_col.controls.extend(
                        [
                            ft.Row(
                                [
                                    ft.Container(
                                        content=ft.Column(
                                            [
                                                ft.Text("الإنجاز", size=11),
                                                ft.Text(
                                                    f"{total_units}",
                                                    size=20,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=ft.colors.GREEN_800,
                                                ),
                                            ],
                                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        bgcolor=ft.colors.GREEN_50,
                                        padding=10,
                                        border_radius=10,
                                        expand=True,
                                    ),
                                    ft.Container(
                                        content=ft.Column(
                                            [
                                                ft.Text(
                                                    "حد أدنى 🛡️", size=11
                                                ),
                                                ft.Text(
                                                    f"{min_units}",
                                                    size=20,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=ft.colors.AMBER_800,
                                                ),
                                            ],
                                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        bgcolor=ft.colors.AMBER_50,
                                        padding=10,
                                        border_radius=10,
                                        expand=True,
                                    ),
                                    ft.Container(
                                        content=ft.Column(
                                            [
                                                ft.Text("المهام", size=11),
                                                ft.Text(
                                                    f"{len(all_tasks)}",
                                                    size=20,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=ft.colors.BLUE_800,
                                                ),
                                            ],
                                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        bgcolor=ft.colors.BLUE_50,
                                        padding=10,
                                        border_radius=10,
                                        expand=True,
                                    ),
                                ]
                            ),
                            ft.Text(
                                "سجل الإنجاز في الفترة:",
                                weight=ft.FontWeight.BOLD,
                            ),
                        ]
                    )
                    for lg in logs:
                        date_part = (
                            f" ({lg['log_date']} {lg['log_time']})"
                            if lg["has_schedule"]
                            else ""
                        )
                        mode_lbl = (
                            " [حد أدنى]" if lg["mode"] == "MIN" else ""
                        )
                        report_view_col.controls.append(
                            ft.Text(
                                f"• {lg['title']}{mode_lbl} (+{lg['units_done']}){date_part}",
                                size=12,
                            )
                        )
                        if lg["note"]:
                            report_view_col.controls.append(
                                ft.Text(
                                    f"   ↳ {lg['note']}",
                                    size=11,
                                    color=ft.colors.GREY_700,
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
                        WHERE debt_type='ON_ME' AND is_settled=0
                    """
                    ).fetchone()["s"]

                    debts_for_me = conn.execute(
                        """
                        SELECT COALESCE(SUM(amount), 0) as s FROM debts
                        WHERE debt_type='FOR_ME' AND is_settled=0
                    """
                    ).fetchone()["s"]

                    lines.append(f"💸 إجمالي المصروفات: {exp_sum:,.0f}")
                    for ei in exp_by_item:
                        lines.append(
                            f"  * {ei['item_name']}: {ei['a']:,.0f} (الكمية: {ei['q']})"
                        )
                    lines.append(f"\n🔴 إجمالي ديون عليّ: {debts_on_me:,.0f}")
                    lines.append(f"🟢 إجمالي ديون لي: {debts_for_me:,.0f}")

                    report_view_col.controls.extend(
                        [
                            ft.Text(
                                f"إجمالي المصروفات: {exp_sum:,.0f}",
                                weight=ft.FontWeight.BOLD,
                                size=14,
                            ),
                            ft.Text(
                                f"ديون عليّ: {debts_on_me:,.0f} | ديون لي: {debts_for_me:,.0f}",
                                size=12,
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

            report_view_col.controls.append(ft.Divider())
            report_view_col.controls.append(
                ft.Text(
                    "🤖 برومبت جاهز للذكاء الاصطناعي:",
                    weight=ft.FontWeight.BOLD,
                    size=12,
                    color=ft.colors.INDIGO_900,
                )
            )
            report_view_col.controls.append(
                ft.Container(
                    content=ft.Text(ai_prompt, size=11, selectable=True),
                    bgcolor=ft.colors.GREY_100,
                    padding=10,
                    border_radius=8,
                )
            )

            last_generated_report_text["text"] = "\n".join(lines) + "\n\n" + ai_prompt
            page.update()

        def copy_only_ai_prompt(e):
            sat_str, fri_str = get_saturday_week_range()
            prompt_txt = build_ai_prompt_text("أسبوعي", sat_str, fri_str)
            page.set_clipboard(prompt_txt)
            page.open(
                ft.SnackBar(
                    content=ft.Text(
                        "🤖 تم نسخ برومبت التحليل للذكاء الاصطناعي!"
                    )
                )
            )

        unified_reports_sheet = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    "📊 مركز التقارير والبرومبت الذكي",
                                    size=17,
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
                                    "نسخ الكل",
                                    icon=ft.icons.COPY,
                                    on_click=copy_report_to_clipboard,
                                ),
                                ft.OutlinedButton(
                                    "برومبت AI",
                                    icon=ft.icons.AUTO_AWESOME,
                                    on_click=copy_only_ai_prompt,
                                ),
                                ft.ElevatedButton(
                                    "واتساب",
                                    icon=ft.icons.SEND,
                                    bgcolor=ft.colors.GREEN_700,
                                    color=ft.colors.WHITE,
                                    on_click=send_report_whatsapp,
                                    expand=True,
                                ),
                            ],
                            spacing=6,
                        ),
                    ]
                ),
                padding=18,
                height=570,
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
        # إدارة المهام + قائمة الإنجاز المنبثقة (AlertDialog) + أولويات قابلة للتأكيد
        # =================================================================
        def get_task_completed_today(task_id: int) -> int:
            today_str = datetime.date.today().isoformat()
            with connect_db() as conn:
                r = conn.execute(
                    "SELECT COALESCE(SUM(units_done), 0) as s FROM task_logs WHERE task_id = ? AND log_date = ?",
                    (task_id, today_str),
                ).fetchone()
                return int(r["s"] or 0)

        popup_tasks_col = ft.Column(
            spacing=8, scroll=ft.ScrollMode.AUTO, height=340
        )

        def refresh_popup_checklist():
            popup_tasks_col.controls.clear()
            today_str = datetime.date.today().isoformat()
            with connect_db() as conn:
                rows = conn.execute(
                    """
                    SELECT * FROM tasks
                    WHERE period = 'يومية'
                       OR (has_schedule = 1 AND scheduled_date = ?)
                    ORDER BY is_priority DESC, id ASC
                """,
                    (today_str,),
                ).fetchall()

            if not rows:
                popup_tasks_col.controls.append(
                    ft.Text(
                        "لا توجد مهام لليوم.", color=ft.colors.GREY_600
                    )
                )
            else:
                for r in rows:
                    t_dict = dict(r)
                    target = max(1, int(t_dict["daily_target"] or 1))
                    done_today = get_task_completed_today(t_dict["id"])
                    remaining = max(0, target - done_today)
                    is_done = remaining == 0

                    # تاريخ الإنجاز يظهر فقط إذا كان للمهمة وقت/تاريخ محدد وتم إنجازها
                    done_date_str = ""
                    if t_dict["has_schedule"] and done_today > 0:
                        with connect_db() as c2:
                            last_lg = c2.execute(
                                "SELECT log_date, log_time FROM task_logs WHERE task_id = ? AND log_date = ? ORDER BY id DESC LIMIT 1",
                                (t_dict["id"], today_str),
                            ).fetchone()
                            if last_lg:
                                done_date_str = (
                                    f" | أُنجز: {last_lg['log_date']} {last_lg['log_time']}"
                                )

                    rem_label = (
                        f"منجز {done_today} — متبقي {remaining}{done_date_str}"
                        if not is_done
                        else f"مكتمل ({done_today}/{target}){done_date_str} ✅"
                    )

                    popup_tasks_col.controls.append(
                        ft.Container(
                            bgcolor=ft.colors.GREEN_50
                            if is_done
                            else ft.colors.BLUE_50,
                            padding=8,
                            border_radius=8,
                            content=ft.Row(
                                [
                                    ft.Column(
                                        [
                                            ft.Text(
                                                t_dict["title"],
                                                weight=ft.FontWeight.BOLD,
                                                size=13,
                                                color=ft.colors.BLUE_900,
                                            ),
                                            ft.Text(
                                                rem_label,
                                                size=11,
                                                color=ft.colors.GREEN_800
                                                if is_done
                                                else ft.colors.BLUE_800,
                                            ),
                                        ],
                                        spacing=2,
                                        expand=True,
                                    ),
                                    ft.ElevatedButton(
                                        "+1",
                                        bgcolor=ft.colors.BLUE_700,
                                        color=ft.colors.WHITE,
                                        on_click=lambda e, tid=t_dict[
                                            "id"
                                        ]: increment_task_progress(tid, "FULL"),
                                    ),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            ),
                        )
                    )
            page.update()

        completion_popup_dialog = ft.AlertDialog(
            title=ft.Text(
                "✅ قائمة تأكيد الإنجاز", color=ft.colors.BLUE_900
            ),
            content=popup_tasks_col,
            actions=[
                ft.TextButton(
                    "إغلاق",
                    on_click=lambda e: page.close(completion_popup_dialog),
                )
            ],
        )

        def open_completion_popup(e):
            refresh_popup_checklist()
            page.open(completion_popup_dialog)

        def refresh_all_task_views():
            refresh_category_tasks_view()
            refresh_priority_bar()
            refresh_popup_checklist()
            idx = tabs.selected_index
            period_map = {0: "يومية", 1: "أسبوعية", 2: "شهرية"}
            if idx in period_map:
                tabs.tabs[idx].content = build_vertical_menu(period_map[idx])
            page.update()

        def increment_task_progress(task_id: int, mode: str = "FULL"):
            today_str = datetime.date.today().isoformat()
            now_time = datetime.datetime.now().strftime("%H:%M")
            with connect_db() as conn:
                t_row = conn.execute(
                    "SELECT note FROM tasks WHERE id = ?", (task_id,)
                ).fetchone()
                current_note = t_row["note"] if t_row else ""
                conn.execute(
                    """
                    INSERT INTO task_logs (task_id, log_date, log_time, units_done, mode, note)
                    VALUES (?, ?, ?, 1, ?, ?)
                """,
                    (task_id, today_str, now_time, mode, current_note),
                )

            pts = get_points() + (10 if mode == "FULL" else 5)
            set_points(pts)
            points_text.value = f"{pts} نقطة"
            refresh_all_task_views()
            page.open(
                ft.SnackBar(
                    content=ft.Text(
                        "🌟 تم تأكيد الإنجاز (+1)"
                        if mode == "FULL"
                        else "🛡️ تم تأكيد الإنجاز بالحد الأدنى"
                    )
                )
            )

        def toggle_task_priority(task_id: int):
            with connect_db() as conn:
                row = conn.execute(
                    "SELECT is_priority FROM tasks WHERE id = ?", (task_id,)
                ).fetchone()
                if not row:
                    return
                if row["is_priority"] == 1:
                    conn.execute(
                        "UPDATE tasks SET is_priority = 0 WHERE id = ?",
                        (task_id,),
                    )
                else:
                    cnt = conn.execute(
                        "SELECT COUNT(*) as c FROM tasks WHERE is_priority = 1"
                    ).fetchone()["c"]
                    if cnt >= 3:
                        page.open(
                            ft.SnackBar(
                                content=ft.Text(
                                    "يمكن اختيار 3 مهام كأولوية يومية كحد أقصى."
                                )
                            )
                        )
                        return
                    conn.execute(
                        "UPDATE tasks SET is_priority = 1 WHERE id = ?",
                        (task_id,),
                    )
            refresh_all_task_views()

        priority_bar_col = ft.Column(spacing=4)

        def refresh_priority_bar():
            priority_bar_col.controls.clear()
            with connect_db() as conn:
                prio_tasks = conn.execute(
                    "SELECT * FROM tasks WHERE is_priority = 1 LIMIT 3"
                ).fetchall()
            if not prio_tasks:
                return
            cards = []
            for pt in prio_tasks:
                done_today = get_task_completed_today(pt["id"])
                target = max(1, int(pt["daily_target"] or 1))
                is_done = done_today >= target
                cards.append(
                    ft.Container(
                        bgcolor=ft.colors.GREEN_50
                        if is_done
                        else ft.colors.AMBER_50,
                        padding=ft.padding.symmetric(horizontal=8, vertical=3),
                        border_radius=8,
                        border=ft.border.all(
                            1,
                            ft.colors.GREEN_300
                            if is_done
                            else ft.colors.AMBER_200,
                        ),
                        content=ft.Row(
                            [
                                ft.Text(
                                    f"⭐ {pt['title']} ({done_today}/{target})",
                                    size=11,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.colors.BLUE_900,
                                ),
                                ft.ElevatedButton(
                                    "+1",
                                    bgcolor=ft.colors.GREEN_700
                                    if is_done
                                    else ft.colors.BLUE_700,
                                    color=ft.colors.WHITE,
                                    height=26,
                                    on_click=lambda e, tid=pt[
                                        "id"
                                    ]: increment_task_progress(tid, "FULL"),
                                ),
                            ],
                            spacing=4,
                            tight=True,
                        ),
                    )
                )
            priority_bar_col.controls.append(
                ft.Row(cards, wrap=True, spacing=6)
            )
            page.update()

        # --- نافذة إضافة / تعديل مهمة ---
        editing_task_id = {"id": None}
        task_title_input = ft.TextField(label="نص المهمة")
        task_link_input = ft.TextField(label="الرابط (اختياري)", expand=True)
        task_period_dropdown = ft.Dropdown(
            label="التكرار الدوري",
            value="يومية",
            options=[
                ft.dropdown.Option("يومية"),
                ft.dropdown.Option("أسبوعية"),
                ft.dropdown.Option("شهرية"),
            ],
        )
        task_daily_target_input = ft.TextField(
            label="عدد التكرارات المطلوبة",
            value="1",
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        task_priority_switch = ft.Switch(
            label="أولوية اليوم (ضمن أهم 3 مهام)", value=False
        )
        task_has_schedule_cb = ft.Checkbox(
            label="هل للمهمة وقت / تاريخ محدد؟", value=False
        )
        task_sched_date_input = ft.TextField(
            label="التاريخ (YYYY-MM-DD — للأسبوعية/الشهرية أو موعد محدد)",
            value=datetime.date.today().isoformat(),
            visible=False,
        )
        task_sched_time_input = ft.TextField(
            label="الساعة (مثال: 07:30 أو 18:00)",
            value="",
            visible=False,
        )
        task_flexible_cb = ft.Checkbox(
            label="تفعيل نظام العادة المرنة (مستوى حد أدنى لليوم الصعب)",
            value=False,
        )
        task_min_desc_input = ft.TextField(
            label="وصف الحد الأدنى (مثال: 5 دقائق مشي أو صفحة واحدة)",
            visible=False,
        )
        task_standard_dropdown = ft.Dropdown(
            label="معيار الاستمرارية",
            value="يومي",
            visible=False,
            options=[
                ft.dropdown.Option("يومي"),
                ft.dropdown.Option("5 مرات أسبوعياً"),
                ft.dropdown.Option("20 مرة شهرياً"),
            ],
        )
        task_note_input = ft.TextField(
            label="ملاحظة / أثر الإنجاز (اختياري)", multiline=True, min_lines=2
        )

        def on_schedule_cb_change(e):
            is_sched = bool(task_has_schedule_cb.value)
            is_daily = (task_period_dropdown.value or "يومية") == "يومية"
            task_sched_time_input.visible = is_sched
            task_sched_date_input.visible = is_sched and not is_daily
            page.update()

        def on_flexible_cb_change(e):
            is_flex = bool(task_flexible_cb.value)
            task_min_desc_input.visible = is_flex
            task_standard_dropdown.visible = is_flex
            page.update()

        task_has_schedule_cb.on_change = on_schedule_cb_change
        task_period_dropdown.on_change = on_schedule_cb_change
        task_flexible_cb.on_change = on_flexible_cb_change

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

        def open_add_task_dialog(e):
            editing_task_id["id"] = None
            add_task_dialog.title = ft.Text(
                "إضافة مهمة جديدة", color=ft.colors.BLUE_900
            )
            task_title_input.value = ""
            task_link_input.value = ""
            task_period_dropdown.value = current_context["period"] or "يومية"
            task_daily_target_input.value = "1"
            task_priority_switch.value = False
            task_has_schedule_cb.value = False
            task_sched_date_input.value = datetime.date.today().isoformat()
            task_sched_time_input.value = ""
            task_sched_date_input.visible = False
            task_sched_time_input.visible = False
            task_flexible_cb.value = False
            task_min_desc_input.value = ""
            task_standard_dropdown.value = "يومي"
            task_min_desc_input.visible = False
            task_standard_dropdown.visible = False
            task_note_input.value = ""
            page.open(add_task_dialog)

        def open_edit_task_dialog(t_dict):
            editing_task_id["id"] = t_dict["id"]
            add_task_dialog.title = ft.Text(
                f"تعديل المهمة: {t_dict['title']}", color=ft.colors.BLUE_900
            )
            task_title_input.value = t_dict["title"]
            task_link_input.value = t_dict["link"] or ""
            task_period_dropdown.value = t_dict["period"] or "يومية"
            task_daily_target_input.value = str(t_dict["daily_target"] or 1)
            task_priority_switch.value = bool(t_dict["is_priority"])

            has_sched = bool(t_dict["has_schedule"])
            task_has_schedule_cb.value = has_sched
            task_sched_date_input.value = (
                t_dict["scheduled_date"] or datetime.date.today().isoformat()
            )
            task_sched_time_input.value = t_dict["scheduled_time"] or ""
            is_daily = (t_dict["period"] or "يومية") == "يومية"
            task_sched_time_input.visible = has_sched
            task_sched_date_input.visible = has_sched and not is_daily

            is_flex = bool(t_dict["flexible_habit"])
            task_flexible_cb.value = is_flex
            task_min_desc_input.value = t_dict["min_target_desc"] or ""
            task_standard_dropdown.value = t_dict["habit_standard"] or "يومي"
            task_min_desc_input.visible = is_flex
            task_standard_dropdown.visible = is_flex

            task_note_input.value = t_dict["note"] or ""
            page.open(add_task_dialog)

        def save_task_item(e):
            if not task_title_input.value.strip():
                task_title_input.error_text = "أدخل نص المهمة"
                page.update()
                return
            try:
                target_cnt = max(
                    1, int(float(task_daily_target_input.value or 1))
                )
            except ValueError:
                task_daily_target_input.error_text = "أدخل رقماً صحيحاً"
                page.update()
                return

            has_sched = 1 if task_has_schedule_cb.value else 0
            sched_time = (
                task_sched_time_input.value.strip() if has_sched else ""
            )
            sched_date = (
                task_sched_date_input.value.strip() if has_sched else ""
            )
            is_prio = 1 if task_priority_switch.value else 0
            is_flex = 1 if task_flexible_cb.value else 0
            min_desc = task_min_desc_input.value.strip() if is_flex else ""
            std_val = (
                task_standard_dropdown.value if is_flex else "يومي"
            )

            with connect_db() as conn:
                if editing_task_id["id"] is None:
                    conn.execute(
                        """
                        INSERT INTO tasks (
                            title, link, period, category, daily_target,
                            has_schedule, scheduled_date, scheduled_time,
                            is_priority, flexible_habit, min_target_desc, habit_standard, note
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                        (
                            task_title_input.value.strip(),
                            task_link_input.value.strip(),
                            task_period_dropdown.value,
                            current_context["category"],
                            target_cnt,
                            has_sched,
                            sched_date,
                            sched_time,
                            is_prio,
                            is_flex,
                            min_desc,
                            std_val,
                            task_note_input.value.strip(),
                        ),
                    )
                    msg = "تم حفظ المهمة بنجاح!"
                else:
                    conn.execute(
                        """
                        UPDATE tasks SET
                            title = ?, link = ?, period = ?, daily_target = ?,
                            has_schedule = ?, scheduled_date = ?, scheduled_time = ?,
                            is_priority = ?, flexible_habit = ?, min_target_desc = ?,
                            habit_standard = ?, note = ?
                        WHERE id = ?
                    """,
                        (
                            task_title_input.value.strip(),
                            task_link_input.value.strip(),
                            task_period_dropdown.value,
                            target_cnt,
                            has_sched,
                            sched_date,
                            sched_time,
                            is_prio,
                            is_flex,
                            min_desc,
                            std_val,
                            task_note_input.value.strip(),
                            editing_task_id["id"],
                        ),
                    )
                    msg = "تم تحديث المهمة بنجاح!"

            page.close(add_task_dialog)
            refresh_all_task_views()
            page.open(ft.SnackBar(content=ft.Text(msg)))

        add_task_dialog = ft.AlertDialog(
            title=ft.Text("إضافة مهمة جديدة", color=ft.colors.BLUE_900),
            content=ft.Column(
                [
                    task_title_input,
                    ft.Row([task_link_input, paste_btn]),
                    task_period_dropdown,
                    task_daily_target_input,
                    task_priority_switch,
                    task_has_schedule_cb,
                    task_sched_date_input,
                    task_sched_time_input,
                    task_flexible_cb,
                    task_min_desc_input,
                    task_standard_dropdown,
                    task_note_input,
                ],
                tight=True,
                spacing=8,
                scroll=ft.ScrollMode.AUTO,
            ),
            actions=[
                ft.TextButton(
                    "إلغاء", on_click=lambda e: page.close(add_task_dialog)
                ),
                ft.ElevatedButton(
                    "حفظ",
                    on_click=save_task_item,
                    bgcolor=ft.colors.BLUE_700,
                    color=ft.colors.WHITE,
                ),
            ],
        )

        # --- شاشة المهام الخاصة بالمجال مع زر إضافة ثابت في الأسفل ---
        category_tasks_list = ft.Column(
            spacing=10, scroll=ft.ScrollMode.AUTO, expand=True
        )
        category_sheet_title = ft.Text(
            "المهام",
            size=17,
            weight=ft.FontWeight.BOLD,
            color=ft.colors.BLUE_900,
        )

        category_sheet = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                category_sheet_title,
                                ft.IconButton(
                                    icon=ft.icons.CLOSE,
                                    on_click=lambda e: page.close(
                                        category_sheet
                                    ),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Divider(height=4),
                        category_tasks_list,
                        ft.Container(
                            padding=ft.padding.only(top=6),
                            content=ft.ElevatedButton(
                                "إضافة مهمة جديدة (+)",
                                icon=ft.icons.ADD,
                                bgcolor=ft.colors.BLUE_700,
                                color=ft.colors.WHITE,
                                on_click=open_add_task_dialog,
                                width=float("inf"),
                            ),
                        ),
                    ],
                    expand=True,
                ),
                padding=16,
                height=540,
                bgcolor=ft.colors.WHITE,
                border_radius=ft.border_radius.only(
                    top_left=20, top_right=20
                ),
            ),
            dismissible=True,
        )

        def refresh_category_tasks_view():
            category_tasks_list.controls.clear()
            cat = current_context["category"]
            per = current_context["period"]
            today_str = datetime.date.today().isoformat()
            category_sheet_title.value = f"{cat} — {per}"

            with connect_db() as conn:
                if per == "يومية":
                    filtered = conn.execute(
                        """
                        SELECT * FROM tasks
                        WHERE category = ?
                          AND (
                              period = 'يومية'
                              OR (has_schedule = 1 AND scheduled_date = ?)
                          )
                        ORDER BY is_priority DESC, id ASC
                    """,
                        (cat, today_str),
                    ).fetchall()
                else:
                    filtered = conn.execute(
                        """
                        SELECT * FROM tasks
                        WHERE category = ? AND period = ?
                        ORDER BY is_priority DESC, id ASC
                    """,
                        (cat, per),
                    ).fetchall()

            if not filtered:
                category_tasks_list.controls.append(
                    ft.Container(
                        content=ft.Text(
                            "لا توجد مهام مسجلة في هذا القسم حالياً.",
                            color=ft.colors.GREY_600,
                        ),
                        padding=20,
                        alignment=ft.alignment.center,
                    )
                )
            else:
                for t in filtered:
                    t_dict = dict(t)
                    target = max(1, int(t_dict["daily_target"] or 1))
                    done_today = get_task_completed_today(t_dict["id"])
                    remaining = max(0, target - done_today)
                    progress_val = min(1.0, done_today / target)

                    schedule_badge = ""
                    if t_dict["has_schedule"]:
                        if per == "يومية" or (
                            t_dict["scheduled_date"] == today_str
                        ):
                            if t_dict["scheduled_time"]:
                                schedule_badge = (
                                    f"⏰ الساعة {t_dict['scheduled_time']}"
                                )
                        else:
                            schedule_badge = (
                                f"📅 {t_dict['scheduled_date']} {t_dict['scheduled_time']}".strip()
                            )

                    status_txt = (
                        f"منجز {done_today} — متبقي {remaining}"
                        if remaining > 0
                        else f"مكتمل ({done_today}/{target}) ✅"
                    )

                    action_buttons = [
                        ft.ElevatedButton(
                            "+1",
                            bgcolor=ft.colors.BLUE_700,
                            color=ft.colors.WHITE,
                            on_click=lambda e, tid=t_dict[
                                "id"
                            ]: increment_task_progress(tid, "FULL"),
                        )
                    ]
                    if t_dict["flexible_habit"]:
                        action_buttons.append(
                            ft.OutlinedButton(
                                "حد أدنى 🛡️",
                                on_click=lambda e, tid=t_dict[
                                    "id"
                                ]: increment_task_progress(tid, "MIN"),
                            )
                        )

                    sub_controls = [
                        ft.Text(
                            status_txt,
                            size=12,
                            weight=ft.FontWeight.BOLD,
                            color=ft.colors.GREEN_800
                            if remaining == 0
                            else ft.colors.BLUE_900,
                        ),
                        ft.ProgressBar(
                            value=progress_val,
                            color=ft.colors.GREEN_600
                            if remaining == 0
                            else ft.colors.BLUE_600,
                            bgcolor=ft.colors.BLUE_50,
                            height=6,
                        ),
                    ]
                    if schedule_badge:
                        sub_controls.append(
                            ft.Text(
                                schedule_badge,
                                size=11,
                                color=ft.colors.INDIGO_800,
                            )
                        )
                    if t_dict["flexible_habit"] and t_dict["min_target_desc"]:
                        sub_controls.append(
                            ft.Text(
                                f"الحد الأدنى ({t_dict['habit_standard']}): {t_dict['min_target_desc']}",
                                size=11,
                                color=ft.colors.TEAL_800,
                            )
                        )
                    if t_dict["note"]:
                        sub_controls.append(
                            ft.Text(
                                f"📝 {t_dict['note']}",
                                size=11,
                                color=ft.colors.GREY_700,
                            )
                        )

                    task_card = ft.Card(
                        color=ft.colors.WHITE,
                        elevation=2,
                        content=ft.Container(
                            padding=10,
                            content=ft.Column(
                                [
                                    ft.Row(
                                        [
                                            ft.IconButton(
                                                icon=ft.icons.STAR
                                                if t_dict["is_priority"]
                                                else ft.icons.STAR_BORDER,
                                                icon_color=ft.colors.AMBER_700
                                                if t_dict["is_priority"]
                                                else ft.colors.GREY_500,
                                                tooltip="تحديد كأولوية يومية",
                                                on_click=lambda e, tid=t_dict[
                                                    "id"
                                                ]: toggle_task_priority(tid),
                                            ),
                                            ft.Text(
                                                t_dict["title"],
                                                weight=ft.FontWeight.BOLD,
                                                size=14,
                                                color=ft.colors.BLUE_900,
                                                expand=True,
                                            ),
                                            ft.IconButton(
                                                icon=ft.icons.EDIT,
                                                icon_size=18,
                                                icon_color=ft.colors.BLUE_700,
                                                tooltip="تعديل المهمة",
                                                on_click=lambda e, item_copy=t_dict: open_edit_task_dialog(
                                                    item_copy
                                                ),
                                            ),
                                            *(
                                                [
                                                    ft.IconButton(
                                                        icon=ft.icons.LINK,
                                                        icon_color=ft.colors.BLUE_600,
                                                        on_click=lambda e, u=t_dict[
                                                            "link"
                                                        ]: page.launch_url(
                                                            u
                                                        ),
                                                    )
                                                ]
                                                if t_dict["link"]
                                                else []
                                            ),
                                        ],
                                        spacing=2,
                                    ),
                                    *sub_controls,
                                    ft.Row(
                                        action_buttons,
                                        alignment=ft.MainAxisAlignment.END,
                                        spacing=8,
                                    ),
                                ],
                                spacing=6,
                            ),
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
            menu_column = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO)
            today_str = datetime.date.today().isoformat()
            with connect_db() as conn:
                for cat_name, bg_col, text_col in categories:
                    if period_name == "يومية":
                        tasks_in_cat = conn.execute(
                            """
                            SELECT id, daily_target FROM tasks
                            WHERE category = ?
                              AND (period = 'يومية' OR (has_schedule = 1 AND scheduled_date = ?))
                        """,
                            (cat_name, today_str),
                        ).fetchall()
                    else:
                        tasks_in_cat = conn.execute(
                            "SELECT id, daily_target FROM tasks WHERE category = ? AND period = ?",
                            (cat_name, period_name),
                        ).fetchall()

                    total_t = len(tasks_in_cat)
                    done_t = sum(
                        1
                        for row in tasks_in_cat
                        if get_task_completed_today(row["id"])
                        >= max(1, int(row["daily_target"] or 1))
                    )

                    menu_column.controls.append(
                        ft.Container(
                            content=ft.Row(
                                [
                                    ft.Text(
                                        cat_name,
                                        size=15,
                                        weight=ft.FontWeight.BOLD,
                                        color=text_col,
                                    ),
                                    ft.Row(
                                        [
                                            ft.Text(
                                                f"{done_t}/{total_t}",
                                                size=12,
                                                weight=ft.FontWeight.BOLD,
                                                color=ft.colors.BLUE_800,
                                            ),
                                            ft.Icon(
                                                ft.icons.ARROW_FORWARD_IOS,
                                                size=15,
                                                color=text_col,
                                            ),
                                        ],
                                        spacing=6,
                                    ),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            ),
                            bgcolor=ft.colors.WHITE,
                            padding=15,
                            border_radius=10,
                            border=ft.border.all(1, ft.colors.BLUE_100),
                            ink=True,
                            on_click=lambda e, c=cat_name, p=period_name: open_category_sheet(
                                c, p
                            ),
                        )
                    )
            return ft.Container(content=menu_column, padding=12)

        # =================================================================
        # شاشة المصروفات الكاملة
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
                            ft.Row(
                                [
                                    ft.ElevatedButton(
                                        "قائمة الإنجاز",
                                        icon=ft.icons.CHECK_CIRCLE_OUTLINE,
                                        bgcolor=ft.colors.GREEN_700,
                                        color=ft.colors.WHITE,
                                        on_click=open_completion_popup,
                                    ),
                                    ft.IconButton(
                                        icon=ft.icons.NOTIFICATIONS_ACTIVE,
                                        tooltip="تذكير استحقاق الديون",
                                        icon_color=ft.colors.RED_700,
                                        on_click=lambda e: (
                                            refresh_due_debts_dialog(),
                                            page.open(debt_reminder_dialog),
                                        ),
                                    ),
                                ],
                                spacing=4,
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
                    priority_bar_col,
                ],
                spacing=6,
            ),
            bgcolor=ft.colors.WHITE,
            padding=10,
            border_radius=ft.border_radius.only(
                bottom_left=18, bottom_right=18
            ),
            border=ft.border.only(
                bottom=ft.BorderSide(2, ft.colors.BLUE_100)
            ),
        )

        active_tab_domain = {"domain": "TASKS"}

        def on_tab_change(e):
            idx = e.control.selected_index
            active_tab_domain["domain"] = "FINANCE" if idx == 3 else "TASKS"
            period_map = {0: "يومية", 1: "أسبوعية", 2: "شهرية"}
            if idx in period_map:
                current_context["period"] = period_map[idx]
                tabs.tabs[idx].content = build_vertical_menu(period_map[idx])
                page.update()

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

        refresh_priority_bar()
        page.add(motivation_header, tabs, bottom_reports_bar)

        if get_due_debts_rows():
            refresh_due_debts_dialog()
            page.open(debt_reminder_dialog)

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


import logging
import sqlite3
from datetime import datetime

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# =====================================
# 1. SOZLAMALAR
# =====================================

TOKEN = "9214560477:AAGRPjqpaUXxeQ4DzZV3GuXyfbb2TuQiGzI"
ADMIN_ID = 5699975660
DB_NAME = "zeroxy_pro.db"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)


# =====================================
# 2. BAZA
# =====================================

def db():
    return sqlite3.connect(DB_NAME)


def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS movies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            kind TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS episodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            movie_id INTEGER NOT NULL,
            season INTEGER NOT NULL,
            episode INTEGER NOT NULL,
            file_id TEXT NOT NULL,
            UNIQUE(movie_id, season, episode)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            created_at TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    # YANGI: Sevimlilar jadvali
    cur.execute("""
        CREATE TABLE IF NOT EXISTS favorites (
            user_id INTEGER NOT NULL,
            movie_id INTEGER NOT NULL,
            PRIMARY KEY(user_id, movie_id)
        )
    """)

    # YANGI: Kino va seriallarga obunalar
    cur.execute("""
        CREATE TABLE IF NOT EXISTS movie_subscriptions (
            user_id INTEGER NOT NULL,
            movie_id INTEGER NOT NULL,
            PRIMARY KEY(user_id, movie_id)
        )
    """)

    columns = [
        row[1] for row in cur.execute(
            "PRAGMA table_info(users)"
        ).fetchall()
    ]

    if "created_at" not in columns:
        cur.execute(
            "ALTER TABLE users ADD COLUMN created_at TEXT"
        )

    cur.execute("""
        UPDATE users
        SET created_at=CURRENT_TIMESTAMP
        WHERE created_at IS NULL
    """)

    con.commit()
    con.close()


def get_setting(key):
    con = db()
    cur = con.cursor()
    cur.execute(
        "SELECT value FROM settings WHERE key=?",
        (key,)
    )
    row = cur.fetchone()
    con.close()
    return row[0] if row else ""


def set_setting(key, value):
    con = db()
    cur = con.cursor()
    cur.execute("""
        INSERT INTO settings(key,value)
        VALUES(?,?)
        ON CONFLICT(key)
        DO UPDATE SET value=excluded.value
    """, (key, value))
    con.commit()
    con.close()


def is_admin(user_id):
    return user_id == ADMIN_ID


def get_movie(movie_id):
    con = db()
    cur = con.cursor()
    cur.execute(
        "SELECT id,code,title,kind FROM movies WHERE id=?",
        (movie_id,)
    )
    row = cur.fetchone()
    con.close()
    return row


def save_user(user_id):
    con = db()
    cur = con.cursor()
    cur.execute("""
        INSERT OR IGNORE INTO users(user_id,created_at)
        VALUES(?,?)
    """, (user_id, datetime.now().isoformat(timespec="seconds")))
    con.commit()
    con.close()


# =====================================
# 2.1 YANGI: SEVIMLILAR VA OBUNALAR
# =====================================

def is_favorite(user_id, movie_id):
    con = db()
    cur = con.cursor()
    cur.execute("""
        SELECT 1 FROM favorites
        WHERE user_id=? AND movie_id=?
    """, (user_id, movie_id))
    result = cur.fetchone() is not None
    con.close()
    return result


def is_following(user_id, movie_id):
    con = db()
    cur = con.cursor()
    cur.execute("""
        SELECT 1 FROM movie_subscriptions
        WHERE user_id=? AND movie_id=?
    """, (user_id, movie_id))
    result = cur.fetchone() is not None
    con.close()
    return result


def movie_action_buttons(user_id, movie_id, season, episode):
    favorite_text = (
        "⭐ Saqlandi" if is_favorite(user_id, movie_id)
        else "⭐ Saqlash"
    )

    follow_text = (
        "🔕 Obunani bekor qilish"
        if is_following(user_id, movie_id)
        else "🔔 Yangi qismi chiqsa xabar ber"
    )

    return [
        [
            InlineKeyboardButton(
                favorite_text,
                callback_data=f"fav:{movie_id}:{season}:{episode}"
            )
        ],
        [
            InlineKeyboardButton(
                follow_text,
                callback_data=f"follow:{movie_id}:{season}:{episode}"
            )
        ]
    ]


async def show_favorites(message, user_id):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT movies.id, movies.title, movies.kind
        FROM favorites
        JOIN movies ON movies.id=favorites.movie_id
        WHERE favorites.user_id=?
        ORDER BY movies.title
    """, (user_id,))

    rows = cur.fetchall()
    con.close()

    if not rows:
        await message.reply_text(
            "⭐ Sevimlilar ro'yxatingiz hozircha bo'sh."
        )
        return

    buttons = []

    for movie_id, title, kind in rows:
        icon = "📺" if kind == "series" else "🎬"
        buttons.append([
            InlineKeyboardButton(
                f"{icon} {title}",
                callback_data=f"m:{movie_id}"
            )
        ])

    await message.reply_text(
        "⭐ SEVIMLI KINOLARINGIZ:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def show_subscriptions(message, user_id):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT movies.id, movies.title, movies.kind
        FROM movie_subscriptions
        JOIN movies ON movies.id=movie_subscriptions.movie_id
        WHERE movie_subscriptions.user_id=?
        ORDER BY movies.title
    """, (user_id,))

    rows = cur.fetchall()
    con.close()

    if not rows:
        await message.reply_text(
            "🔔 Siz hali hech qaysi kino yoki serialga obuna bo'lmagansiz."
        )
        return

    buttons = []

    for movie_id, title, kind in rows:
        icon = "📺" if kind == "series" else "🎬"
        buttons.append([
            InlineKeyboardButton(
                f"{icon} {title}",
                callback_data=f"m:{movie_id}"
            )
        ])

    await message.reply_text(
        "🔔 SIZ OBUNA BO'LGAN KINOLAR:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def notify_subscribers(context, movie_id, season, episode):
    movie = get_movie(movie_id)

    if not movie:
        return

    title = movie[2]

    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT user_id
        FROM movie_subscriptions
        WHERE movie_id=?
    """, (movie_id,))

    users = [row[0] for row in cur.fetchall()]
    con.close()

    for user_id in users:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=(
                    f"🔔 YANGI QISM QO'SHILDI!\n\n"
                    f"📺 Serial: {title}\n"
                    f"🎞 Fasl: {season}\n"
                    f"🎬 Qism: {episode}\n\n"
                    f"Botga kirib tomosha qilishingiz mumkin."
                )
            )
        except Exception:
            logging.exception(
                "Obunachiga xabar yuborilmadi: %s", user_id
            )


# =====================================
# 3. ASOSIY MENU
# =====================================

def main_menu_keyboard():
    return ReplyKeyboardMarkup(
        [
            [
                KeyboardButton("⭐ Sevimlilar"),
                KeyboardButton("🔔 Obunalarim")
            ],
            [
                KeyboardButton("ℹ️ Yordam")
            ]
        ],
        resize_keyboard=True
    )


# =====================================
# 4. ADMIN PANEL
# =====================================

def admin_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "🎬 Kino qo'shish", callback_data="admin_add"
        )],
        [InlineKeyboardButton(
            "📋 Kinolar ro'yxati", callback_data="admin_movies"
        )],
        [InlineKeyboardButton(
            "🗑 Kino o'chirish", callback_data="admin_delete"
        )],
        [InlineKeyboardButton(
            "📊 Statistika", callback_data="admin_stats"
        )],
        [InlineKeyboardButton(
            "✏️ Kino tahrirlash", callback_data="admin_edit"
        )],
        [InlineKeyboardButton(
            "📢 Xabar tarqatish", callback_data="admin_broadcast"
        )],
        [InlineKeyboardButton(
            "🔒 Majburiy obuna", callback_data="admin_sub"
        )]
    ])


def cancel_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton("❌ Bekor qilish")]],
        resize_keyboard=True
    )


async def show_admin_panel(message):
    await message.reply_text(
        "⚙️ Admin Panelga Xush Kelibsiz!",
        reply_markup=admin_keyboard()
    )


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("Siz admin emassiz.")
        return

    context.user_data.clear()
    await show_admin_panel(update.message)


# =====================================
# 5. MAJBURIY OBUNA
# =====================================

async def subscribed(user_id, context):
    channel = get_setting("channel")

    if not channel:
        return True

    try:
        member = await context.bot.get_chat_member(
            channel, user_id
        )
        return member.status in (
            "member", "administrator", "creator"
        )
    except Exception:
        logging.exception("Obunani tekshirishda xato")
        return False


async def check_sub(update, context):
    user_id = update.effective_user.id

    if is_admin(user_id):
        return True

    if await subscribed(user_id, context):
        return True

    join_url = get_setting("join_url")
    buttons = []

    if join_url:
        buttons.append([
            InlineKeyboardButton(
                "📢 Kanalga obuna bo'lish",
                url=join_url
            )
        ])

    buttons.append([
        InlineKeyboardButton(
            "✅ Obunani tekshirish",
            callback_data="check_sub"
        )
    ])

    await update.effective_message.reply_text(
        "🔒 Botdan foydalanish uchun kanalimizga obuna bo'ling.",
        reply_markup=InlineKeyboardMarkup(buttons)
    )
    return False


# =====================================
# 6. START
# =====================================

async def start(update, context):
    save_user(update.effective_user.id)

    if not await check_sub(update, context):
        return

    context.user_data.clear()

    await update.message.reply_text(
        "🎬 Assalomu alaykum!\n\n"
        "Kino kodi yoki nomini yuboring.\n"
        "Kerakli filmingizni topib beramiz.",
        reply_markup=main_menu_keyboard()
    )


# =====================================
# 7. KINO QO'SHISH
# =====================================

async def begin_add(query, context):
    context.user_data.clear()
    context.user_data["admin_step"] = "title"

    await query.message.reply_text(
        "🎬 Kino yoki serial nomini yuboring:",
        reply_markup=cancel_keyboard()
    )


# =====================================
# 8. KINO TAHRIRLASH
# =====================================

async def show_edit_list(query):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT id,title,code FROM movies
        WHERE kind='series'
        ORDER BY id DESC
    """)

    rows = cur.fetchall()
    con.close()

    if not rows:
        await query.message.reply_text(
            "Hozircha tahrirlash uchun serial mavjud emas."
        )
        return

    buttons = []

    for movie_id, title, code in rows:
        buttons.append([
            InlineKeyboardButton(
                f"📺 {title} | {code}",
                callback_data=f"edit_select:{movie_id}"
            )
        ])

    await query.message.reply_text(
        "✏️ Davom ettirmoqchi bo'lgan serialni tanlang:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def begin_edit_episode(query, context, movie_id):
    movie = get_movie(movie_id)

    if not movie or movie[3] != "series":
        await query.message.reply_text("Serial topilmadi.")
        return

    context.user_data.clear()
    context.user_data["edit_movie_id"] = movie_id
    context.user_data["admin_step"] = "edit_season"

    con = db()
    cur = con.cursor()
    cur.execute("""
        SELECT season, MAX(episode)
        FROM episodes
        WHERE movie_id=?
        GROUP BY season
        ORDER BY season DESC
    """, (movie_id,))
    rows = cur.fetchall()
    con.close()

    info = "\n".join(
        f"• {season}-fasl: {last_episode}-qismgacha"
        for season, last_episode in rows
    )

    await query.message.reply_text(
        f"📺 Serial: {movie[2]}\n\n"
        f"Mavjud qismlar:\n{info or 'Hali qism yo‘q'}\n\n"
        "Yangi qismning fasl raqamini yuboring:",
        reply_markup=cancel_keyboard()
    )


# =====================================
# 9. MATNLARNI QABUL QILISH
# =====================================

async def process_admin_text(update, context):
    if not is_admin(update.effective_user.id):
        return False

    step = context.user_data.get("admin_step")

    if not step:
        return False

    text = update.message.text.strip()

    if text == "❌ Bekor qilish":
        context.user_data.clear()
        await update.message.reply_text(
            "❌ Amal bekor qilindi.",
            reply_markup=ReplyKeyboardRemove()
        )
        await show_admin_panel(update.message)
        return True

    if step == "title":
        context.user_data["title"] = text
        context.user_data["admin_step"] = "kind"

        await update.message.reply_text(
            "Kino turini tanlang:",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    "🎬 Oddiy film", callback_data="kind_movie"
                )],
                [InlineKeyboardButton(
                    "📺 Serial", callback_data="kind_series"
                )]
            ])
        )
        return True

    if step == "code":
        con = db()
        cur = con.cursor()
        cur.execute(
            "SELECT id FROM movies WHERE code=?", (text,)
        )
        exists = cur.fetchone()
        con.close()

        if exists:
            await update.message.reply_text(
                "❌ Bu kod band. Boshqa kod yuboring."
            )
            return True

        context.user_data["code"] = text

        if context.user_data["kind"] == "movie":
            context.user_data["admin_step"] = "video"

            await update.message.reply_text(
                "🎥 Endi film videosini yuboring:"
            )
        else:
            con = db()
            cur = con.cursor()
            cur.execute("""
                INSERT INTO movies(code,title,kind)
                VALUES(?,?,?)
            """, (
                text,
                context.user_data["title"],
                "series"
            ))
            context.user_data["movie_id"] = cur.lastrowid
            con.commit()
            con.close()

            context.user_data["admin_step"] = "season"

            await update.message.reply_text(
                "📺 Serialning fasl raqamini yuboring:"
            )

        return True

    if step in ("season", "edit_season"):
        if not text.isdigit() or int(text) < 1:
            await update.message.reply_text(
                "❌ Fasl raqamini to'g'ri kiriting."
            )
            return True

        context.user_data["season"] = int(text)
        context.user_data["admin_step"] = (
            "episode" if step == "season" else "edit_episode"
        )

        await update.message.reply_text(
            "Qism raqamini yuboring:"
        )
        return True

    if step in ("episode", "edit_episode"):
        if not text.isdigit() or int(text) < 1:
            await update.message.reply_text(
                "❌ Qism raqamini to'g'ri kiriting."
            )
            return True

        context.user_data["episode"] = int(text)
        context.user_data["admin_step"] = (
            "video" if step == "episode" else "edit_video"
        )

        await update.message.reply_text(
            "🎥 Shu qismning videosini yuboring:"
        )
        return True

    if step == "delete":
        con = db()
        cur = con.cursor()

        cur.execute(
            "SELECT id FROM movies WHERE code=?", (text,)
        )
        row = cur.fetchone()

        if row:
            movie_id = row[0]
            cur.execute(
                "DELETE FROM episodes WHERE movie_id=?",
                (movie_id,)
            )
            cur.execute(
                "DELETE FROM favorites WHERE movie_id=?",
                (movie_id,)
            )
            cur.execute(
                "DELETE FROM movie_subscriptions WHERE movie_id=?",
                (movie_id,)
            )
            cur.execute(
                "DELETE FROM movies WHERE id=?", (movie_id,)
            )
            con.commit()
            result = "✅ Kino yoki serial o'chirildi."
        else:
            result = "❌ Bunday kodli kino topilmadi."

        con.close()
        context.user_data.clear()

        await update.message.reply_text(
            result, reply_markup=ReplyKeyboardRemove()
        )
        await show_admin_panel(update.message)
        return True

    if step == "broadcast_text":
        context.user_data.clear()

        con = db()
        cur = con.cursor()
        cur.execute("SELECT user_id FROM users")
        users = [row[0] for row in cur.fetchall()]
        con.close()

        await update.message.reply_text(
            f"📢 Xabar {len(users)} ta foydalanuvchiga yuborilmoqda..."
        )

        sent = 0
        failed = 0

        for user_id in users:
            try:
                await context.bot.send_message(
                    chat_id=user_id,
                    text=text
                )
                sent += 1
            except Exception:
                failed += 1

        await update.message.reply_text(
            "📢 XABAR TARQATISH YAKUNLANDI\n\n"
            f"✅ Yuborildi: {sent}\n"
            f"❌ Yuborilmadi: {failed}"
        )
        await show_admin_panel(update.message)
        return True

    if step == "set_channel":
        if not text:
            await update.message.reply_text(
                "Kanal username yoki ID sini yuboring."
            )
            return True

        context.user_data["new_channel"] = text
        context.user_data["admin_step"] = "set_join_url"

        await update.message.reply_text(
            "🔗 Endi kanalning taklif havolasini yuboring:"
        )
        return True

    if step == "set_join_url":
        channel = context.user_data["new_channel"]

        if not text.startswith("https://"):
            await update.message.reply_text(
                "❌ To'g'ri https:// havolasini yuboring."
            )
            return True

        set_setting("channel", channel)
        set_setting("join_url", text)

        context.user_data.clear()

        await update.message.reply_text(
            "✅ Majburiy obuna sozlamalari saqlandi.\n\n"
            "Bot kanalga admin qilib qo'yilganini tekshiring.",
            reply_markup=ReplyKeyboardRemove()
        )
        await show_admin_panel(update.message)
        return True

    return False


# =====================================
# 10. VIDEO QABUL QILISH
# =====================================

async def receive_video(update, context):
    if not is_admin(update.effective_user.id):
        return

    step = context.user_data.get("admin_step")

    if step not in ("video", "edit_video"):
        return

    if not update.message.video:
        return

    file_id = update.message.video.file_id
    con = db()
    cur = con.cursor()

    try:
        if step == "video":
            kind = context.user_data["kind"]

            if kind == "movie":
                cur.execute("""
                    INSERT INTO movies(code,title,kind)
                    VALUES(?,?,?)
                """, (
                    context.user_data["code"],
                    context.user_data["title"],
                    "movie"
                ))

                movie_id = cur.lastrowid

                cur.execute("""
                    INSERT INTO episodes
                    (movie_id,season,episode,file_id)
                    VALUES(?,?,?,?)
                """, (movie_id, 0, 0, file_id))

                con.commit()
                con.close()

                context.user_data.clear()

                await update.message.reply_text(
                    "✅ Film muvaffaqiyatli qo'shildi!",
                    reply_markup=ReplyKeyboardRemove()
                )
                await show_admin_panel(update.message)
                return

            movie_id = context.user_data["movie_id"]

        else:
            movie_id = context.user_data["edit_movie_id"]

        season = context.user_data["season"]
        episode = context.user_data["episode"]

        cur.execute("""
            INSERT INTO episodes
            (movie_id,season,episode,file_id)
            VALUES(?,?,?,?)
        """, (
            movie_id,
            season,
            episode,
            file_id
        ))

        con.commit()
        con.close()

        # YANGI: Serial obunachilariga xabar yuborish
        await notify_subscribers(
            context, movie_id, season, episode
        )

        context.user_data["admin_step"] = (
            "again" if step == "video" else "edit_again"
        )

        await update.message.reply_text(
            "✅ Serial qismi muvaffaqiyatli saqlandi!",
            reply_markup=ReplyKeyboardRemove()
        )

        if step == "edit_video":
            more_data = "edit_more"
            finish_data = "edit_finish"
        else:
            more_data = "add_more"
            finish_data = "add_finish"

        await update.message.reply_text(
            "Yana qism qo'shasizmi?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    "➕ Yana qism qo'shish",
                    callback_data=more_data
                )],
                [InlineKeyboardButton(
                    "✅ Yakunlash",
                    callback_data=finish_data
                )]
            ])
        )

    except sqlite3.IntegrityError:
        con.close()
        await update.message.reply_text(
            "❌ Bu fasl va qism raqami avval qo'shilgan. "
            "Boshqa qism raqamini tanlang."
        )


# =====================================
# 11. KINOLAR RO'YXATI
# =====================================

async def show_movie_list(query):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT code,title,kind
        FROM movies
        ORDER BY id DESC
    """)

    rows = cur.fetchall()
    con.close()

    if not rows:
        await query.message.reply_text("Kinolar ro'yxati bo'sh.")
        return

    lines = ["📋 KINOLAR RO'YXATI\n"]

    for index, (code, title, kind) in enumerate(rows, 1):
        icon = "📺" if kind == "series" else "🎬"
        lines.append(
            f"{index}. {icon} {title}\n🔢 Kod: {code}\n"
        )

    result = "\n".join(lines)

    for i in range(0, len(result), 3500):
        await query.message.reply_text(result[i:i + 3500])


# =====================================
# 12. STATISTIKA
# =====================================

async def show_stats(query):
    con = db()
    cur = con.cursor()

    cur.execute("SELECT COUNT(*) FROM movies")
    movies = cur.fetchone()[0]

    cur.execute(
        "SELECT COUNT(*) FROM movies WHERE kind='movie'"
    )
    films = cur.fetchone()[0]

    cur.execute(
        "SELECT COUNT(*) FROM movies WHERE kind='series'"
    )
    series = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM episodes")
    videos = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM users")
    users = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*) FROM users
        WHERE date(created_at)=date('now','localtime')
    """)
    today = cur.fetchone()[0]

    con.close()

    await query.message.reply_text(
        "📊 Z E R O X Y  S T A T I S T I K A\n\n"
        f"🎬 Jami kino va seriallar: {movies}\n"
        f"🎞 Oddiy filmlar: {films}\n"
        f"📺 Seriallar: {series}\n"
        f"🎥 Videolar va qismlar: {videos}\n"
        f"👥 Jami foydalanuvchilar: {users}\n"
        f"🆕 Bugun qo'shilganlar: {today}"
    )


# =====================================
# 13. KINO QIDIRISH
# =====================================

async def search_movie(update, context):
    if not await check_sub(update, context):
        return

    text = update.message.text.strip()

    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT id,title,code,kind
        FROM movies
        WHERE code=? OR title LIKE ?
        ORDER BY title
        LIMIT 20
    """, (text, "%" + text + "%"))

    rows = cur.fetchall()
    con.close()

    if not rows:
        await update.message.reply_text(
            "❌ Kino topilmadi. Boshqa nom yoki kod kiriting."
        )
        return

    buttons = []

    for movie_id, title, code, kind in rows:
        icon = "📺" if kind == "series" else "🎬"
        buttons.append([
            InlineKeyboardButton(
                f"{icon} {title}",
                callback_data=f"m:{movie_id}"
            )
        ])

    await update.message.reply_text(
        "🔎 Topilgan kinolar:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


# =====================================
# 14. SERIAL FASLLARI
# =====================================

async def show_seasons(query, movie_id):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT DISTINCT season FROM episodes
        WHERE movie_id=?
        ORDER BY season
    """, (movie_id,))

    seasons = cur.fetchall()
    con.close()

    if not seasons:
        await query.message.reply_text(
            "Bu serialda hali qismlar mavjud emas."
        )
        return

    buttons = []

    for (season,) in seasons:
        buttons.append([
            InlineKeyboardButton(
                f"{season}-fasl",
                callback_data=f"s:{movie_id}:{season}"
            )
        ])

    await query.message.reply_text(
        "📺 Faslni tanlang:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def show_episodes(query, movie_id, season):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT episode FROM episodes
        WHERE movie_id=? AND season=?
        ORDER BY episode
    """, (movie_id, season))

    episodes = cur.fetchall()
    con.close()

    buttons = []

    for (episode,) in episodes:
        buttons.append([
            InlineKeyboardButton(
                f"{episode}-qism",
                callback_data=f"e:{movie_id}:{season}:{episode}"
            )
        ])

    buttons.append([
        InlineKeyboardButton(
            "↩️ Fasllarga",
            callback_data=f"m:{movie_id}"
        )
    ])

    await query.message.reply_text(
        f"{season}-fasl. Qismni tanlang:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


# =====================================
# 15. VIDEO YUBORISH
# =====================================

async def send_episode(query, context, movie_id, season, episode):
    movie = get_movie(movie_id)

    if not movie:
        await query.message.reply_text("Kino topilmadi.")
        return

    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT file_id FROM episodes
        WHERE movie_id=? AND season=? AND episode=?
    """, (movie_id, season, episode))

    row = cur.fetchone()

    cur.execute("""
        SELECT episode FROM episodes
        WHERE movie_id=? AND season=? AND episode>?
        ORDER BY episode LIMIT 1
    """, (movie_id, season, episode))

    next_row = cur.fetchone()
    con.close()

    if not row:
        await query.message.reply_text("Video topilmadi.")
        return

    title = movie[2]

    if movie[3] == "movie":
        caption = f"🎬 {title}"
        buttons = []
    else:
        caption = f"🎬 {title}\n{season}-fasl {episode}-qism"

        buttons = []

        if next_row:
            buttons.append([
                InlineKeyboardButton(
                    "⏭ Keyingi qism",
                    callback_data=f"n:{movie_id}:{season}:{next_row[0]}"
                )
            ])

        buttons.append([
            InlineKeyboardButton(
                "↩️ Fasllarga",
                callback_data=f"m:{movie_id}"
            )
        ])

    # YANGI: Sevimlilar va obuna tugmalari
    buttons.extend(
        movie_action_buttons(
            query.from_user.id, movie_id, season, episode
        )
    )

    keyboard = InlineKeyboardMarkup(buttons)

    await context.bot.send_video(
        chat_id=query.message.chat_id,
        video=row[0],
        caption=caption,
        reply_markup=keyboard
    )


# =====================================
# 16. CALLBACK TUGMALAR
# =====================================

async def callbacks(update, context):
    query = update.callback_query
    await query.answer()

    data = query.data
    user_id = query.from_user.id

    # Obuna tekshirish
    if data == "check_sub":
        if await subscribed(user_id, context):
            await query.message.reply_text(
                "✅ Obuna tasdiqlandi. Kino nomi yoki kodini yuboring."
            )
        else:
            await query.message.reply_text(
                "❌ Hali kanalga obuna bo'lmagansiz."
            )
        return

    # YANGI: Sevimlilarga qo'shish yoki olib tashlash
    if data.startswith("fav:"):
        _, movie_id, season, episode = data.split(":")
        movie_id = int(movie_id)

        if not get_movie(movie_id):
            await query.answer("Kino topilmadi.", show_alert=True)
            return

        if is_favorite(user_id, movie_id):
            con = db()
            cur = con.cursor()
            cur.execute("""
                DELETE FROM favorites
                WHERE user_id=? AND movie_id=?
            """, (user_id, movie_id))
            con.commit()
            con.close()
            await query.answer("Sevimlilardan olib tashlandi.")
        else:
            con = db()
            cur = con.cursor()
            cur.execute("""
                INSERT OR IGNORE INTO favorites(user_id,movie_id)
                VALUES(?,?)
            """, (user_id, movie_id))
            con.commit()
            con.close()
            await query.answer("Sevimlilarga saqlandi!")

        # Video ostidagi tugmalarni yangilash
        movie = get_movie(movie_id)
        buttons = []

        if movie and movie[3] == "series":
            con = db()
            cur = con.cursor()
            cur.execute("""
                SELECT episode FROM episodes
                WHERE movie_id=? AND season=? AND episode>?
                ORDER BY episode LIMIT 1
            """, (movie_id, int(season), int(episode)))
            next_row = cur.fetchone()
            con.close()

            if next_row:
                buttons.append([
                    InlineKeyboardButton(
                        "⏭ Keyingi qism",
                        callback_data=(
                            f"n:{movie_id}:{season}:{next_row[0]}"
                        )
                    )
                ])

            buttons.append([
                InlineKeyboardButton(
                    "↩️ Fasllarga",
                    callback_data=f"m:{movie_id}"
                )
            ])

        buttons.extend(
            movie_action_buttons(
                user_id, movie_id, int(season), int(episode)
            )
        )

        await query.edit_message_reply_markup(
            reply_markup=InlineKeyboardMarkup(buttons)
        )
        return

    # YANGI: Serial yoki kinoga obuna bo'lish
    if data.startswith("follow:"):
        _, movie_id, season, episode = data.split(":")
        movie_id = int(movie_id)

        movie = get_movie(movie_id)

        if not movie:
            await query.answer("Kino topilmadi.", show_alert=True)
            return

        if is_following(user_id, movie_id):
            con = db()
            cur = con.cursor()
            cur.execute("""
                DELETE FROM movie_subscriptions
                WHERE user_id=? AND movie_id=?
            """, (user_id, movie_id))
            con.commit()
            con.close()
            await query.answer("Obuna bekor qilindi.")
        else:
            con = db()
            cur = con.cursor()
            cur.execute("""
                INSERT OR IGNORE INTO movie_subscriptions
                (user_id,movie_id)
                VALUES(?,?)
            """, (user_id, movie_id))
            con.commit()
            con.close()
            await query.answer("Obuna muvaffaqiyatli yoqildi!")

        buttons = []

        if movie[3] == "series":
            con = db()
            cur = con.cursor()
            cur.execute("""
                SELECT episode FROM episodes
                WHERE movie_id=? AND season=? AND episode>?
                ORDER BY episode LIMIT 1
            """, (movie_id, int(season), int(episode)))
            next_row = cur.fetchone()
            con.close()

            if next_row:
                buttons.append([
                    InlineKeyboardButton(
                        "⏭ Keyingi qism",
                        callback_data=(
                            f"n:{movie_id}:{season}:{next_row[0]}"
                        )
                    )
                ])

            buttons.append([
                InlineKeyboardButton(
                    "↩️ Fasllarga",
                    callback_data=f"m:{movie_id}"
                )
            ])

        buttons.extend(
            movie_action_buttons(
                user_id, movie_id, int(season), int(episode)
            )
        )

        await query.edit_message_reply_markup(
            reply_markup=InlineKeyboardMarkup(buttons)
        )
        return

    # Admin uchun himoya
    if data.startswith((
        "admin_", "kind_", "add_", "edit_", "sub_"
    )):
        if not is_admin(user_id):
            return

    # Admin menyulari
    if data == "admin_add":
        await begin_add(query, context)
        return

    if data == "admin_movies":
        await show_movie_list(query)
        return

    if data == "admin_delete":
        context.user_data.clear()
        context.user_data["admin_step"] = "delete"

        await query.message.reply_text(
            "🗑 O'chiriladigan kino kodini yuboring:",
            reply_markup=cancel_keyboard()
        )
        return

    if data == "admin_stats":
        await show_stats(query)
        return

    if data == "admin_edit":
        context.user_data.clear()
        await show_edit_list(query)
        return

    if data == "admin_broadcast":
        context.user_data.clear()
        context.user_data["admin_step"] = "broadcast_text"

        await query.message.reply_text(
            "📢 Barcha foydalanuvchilarga yuboriladigan "
            "matnli xabarni yuboring:",
            reply_markup=cancel_keyboard()
        )
        return

    if data == "admin_sub":
        channel = get_setting("channel")
        join_url = get_setting("join_url")

        await query.message.reply_text(
            "🔒 MAJBURIY OBUNA SOZLAMALARI\n\n"
            f"📢 Kanal: {channel or 'Sozlanmagan'}\n"
            f"🔗 Havola: {join_url or 'Sozlanmagan'}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    "✏️ Kanalni sozlash",
                    callback_data="sub_set"
                )],
                [InlineKeyboardButton(
                    "❌ Majburiy obunani o'chirish",
                    callback_data="sub_off"
                )],
                [InlineKeyboardButton(
                    "↩️ Admin panel",
                    callback_data="admin_back"
                )]
            ])
        )
        return

    if data == "sub_set":
        context.user_data.clear()
        context.user_data["admin_step"] = "set_channel"

        await query.message.reply_text(
            "Kanal username yoki ID sini yuboring.\n"
            "Masalan: @zeroxy_channel",
            reply_markup=cancel_keyboard()
        )
        return

    if data == "sub_off":
        set_setting("channel", "")
        set_setting("join_url", "")

        await query.message.reply_text(
            "✅ Majburiy obuna o'chirildi."
        )
        await show_admin_panel(query.message)
        return

    if data == "admin_back":
        await show_admin_panel(query.message)
        return

    # Film turini tanlash
    if data == "kind_movie":
        context.user_data["kind"] = "movie"
        context.user_data["admin_step"] = "code"

        await query.message.reply_text(
            "Kino uchun takrorlanmaydigan kod yuboring:"
        )
        return

    if data == "kind_series":
        context.user_data["kind"] = "series"
        context.user_data["admin_step"] = "code"

        await query.message.reply_text(
            "Serial uchun takrorlanmaydigan kod yuboring:"
        )
        return

    # Yangi serialga qism qo'shish
    if data == "add_more":
        context.user_data["admin_step"] = "season"

        await query.message.reply_text(
            "Keyingi qismning fasl raqamini yuboring:"
        )
        return

    if data == "add_finish":
        context.user_data.clear()
        await query.message.reply_text(
            "✅ Serial qo'shish yakunlandi."
        )
        await show_admin_panel(query.message)
        return

    # Mavjud serialni davom ettirish
    if data == "edit_more":
        context.user_data["admin_step"] = "edit_season"

        await query.message.reply_text(
            "Keyingi qismning fasl raqamini yuboring:"
        )
        return

    if data == "edit_finish":
        context.user_data.clear()

        await query.message.reply_text(
            "✅ Serialga yangi qismlar qo'shish yakunlandi."
        )
        await show_admin_panel(query.message)
        return

    # Kino tanlash
    if data.startswith("m:"):
        movie_id = int(data.split(":")[1])
        movie = get_movie(movie_id)

        if not movie:
            await query.message.reply_text("Kino topilmadi.")
            return

        if movie[3] == "movie":
            await send_episode(query, context, movie_id, 0, 0)
        else:
            await show_seasons(query, movie_id)
        return

    # Fasl tanlash
    if data.startswith("s:"):
        _, movie_id, season = data.split(":")
        await show_episodes(
            query, int(movie_id), int(season)
        )
        return

    # Qism tanlash
    if data.startswith("e:"):
        _, movie_id, season, episode = data.split(":")
        await send_episode(
            query, context,
            int(movie_id), int(season), int(episode)
        )
        return

    # Keyingi qism
    if data.startswith("n:"):
        _, movie_id, season, episode = data.split(":")
        await send_episode(
            query, context,
            int(movie_id), int(season), int(episode)
        )
        return

    # Serialni tahrirlash ro'yxatidan tanlash
    if data.startswith("edit_select:"):
        movie_id = int(data.split(":")[1])
        await begin_edit_episode(query, context, movie_id)
        return


# =====================================
# 17. MATN HANDLER
# =====================================

async def text_handler(update, context):
    if await process_admin_text(update, context):
        return

    text = update.message.text.strip()

    # Sevimlilar
    if text == "⭐ Sevimlilar":
        await show_favorites(
            update.message, update.effective_user.id
        )
        return

    # Obunalarim
    if text == "🔔 Obunalarim":
        await show_subscriptions(
            update.message, update.effective_user.id
        )
        return

    # Yordam
    if text == "ℹ️ Yordam":
        await update.message.reply_text(
            "ℹ️ Z E R O X Y  M O V I E  B O T\n\n"
            "🎬 Kino topish uchun kino nomi yoki kodini yuboring.\n"
            "📺 Serialni tanlab, kerakli fasl va qismni oching.\n"
            "⭐ Sevimlilarga saqlash uchun video ostidagi tugmani bosing.\n"
            "🔔 Yangi qism haqida xabar olish uchun obuna bo'ling.\n"
            "❓ Muammo bo'lsa, bot administratoriga murojaat qiling."
        )
        return

    await search_movie(update, context)


# =====================================
# 18. BOTNI ISHGA TUSHIRISH
# =====================================

def main():
    init_db()

    if TOKEN == "YANGI_BOT_TOKENINGIZNI_BU_YERGA":
        print("Avval yangi BOT TOKENINGIZNI kiriting!")
        return

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))

    app.add_handler(CallbackQueryHandler(callbacks))

    app.add_handler(
        MessageHandler(filters.VIDEO, receive_video)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_handler
        )
    )

    print("Zeroxy Movie Bot 2.0 ishga tushdi!")
    app.run_polling()


if __name__ == "__main__":
    main()

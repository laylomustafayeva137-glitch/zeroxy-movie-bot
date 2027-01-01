
import os
import logging
import sqlite3
from datetime import datetime

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

# ==========================================
# 1. SOZLAMALAR
# ==========================================

TOKEN = os.getenv("9214560477:AAFj3dkzGScXwTYGx_b8VT29r5OHd4urglU", "").strip()
ADMIN_ID = 5699975660
DB_NAME = "zeroxy_pro.db"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# ==========================================
# 2. DATABASE
# ==========================================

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

    cur.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            user_id INTEGER PRIMARY KEY
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS usage (
            user_id INTEGER,
            used_date TEXT,
            count INTEGER DEFAULT 0,
            PRIMARY KEY(user_id, used_date)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS favorites (
            user_id INTEGER,
            movie_id INTEGER,
            PRIMARY KEY(user_id, movie_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS movie_subscriptions (
            user_id INTEGER,
            movie_id INTEGER,
            PRIMARY KEY(user_id, movie_id)
        )
    """)

    cur.execute("""
        INSERT OR IGNORE INTO admins(user_id)
        VALUES(?)
    """, (ADMIN_ID,))

    defaults = {
        "language": "uz",
        "daily_limit": "5",
        "signature": "",
        "signature_enabled": "1",
        "channel": "",
        "join_url": ""
    }

    for key, value in defaults.items():
        cur.execute("""
            INSERT OR IGNORE INTO settings(key,value)
            VALUES(?,?)
        """, (key, value))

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
    """, (key, str(value)))

    con.commit()
    con.close()


def is_admin(user_id):
    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT 1 FROM admins WHERE user_id=?",
        (user_id,)
    )

    result = cur.fetchone() is not None
    con.close()

    return result


def get_movie(movie_id):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT id,code,title,kind
        FROM movies
        WHERE id=?
    """, (movie_id,))

    row = cur.fetchone()
    con.close()

    return row


def save_user(user_id):
    con = db()
    cur = con.cursor()

    cur.execute("""
        INSERT OR IGNORE INTO users(user_id,created_at)
        VALUES(?,?)
    """, (
        user_id,
        datetime.now().isoformat(timespec="seconds")
    ))

    con.commit()
    con.close()


# ==========================================
# 3. TARJIMALAR
# ==========================================

TRANSLATIONS = {
    "uz": {
        "start": (
            "🎬 Assalomu alaykum!\n\n"
            "Kino kodi yoki nomini yuboring.\n"
            "Kerakli filmingizni topib beramiz."
        ),
        "search": "🔎 Topilgan kinolar:",
        "not_found": "❌ Kino topilmadi. Boshqa nom yoki kod kiriting.",
        "choose_season": "📺 Faslni tanlang:",
        "choose_episode": "fasl. Qismni tanlang:",
        "no_seasons": "Bu serialda hali qismlar mavjud emas.",
        "no_video": "Video topilmadi.",
        "limit": "⛔ Bugungi kino olish limitingiz tugadi.",
        "subscription": "🔒 Botdan foydalanish uchun kanalimizga obuna bo'ling.",
        "join": "➕ Obuna bo'lish",
        "check": "✅ Tekshirish",
        "confirmed": "✅ Obuna tasdiqlandi. Kino nomi yoki kodini yuboring.",
        "not_subscribed": "❌ Hali kanalga obuna bo'lmagansiz.",
        "favorites": "⭐ Sevimlilar",
        "my_subscriptions": "🔔 Obunalarim",
        "help": "ℹ️ Yordam",
        "help_text": (
            "ℹ️ Zeroxy Movie Bot\n\n"
            "🎬 Kino nomi yoki kodini yuboring.\n"
            "📺 Serialni tanlab, kerakli fasl va qismni oching."
        ),
        "back_seasons": "↩️ Fasllarga",
        "next": "⏭ Keyingi qism"
    },

    "ru": {
        "start": (
            "🎬 Здравствуйте!\n\n"
            "Отправьте название фильма или его код."
        ),
        "search": "🔎 Найденные фильмы:",
        "not_found": "❌ Фильм не найден.",
        "choose_season": "📺 Выберите сезон:",
        "choose_episode": "сезон. Выберите серию:",
        "no_seasons": "В этом сериале пока нет серий.",
        "no_video": "Видео не найдено.",
        "limit": "⛔ Ваш дневной лимит исчерпан.",
        "subscription": "🔒 Подпишитесь на наш канал.",
        "join": "➕ Подписаться",
        "check": "✅ Проверить",
        "confirmed": "✅ Подписка подтверждена.",
        "not_subscribed": "❌ Вы ещё не подписались.",
        "favorites": "⭐ Избранное",
        "my_subscriptions": "🔔 Мои подписки",
        "help": "ℹ️ Помощь",
        "help_text": "ℹ️ Zeroxy Movie Bot\n\nОтправьте название или код фильма.",
        "back_seasons": "↩️ К сезонам",
        "next": "⏭ Следующая серия"
    },

    "en": {
        "start": "🎬 Hello!\n\nSend a movie title or code.",
        "search": "🔎 Found movies:",
        "not_found": "❌ Movie not found.",
        "choose_season": "📺 Choose a season:",
        "choose_episode": "season. Choose an episode:",
        "no_seasons": "There are no episodes yet.",
        "no_video": "Video not found.",
        "limit": "⛔ Your daily limit has been reached.",
        "subscription": "🔒 Subscribe to our channel.",
        "join": "➕ Subscribe",
        "check": "✅ Check",
        "confirmed": "✅ Subscription confirmed.",
        "not_subscribed": "❌ You have not subscribed yet.",
        "favorites": "⭐ Favorites",
        "my_subscriptions": "🔔 My subscriptions",
        "help": "ℹ️ Help",
        "help_text": "ℹ️ Zeroxy Movie Bot\n\nSend a movie title or code.",
        "back_seasons": "↩️ Seasons",
        "next": "⏭ Next episode"
    }
}


def lang():
    value = get_setting("language")
    return value if value in TRANSLATIONS else "uz"


def tr(key):
    return TRANSLATIONS[lang()].get(key, key)


def main_menu_keyboard():
    return ReplyKeyboardMarkup(
        [
            [
                KeyboardButton(tr("favorites")),
                KeyboardButton(tr("my_subscriptions"))
            ],
            [KeyboardButton(tr("help"))]
        ],
        resize_keyboard=True
    )


# ==========================================
# 4. ADMIN PANEL DIZAYNI
# ==========================================

def admin_keyboard():
    return InlineKeyboardMarkup([

        [
            InlineKeyboardButton(
                "➕ Kino qo'shish",
                callback_data="admin_add"
            ),
            InlineKeyboardButton(
                "📋 Kinolar ro'yxati",
                callback_data="admin_movies"
            )
        ],

        [
            InlineKeyboardButton(
                "🗑 Kino o'chirish",
                callback_data="admin_delete"
            ),
            InlineKeyboardButton(
                "✏️ Kino tahrirlash",
                callback_data="admin_edit"
            )
        ],

        [
            InlineKeyboardButton(
                "📊 Statistika",
                callback_data="admin_stats"
            )
        ],

        [
            InlineKeyboardButton(
                "📢 Reklama",
                callback_data="admin_broadcast"
            ),
            InlineKeyboardButton(
                "🔒 Majburiy obuna",
                callback_data="admin_sub"
            )
        ],

        [
            InlineKeyboardButton(
                "🌐 Tillar",
                callback_data="admin_languages"
            ),
            InlineKeyboardButton(
                "👥 Foydalanuvchilar limiti",
                callback_data="admin_limit"
            )
        ],

        [
            InlineKeyboardButton(
                "👮 Adminlar",
                callback_data="admin_admins"
            )
        ],

        [
            InlineKeyboardButton(
                "✍️ Bot imzosi",
                callback_data="admin_signature"
            )
        ]

    ])


def cancel_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton("❌ Bekor qilish")]],
        resize_keyboard=True
    )


async def show_admin_panel(message):
    await message.reply_text(
        "⚙️ Boshqaruv paneliga xush kelibsiz!",
        reply_markup=admin_keyboard()
    )


async def admin(update, context):
    user_id = update.effective_user.id

    if not is_admin(user_id):
        await update.message.reply_text("Siz admin emassiz.")
        return

    context.user_data.clear()

    await update.message.reply_text(
        " ",
        reply_markup=ReplyKeyboardRemove()
    )

    await show_admin_panel(update.message)


# ==========================================
# 5. LIMITLAR
# ==========================================

def daily_usage(user_id):
    con = db()
    cur = con.cursor()

    today = datetime.now().strftime("%Y-%m-%d")

    cur.execute("""
        SELECT count FROM usage
        WHERE user_id=? AND used_date=?
    """, (user_id, today))

    row = cur.fetchone()
    con.close()

    return row[0] if row else 0


def increase_usage(user_id):
    con = db()
    cur = con.cursor()

    today = datetime.now().strftime("%Y-%m-%d")

    cur.execute("""
        INSERT INTO usage(user_id,used_date,count)
        VALUES(?,?,1)
        ON CONFLICT(user_id,used_date)
        DO UPDATE SET count=count+1
    """, (user_id, today))

    con.commit()
    con.close()


def can_use(user_id):
    if is_admin(user_id):
        return True

    limit = int(get_setting("daily_limit") or 5)

    if limit == 0:
        return True

    return daily_usage(user_id) < limit


# ==========================================
# 6. MAJBURIY OBUNA
# ==========================================

async def subscribed(user_id, context):
    channel = get_setting("channel")

    if not channel:
        return True

    try:
        member = await context.bot.get_chat_member(
            channel,
            user_id
        )

        return member.status in (
            "member",
            "administrator",
            "creator"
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
                tr("join"),
                url=join_url
            )
        ])

    buttons.append([
        InlineKeyboardButton(
            tr("check"),
            callback_data="check_sub"
        )
    ])

    await update.effective_message.reply_text(
        tr("subscription"),
        reply_markup=InlineKeyboardMarkup(buttons)
    )

    return False


# ==========================================
# 7. START
# ==========================================

async def start(update, context):
    save_user(update.effective_user.id)

    if not await check_sub(update, context):
        return

    context.user_data.clear()

    await update.message.reply_text(
        tr("start"),
        reply_markup=main_menu_keyboard()
    )


# ==========================================
# 8. KINO QO'SHISH
# ==========================================

async def begin_add(query, context):
    context.user_data.clear()
    context.user_data["admin_step"] = "title"

    await query.message.reply_text(
        "🎬 Kino yoki serial nomini yuboring:",
        reply_markup=cancel_keyboard()
    )


# ==========================================
# 9. KINO TAHRIRLASH
# ==========================================

async def show_edit_list(query):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT id,title,code
        FROM movies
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


# ==========================================
# 10. ADMIN MATNLARI
# ==========================================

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
                [
                    InlineKeyboardButton(
                        "🎬 Oddiy film",
                        callback_data="kind_movie"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "📺 Serial",
                        callback_data="kind_series"
                    )
                ]
            ])
        )
        return True

    if step == "code":
        con = db()
        cur = con.cursor()

        cur.execute(
            "SELECT id FROM movies WHERE code=?",
            (text,)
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
            "episode" if step == "season"
            else "edit_episode"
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
            "video" if step == "episode"
            else "edit_video"
        )

        await update.message.reply_text(
            "🎥 Shu qismning videosini yuboring:"
        )
        return True

    if step == "delete":
        con = db()
        cur = con.cursor()

        cur.execute(
            "SELECT id FROM movies WHERE code=?",
            (text,)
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
                "DELETE FROM movies WHERE id=?",
                (movie_id,)
            )

            con.commit()
            result = "✅ Kino yoki serial o'chirildi."

        else:
            result = "❌ Bunday kodli kino topilmadi."

        con.close()
        context.user_data.clear()

        await update.message.reply_text(
            result,
            reply_markup=ReplyKeyboardRemove()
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
            "📢 Xabar tarqatish yakunlandi\n\n"
            f"✅ Yuborildi: {sent}\n"
            f"❌ Yuborilmadi: {failed}"
        )

        await show_admin_panel(update.message)
        return True

    if step == "set_channel":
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
            "✅ Majburiy obuna sozlamalari saqlandi.",
            reply_markup=ReplyKeyboardRemove()
        )

        await show_admin_panel(update.message)
        return True

    if step == "set_limit":
        if not text.isdigit():
            await update.message.reply_text(
                "❌ Faqat raqam yuboring. 0 = cheksiz."
            )
            return True

        set_setting("daily_limit", text)
        context.user_data.clear()

        await update.message.reply_text(
            f"✅ Kunlik limit {text} qilib saqlandi.",
            reply_markup=ReplyKeyboardRemove()
        )

        await show_admin_panel(update.message)
        return True

    if step == "add_admin":
        if not text.isdigit():
            await update.message.reply_text(
                "❌ Telegram ID raqamini yuboring."
            )
            return True

        new_id = int(text)

        con = db()
        cur = con.cursor()

        cur.execute(
            "INSERT OR IGNORE INTO admins(user_id) VALUES(?)",
            (new_id,)
        )

        con.commit()
        con.close()

        context.user_data.clear()

        await update.message.reply_text(
            f"✅ {new_id} adminlar ro'yxatiga qo'shildi."
        )

        await show_admin_panel(update.message)
        return True

    if step == "remove_admin":
        if not text.isdigit():
            await update.message.reply_text(
                "❌ Telegram ID raqamini yuboring."
            )
            return True

        remove_id = int(text)

        if remove_id == ADMIN_ID:
            await update.message.reply_text(
                "❌ Asosiy administratorni o'chirib bo'lmaydi."
            )
            return True

        con = db()
        cur = con.cursor()

        cur.execute(
            "DELETE FROM admins WHERE user_id=?",
            (remove_id,)
        )

        con.commit()
        con.close()

        context.user_data.clear()

        await update.message.reply_text(
            "✅ Admin o'chirish amali bajarildi."
        )

        await show_admin_panel(update.message)
        return True

    if step == "set_signature":
        set_setting("signature", text)
        set_setting("signature_enabled", "1")

        context.user_data.clear()

        await update.message.reply_text(
            f"✅ Bot imzosi saqlandi:\n\n{text}"
        )

        await show_admin_panel(update.message)
        return True

    return False


# ==========================================
# 11. VIDEO QABUL QILISH
# ==========================================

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

        await notify_subscribers(
            context,
            movie_id,
            season,
            episode
        )

        context.user_data["admin_step"] = (
            "again" if step == "video"
            else "edit_again"
        )

        await update.message.reply_text(
            "✅ Serial qismi muvaffaqiyatli saqlandi!",
            reply_markup=ReplyKeyboardRemove()
        )

        more_data = (
            "add_more" if step == "video"
            else "edit_more"
        )

        finish_data = (
            "add_finish" if step == "video"
            else "edit_finish"
        )

        await update.message.reply_text(
            "Yana qism qo'shasizmi?",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "➕ Yana qism qo'shish",
                        callback_data=more_data
                    )
                ],
                [
                    InlineKeyboardButton(
                        "✅ Yakunlash",
                        callback_data=finish_data
                    )
                ]
            ])
        )

    except sqlite3.IntegrityError:
        con.close()

        await update.message.reply_text(
            "❌ Bu fasl va qism raqami avval qo'shilgan. "
            "Boshqa raqam kiriting."
        )

    except Exception:
        con.close()
        logging.exception("Video saqlashda xato")

        await update.message.reply_text(
            "❌ Video saqlashda xatolik yuz berdi."
        )


# ==========================================
# 12. YANGI QISM XABARI
# ==========================================

async def notify_subscribers(context, movie_id, season, episode):
    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT title FROM movies WHERE id=?",
        (movie_id,)
    )

    movie = cur.fetchone()

    cur.execute("""
        SELECT user_id
        FROM movie_subscriptions
        WHERE movie_id=?
    """, (movie_id,))

    users = cur.fetchall()
    con.close()

    if not movie:
        return

    for (user_id,) in users:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=(
                    "🔔 YANGI QISM CHIQDI!\n\n"
                    f"📺 Serial: {movie[0]}\n"
                    f"📌 {season}-fasl, {episode}-qism\n\n"
                    "Botga kirib yangi qismni tomosha qiling!"
                )
            )

        except Exception:
            logging.exception(
                f"Yangi qism xabari yuborilmadi: {user_id}"
            )


# ==========================================
# 13. KINOLAR RO'YXATI
# ==========================================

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
        await query.message.reply_text(
            "Kinolar ro'yxati bo'sh."
        )
        return

    lines = ["📋 KINOLAR RO'YXATI\n"]

    for index, (code, title, kind) in enumerate(rows, 1):
        icon = "📺" if kind == "series" else "🎬"

        lines.append(
            f"{index}. {icon} {title}\n"
            f"🔢 Kod: {code}\n"
        )

    result = "\n".join(lines)

    for i in range(0, len(result), 3500):
        await query.message.reply_text(
            result[i:i + 3500]
        )


# ==========================================
# 14. STATISTIKA
# ==========================================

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
        "📊 Zeroxy Movie Bot Statistikasi\n\n"
        f"🎬 Jami kino va seriallar: {movies}\n"
        f"🎞 Oddiy filmlar: {films}\n"
        f"📺 Seriallar: {series}\n"
        f"🎥 Videolar va qismlar: {videos}\n"
        f"👥 Jami foydalanuvchilar: {users}\n"
        f"🆕 Bugun qo'shilganlar: {today}"
    )


# ==========================================
# 15. KINO QIDIRISH
# ==========================================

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
            tr("not_found")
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
        tr("search"),
        reply_markup=InlineKeyboardMarkup(buttons)
    )


# ==========================================
# 16. SERIAL FASLLARI
# ==========================================

async def show_seasons(query, movie_id):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT DISTINCT season
        FROM episodes
        WHERE movie_id=?
        ORDER BY season
    """, (movie_id,))

    seasons = cur.fetchall()
    con.close()

    if not seasons:
        await query.message.reply_text(
            tr("no_seasons")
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
        tr("choose_season"),
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def show_episodes(query, movie_id, season):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT episode
        FROM episodes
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
            tr("back_seasons"),
            callback_data=f"m:{movie_id}"
        )
    ])

    await query.message.reply_text(
        f"{season}-{tr('choose_episode')}",
        reply_markup=InlineKeyboardMarkup(buttons)
    )


# ==========================================
# 17. SEVIMLILAR
# ==========================================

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


# ==========================================
# 18. VIDEO YUBORISH
# ==========================================

async def send_episode(
    query,
    context,
    movie_id,
    season,
    episode
):
    user_id = query.from_user.id

    movie = get_movie(movie_id)

    if not movie:
        await query.message.reply_text(
            "Kino topilmadi."
        )
        return

    if not can_use(user_id):
        await query.message.reply_text(
            tr("limit")
        )
        return

    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT file_id
        FROM episodes
        WHERE movie_id=? AND season=? AND episode=?
    """, (movie_id, season, episode))

    row = cur.fetchone()

    cur.execute("""
        SELECT episode
        FROM episodes
        WHERE movie_id=? AND season=? AND episode>?
        ORDER BY episode
        LIMIT 1
    """, (movie_id, season, episode))

    next_row = cur.fetchone()
    con.close()

    if not row:
        await query.message.reply_text(
            tr("no_video")
        )
        return

    title = movie[2]
    buttons = []

    if movie[3] == "movie":
        caption = f"🎬 {title}"

    else:
        caption = (
            f"🎬 {title}\n"
            f"{season}-fasl {episode}-qism"
        )

        if next_row:
            buttons.append([
                InlineKeyboardButton(
                    tr("next"),
                    callback_data=(
                        f"n:{movie_id}:{season}:{next_row[0]}"
                    )
                )
            ])

        buttons.append([
            InlineKeyboardButton(
                tr("back_seasons"),
                callback_data=f"m:{movie_id}"
            )
        ])

        following = is_following(user_id, movie_id)

        buttons.append([
            InlineKeyboardButton(
                "🔕 Obunani bekor qilish"
                if following
                else "🔔 Yangi qismi chiqsa xabar ber",
                callback_data=f"follow:{movie_id}"
            )
        ])

    saved = is_favorite(user_id, movie_id)

    buttons.append([
        InlineKeyboardButton(
            "⭐ Saqlangan" if saved else "⭐ Saqlash",
            callback_data=f"fav:{movie_id}"
        )
    ])

    signature = get_setting("signature")

    if (
        get_setting("signature_enabled") == "1"
        and signature
    ):
        caption += f"\n\n{signature}"

    try:
        await context.bot.send_video(
            chat_id=query.message.chat_id,
            video=row[0],
            caption=caption,
            reply_markup=InlineKeyboardMarkup(buttons)
        )

        if not is_admin(user_id):
            increase_usage(user_id)

    except Exception:
        logging.exception("Video yuborishda xato")

        await query.message.reply_text(
            "❌ Videoni yuborishda xatolik yuz berdi."
        )


# ==========================================
# 19. CALLBACK TUGMALAR
# ==========================================

async def callbacks(update, context):
    query = update.callback_query
    data = query.data
    user_id = query.from_user.id

    # Har bir callback faqat bir marta tasdiqlanadi.
    await query.answer()

    if data == "check_sub":
        if await subscribed(user_id, context):
            await query.message.reply_text(
                tr("confirmed")
            )
        else:
            await query.message.reply_text(
                tr("not_subscribed")
            )
        return

    # ADMIN HIMOYASI
    admin_prefixes = (
        "admin_",
        "kind_",
        "add_",
        "edit_",
        "sub_",
        "lang_",
        "sig_",
        "limit_"
    )

    if data.startswith(admin_prefixes):
        if not is_admin(user_id):
            return

    # SEVIMLILARGA QO'SHISH / O'CHIRISH

    if data.startswith("fav:"):
        movie_id = int(data.split(":")[1])

        con = db()
        cur = con.cursor()

        if is_favorite(user_id, movie_id):
            cur.execute("""
                DELETE FROM favorites
                WHERE user_id=? AND movie_id=?
            """, (user_id, movie_id))

            saved = False

        else:
            cur.execute("""
                INSERT OR IGNORE INTO favorites(user_id,movie_id)
                VALUES(?,?)
            """, (user_id, movie_id))

            saved = True

        con.commit()
        con.close()

        rows = []

        for keyboard_row in query.message.reply_markup.inline_keyboard:
            new_row = []

            for button in keyboard_row:
                if button.callback_data == data:
                    new_row.append(
                        InlineKeyboardButton(
                            "⭐ Saqlangan" if saved else "⭐ Saqlash",
                            callback_data=data
                        )
                    )
                else:
                    new_row.append(button)

            rows.append(new_row)

        await query.edit_message_reply_markup(
            reply_markup=InlineKeyboardMarkup(rows)
        )
        return

    # SERIAL OBUNASI

    if data.startswith("follow:"):
        movie_id = int(data.split(":")[1])

        con = db()
        cur = con.cursor()

        if is_following(user_id, movie_id):
            cur.execute("""
                DELETE FROM movie_subscriptions
                WHERE user_id=? AND movie_id=?
            """, (user_id, movie_id))

            following = False

        else:
            cur.execute("""
                INSERT OR IGNORE INTO movie_subscriptions
                (user_id,movie_id)
                VALUES(?,?)
            """, (user_id, movie_id))

            following = True

        con.commit()
        con.close()

        rows = []

        for keyboard_row in query.message.reply_markup.inline_keyboard:
            new_row = []

            for button in keyboard_row:
                if button.callback_data == data:
                    new_row.append(
                        InlineKeyboardButton(
                            "🔕 Obunani bekor qilish"
                            if following
                            else "🔔 Yangi qismi chiqsa xabar ber",
                            callback_data=data
                        )
                    )
                else:
                    new_row.append(button)

            rows.append(new_row)

        await query.edit_message_reply_markup(
            reply_markup=InlineKeyboardMarkup(rows)
        )
        return

    # ADMIN PANEL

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

    if data == "admin_edit":
        context.user_data.clear()
        await show_edit_list(query)
        return

    if data == "admin_stats":
        await show_stats(query)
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

    # MAJBURIY OBUNA

    if data == "admin_sub":
        channel = get_setting("channel")
        join_url = get_setting("join_url")

        await query.message.reply_text(
            "🔒 Majburiy obuna sozlamalari\n\n"
            f"📢 Kanal: {channel or 'Sozlanmagan'}\n"
            f"🔗 Havola: {join_url or 'Sozlanmagan'}",

            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "✏️ Kanalni sozlash",
                        callback_data="sub_set"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "❌ Majburiy obunani o'chirish",
                        callback_data="sub_off"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "↩️ Admin panel",
                        callback_data="admin_back"
                    )
                ]
            ])
        )
        return

    if data == "sub_set":
        context.user_data.clear()
        context.user_data["admin_step"] = "set_channel"

        await query.message.reply_text(
            "Kanal username yoki ID sini yuboring.",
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
        context.user_data.clear()
        await show_admin_panel(query.message)
        return

    # TILLAR

    if data == "admin_languages":
        await query.message.reply_text(
            "🌐 Botning umumiy tili\n\n"
            f"Joriy til: {lang().upper()}",

            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "🇺🇿 O'zbekcha",
                        callback_data="lang_uz"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🇷🇺 Русский",
                        callback_data="lang_ru"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🇬🇧 English",
                        callback_data="lang_en"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "↩️ Orqaga",
                        callback_data="admin_back"
                    )
                ]
            ])
        )
        return

    if data in ("lang_uz", "lang_ru", "lang_en"):
        selected = data.replace("lang_", "")
        set_setting("language", selected)

        await query.message.reply_text(
            "✅ Botning umumiy tili o'zgartirildi."
        )

        await show_admin_panel(query.message)
        return

    # LIMITLAR

    if data == "admin_limit":
        limit = get_setting("daily_limit") or "5"

        await query.message.reply_text(
            "👥 Foydalanuvchilar limiti\n\n"
            f"📌 Hozirgi kunlik limit: {limit}\n\n"
            "0 = Cheksiz foydalanish",

            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "✏️ Limitni o'zgartirish",
                        callback_data="limit_change"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "♾ Cheksiz qilish",
                        callback_data="limit_unlimited"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "↩️ Orqaga",
                        callback_data="admin_back"
                    )
                ]
            ])
        )
        return

    if data == "limit_change":
        context.user_data.clear()
        context.user_data["admin_step"] = "set_limit"

        await query.message.reply_text(
            "Kunlik limitni raqamda yuboring.\n"
            "Masalan: 5, 10, 20. 0 = cheksiz.",
            reply_markup=cancel_keyboard()
        )
        return

    if data == "limit_unlimited":
        set_setting("daily_limit", "0")

        await query.message.reply_text(
            "♾ Barcha foydalanuvchilar uchun limit o'chirildi."
        )

        await show_admin_panel(query.message)
        return

    # ADMINLAR

    if data == "admin_admins":
        con = db()
        cur = con.cursor()

        cur.execute(
            "SELECT user_id FROM admins ORDER BY user_id"
        )

        rows = cur.fetchall()
        con.close()

        admin_text = "\n".join(
            f"• {row[0]}" for row in rows
        )

        await query.message.reply_text(
            "👮 Adminlarni boshqarish\n\n"
            f"{admin_text or 'Adminlar yo‘q'}",

            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "➕ Admin qo'shish",
                        callback_data="admin_add_user"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "➖ Admin o'chirish",
                        callback_data="admin_remove_user"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "↩️ Orqaga",
                        callback_data="admin_back"
                    )
                ]
            ])
        )
        return

    if data == "admin_add_user":
        context.user_data.clear()
        context.user_data["admin_step"] = "add_admin"

        await query.message.reply_text(
            "Yangi adminning Telegram ID raqamini yuboring:",
            reply_markup=cancel_keyboard()
        )
        return

    if data == "admin_remove_user":
        context.user_data.clear()
        context.user_data["admin_step"] = "remove_admin"

        await query.message.reply_text(
            "O'chiriladigan adminning Telegram ID raqamini yuboring:",
            reply_markup=cancel_keyboard()
        )
        return

    # BOT IMZOSI

    if data == "admin_signature":
        signature = get_setting("signature")
        enabled = get_setting("signature_enabled")

        await query.message.reply_text(
            "✍️ Bot imzosi\n\n"
            f"Joriy imzo: {signature or 'Kiritilmagan'}\n"
            f"Holati: {'Yoqilgan' if enabled == '1' else 'O‘chirilgan'}",

            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "✏️ Imzoni o'zgartirish",
                        callback_data="sig_change"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🟢 Imzoni yoqish",
                        callback_data="sig_on"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🔴 Imzoni o'chirish",
                        callback_data="sig_off"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "↩️ Orqaga",
                        callback_data="admin_back"
                    )
                ]
            ])
        )
        return

    if data == "sig_change":
        context.user_data.clear()
        context.user_data["admin_step"] = "set_signature"

        await query.message.reply_text(
            "Bot ostida ko'rinadigan username yoki imzoni yuboring.",
            reply_markup=cancel_keyboard()
        )
        return

    if data == "sig_on":
        set_setting("signature_enabled", "1")

        await query.message.reply_text("✅ Imzo yoqildi.")
        await show_admin_panel(query.message)
        return

    if data == "sig_off":
        set_setting("signature_enabled", "0")

        await query.message.reply_text("🔴 Imzo o'chirildi.")
        await show_admin_panel(query.message)
        return

    # KINO TURINI TANLASH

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

    # SERIAL QISMLARI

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

    if data.startswith("edit_select:"):
        movie_id = int(data.split(":")[1])

        await begin_edit_episode(
            query,
            context,
            movie_id
        )
        return

    # KINO TANLASH

    if data.startswith("m:"):
        movie_id = int(data.split(":")[1])
        movie = get_movie(movie_id)

        if not movie:
            await query.message.reply_text(
                "Kino topilmadi."
            )
            return

        if movie[3] == "movie":
            await send_episode(
                query,
                context,
                movie_id,
                0,
                0
            )
        else:
            await show_seasons(
                query,
                movie_id
            )
        return

    if data.startswith("s:"):
        _, movie_id, season = data.split(":")

        await show_episodes(
            query,
            int(movie_id),
            int(season)
        )
        return

    if data.startswith("e:"):
        _, movie_id, season, episode = data.split(":")

        await send_episode(
            query,
            context,
            int(movie_id),
            int(season),
            int(episode)
        )
        return

    if data.startswith("n:"):
        _, movie_id, season, episode = data.split(":")

        await send_episode(
            query,
            context,
            int(movie_id),
            int(season),
            int(episode)
        )
        return


# ==========================================
# 20. MATN HANDLER
# ==========================================

async def text_handler(update, context):
    if await process_admin_text(update, context):
        return

    text = update.message.text.strip()
    user_id = update.effective_user.id

    if text == tr("favorites"):
        con = db()
        cur = con.cursor()

        cur.execute("""
            SELECT m.id,m.title
            FROM favorites f
            JOIN movies m ON m.id=f.movie_id
            WHERE f.user_id=?
            ORDER BY m.title
        """, (user_id,))

        rows = cur.fetchall()
        con.close()

        if not rows:
            await update.message.reply_text(
                "⭐ Saqlangan kinolaringiz hozircha yo'q."
            )
            return

        buttons = [
            [
                InlineKeyboardButton(
                    f"⭐ {title}",
                    callback_data=f"m:{movie_id}"
                )
            ]
            for movie_id, title in rows
        ]

        await update.message.reply_text(
            "⭐ Saqlangan kinolar:",
            reply_markup=InlineKeyboardMarkup(buttons)
        )
        return

    if text == tr("my_subscriptions"):
        con = db()
        cur = con.cursor()

        cur.execute("""
            SELECT m.id,m.title
            FROM movie_subscriptions s
            JOIN movies m ON m.id=s.movie_id
            WHERE s.user_id=?
            ORDER BY m.title
        """, (user_id,))

        rows = cur.fetchall()
        con.close()

        if not rows:
            await update.message.reply_text(
                "🔔 Siz hali birorta serialga obuna bo'lmagansiz."
            )
            return

        buttons = [
            [
                InlineKeyboardButton(
                    f"📺 {title}",
                    callback_data=f"m:{movie_id}"
                )
            ]
            for movie_id, title in rows
        ]

        await update.message.reply_text(
            "🔔 Siz obuna bo'lgan seriallar:",
            reply_markup=InlineKeyboardMarkup(buttons)
        )
        return

    if text == tr("help"):
        await update.message.reply_text(
            tr("help_text")
        )
        return

    await search_movie(update, context)


# ==========================================
# 21. XATOLARNI USHLASH
# ==========================================

async def error_handler(update, context):
    logging.error(
        "Botda xatolik yuz berdi:",
        exc_info=context.error
    )


# ==========================================
# 22. BOTNI ISHGA TUSHIRISH
# ==========================================

def main():
    init_db()

    if not TOKEN:
        raise RuntimeError(
            "BOT_TOKEN muhit o'zgaruvchisi kiritilmagan!"
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("admin", admin)
    )

    app.add_handler(
        CallbackQueryHandler(callbacks)
    )

    app.add_handler(
        MessageHandler(
            filters.VIDEO,
            receive_video
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_handler
        )
    )

    app.add_error_handler(error_handler)

    print("Zeroxy Movie Bot ishga tushdi!")

    app.run_polling()


if __name__ == "__main__":
    main()

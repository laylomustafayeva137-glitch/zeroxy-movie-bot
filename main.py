import logging
import sqlite3

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton,
    ReplyKeyboardRemove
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

# Majburiy obuna
CHANNEL = ""       # Masalan: @ZeroxyTV
JOIN_URL = ""      # https://t.me/ZeroxyTV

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
            user_id INTEGER PRIMARY KEY
        )
    """)

    con.commit()
    con.close()


def is_admin(user_id):
    return user_id == ADMIN_ID


def get_movie(movie_id):
    con = db()
    cur = con.cursor()
    cur.execute(
        "SELECT id, code, title, kind FROM movies WHERE id=?",
        (movie_id,)
    )
    result = cur.fetchone()
    con.close()
    return result


def save_user(user_id):
    con = db()
    cur = con.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO users(user_id) VALUES(?)",
        (user_id,)
    )
    con.commit()
    con.close()


# =====================================
# 3. ADMIN PANEL
# =====================================

def admin_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "1. ➕ Kino qo'shish",
            callback_data="admin_add"
        )],
        [InlineKeyboardButton(
            "2. 📋 Kinolar ro'yxati",
            callback_data="admin_movies"
        )],
        [InlineKeyboardButton(
            "3. 🗑 Kino o'chirish",
            callback_data="admin_delete"
        )],
        [InlineKeyboardButton(
            "4. 📊 Statistika",
            callback_data="admin_stats"
        )]
    ])


def cancel_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton("❌ Bekor qilish")]],
        resize_keyboard=True
    )


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("Siz admin emassiz.")
        return

    context.user_data.clear()

    await update.message.reply_text(
        "⚙️ Z E R O X Y  A D M I N  P A N E L",
        reply_markup=admin_keyboard()
    )


# =====================================
# 4. OBUNANI TEKSHIRISH
# =====================================

async def subscribed(user_id, context):
    if not CHANNEL:
        return True

    try:
        member = await context.bot.get_chat_member(
            CHANNEL, user_id
        )
        return member.status in (
            "member", "administrator", "creator"
        )
    except Exception:
        return False


async def check_sub(update, context):
    user_id = update.effective_user.id

    if is_admin(user_id):
        return True

    if await subscribed(user_id, context):
        return True

    buttons = []

    if JOIN_URL:
        buttons.append([
            InlineKeyboardButton(
                "📢 Kanalga obuna bo'lish",
                url=JOIN_URL
            )
        ])

    buttons.append([
        InlineKeyboardButton(
            "✅ Obunani tekshirish",
            callback_data="check_sub"
        )
    ])

    await update.effective_message.reply_text(
        "Botdan foydalanish uchun kanalimizga obuna bo'ling.",
        reply_markup=InlineKeyboardMarkup(buttons)
    )
    return False


# =====================================
# 5. START
# =====================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_user(update.effective_user.id)

    if not await check_sub(update, context):
        return

    context.user_data.clear()

    await update.message.reply_text(
        "🎬 Assalomu alaykum!\n\n"
        "Kino kodi yoki nomini yuboring.\n"
        "Kerakli filmingizni topib beramiz."
    )


# =====================================
# 6. KINO QO'SHISHNI BOSHLASH
# =====================================

async def begin_add(query, context):
    context.user_data.clear()
    context.user_data["admin_step"] = "title"

    await query.message.reply_text(
        "🎬 Kino yoki serial nomini yuboring:",
        reply_markup=cancel_keyboard()
    )


# =====================================
# 7. ADMIN MATNLARINI QABUL QILISH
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
        await update.message.reply_text(
            "Admin panel:",
            reply_markup=admin_keyboard()
        )
        return True

    # Kino nomi
    if step == "title":
        context.user_data["title"] = text
        context.user_data["admin_step"] = "kind"

        await update.message.reply_text(
            "Kino turini tanlang:",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    "🎬 Oddiy film",
                    callback_data="kind_movie"
                )],
                [InlineKeyboardButton(
                    "📺 Serial",
                    callback_data="kind_series"
                )]
            ])
        )
        return True

    # Kino kodi
    if step == "code":
        context.user_data["code"] = text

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
                "❌ Bu kod avval ishlatilgan. Boshqa kod yuboring."
            )
            return True

        if context.user_data["kind"] == "movie":
            context.user_data["admin_step"] = "video"
            await update.message.reply_text(
                "🎥 Endi film videosini yuboring:"
            )
        else:
            con = db()
            cur = con.cursor()
            cur.execute(
                "INSERT INTO movies(code,title,kind) VALUES(?,?,?)",
                (
                    text,
                    context.user_data["title"],
                    "series"
                )
            )
            context.user_data["movie_id"] = cur.lastrowid
            con.commit()
            con.close()

            context.user_data["admin_step"] = "season"
            await update.message.reply_text(
                "📺 Serialning fasl raqamini yuboring:"
            )

        return True

    # Fasl raqami
    if step == "season":
        if not text.isdigit() or int(text) < 1:
            await update.message.reply_text(
                "Fasl raqamini to'g'ri kiriting."
            )
            return True

        context.user_data["season"] = int(text)
        context.user_data["admin_step"] = "episode"

        await update.message.reply_text(
            "Qism raqamini yuboring:"
        )
        return True

    # Qism raqami
    if step == "episode":
        if not text.isdigit() or int(text) < 1:
            await update.message.reply_text(
                "Qism raqamini to'g'ri kiriting."
            )
            return True

        context.user_data["episode"] = int(text)
        context.user_data["admin_step"] = "video"

        await update.message.reply_text(
            "🎥 Endi shu qism videosini yuboring:"
        )
        return True

    # Kino o'chirish
    if step == "delete":
        con = db()
        cur = con.cursor()

        cur.execute(
            "SELECT id FROM movies WHERE code=?",
            (text,)
        )
        row = cur.fetchone()

        if row:
            cur.execute(
                "DELETE FROM episodes WHERE movie_id=?",
                (row[0],)
            )
            cur.execute(
                "DELETE FROM movies WHERE id=?",
                (row[0],)
            )
            con.commit()
            result = "✅ Kino o'chirildi."
        else:
            result = "❌ Bunday kodli kino topilmadi."

        con.close()
        context.user_data.clear()

        await update.message.reply_text(
            result,
            reply_markup=ReplyKeyboardRemove()
        )
        await update.message.reply_text(
            "Admin panel:",
            reply_markup=admin_keyboard()
        )
        return True

    return False


# =====================================
# 8. VIDEO QABUL QILISH
# =====================================

async def receive_video(update, context):
    if not is_admin(update.effective_user.id):
        return

    step = context.user_data.get("admin_step")

    if step != "video":
        await update.message.reply_text(
            "Avval admin paneldan Kino qo'shishni boshlang."
        )
        return

    if not update.message.video:
        return

    file_id = update.message.video.file_id
    kind = context.user_data["kind"]

    con = db()
    cur = con.cursor()

    try:
        if kind == "movie":
            cur.execute(
                "INSERT INTO movies(code,title,kind) VALUES(?,?,?)",
                (
                    context.user_data["code"],
                    context.user_data["title"],
                    "movie"
                )
            )

            movie_id = cur.lastrowid

            cur.execute("""
                INSERT INTO episodes
                (movie_id,season,episode,file_id)
                VALUES(?,?,?,?)
            """, (movie_id, 0, 0, file_id))

            con.commit()
            message = "✅ Film muvaffaqiyatli qo'shildi!"

            context.user_data.clear()

        else:
            cur.execute("""
                INSERT INTO episodes
                (movie_id,season,episode,file_id)
                VALUES(?,?,?,?)
            """, (
                context.user_data["movie_id"],
                context.user_data["season"],
                context.user_data["episode"],
                file_id
            ))

            con.commit()
            message = "✅ Serial qismi saqlandi!"

            context.user_data["admin_step"] = "again"

    except sqlite3.IntegrityError:
        message = "❌ Bu qism avval qo'shilgan."

    con.close()

    await update.message.reply_text(
        message,
        reply_markup=ReplyKeyboardRemove()
    )

    if kind == "series" and context.user_data.get("admin_step") == "again":
        await update.message.reply_text(
            "Yana qism qo'shasizmi?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    "➕ Yana qism qo'shish",
                    callback_data="add_more"
                )],
                [InlineKeyboardButton(
                    "✅ Yakunlash",
                    callback_data="add_finish"
                )]
            ])
        )
    else:
        await update.message.reply_text(
            "Admin panel:",
            reply_markup=admin_keyboard()
        )


# =====================================
# 9. KINOLAR RO'YXATI
# =====================================

async def show_movie_list(query):
    con = db()
    cur = con.cursor()

    cur.execute("""
        SELECT code, title, kind
        FROM movies
        ORDER BY id DESC
    """)

    rows = cur.fetchall()
    con.close()

    if not rows:
        await query.message.reply_text(
            "📋 Hozircha kinolar ro'yxati bo'sh."
        )
        return

    text = "📋 KINOLAR RO'YXATI\n\n"

    for index, (code, title, kind) in enumerate(rows, 1):
        icon = "📺" if kind == "series" else "🎬"
        text += (
            f"{index}. {icon} {title}\n"
            f"   🔢 Kod: {code}\n\n"
        )

    # Telegram xabar uzunligi chegarasidan oshmasligi uchun
    for i in range(0, len(text), 3500):
        await query.message.reply_text(text[i:i + 3500])


# =====================================
# 10. STATISTIKA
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

    con.close()

    await query.message.reply_text(
        "📊 Z E R O X Y  S T A T I S T I K A\n\n"
        f"🎬 Jami kino va seriallar: {movies}\n"
        f"🎞 Oddiy filmlar: {films}\n"
        f"📺 Seriallar: {series}\n"
        f"🎥 Videolar va qismlar: {videos}\n"
        f"👥 Foydalanuvchilar: {users}"
    )


# =====================================
# 11. QIDIRUV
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
# 12. SERIAL FASLLARI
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
# 13. VIDEO YUBORISH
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
        keyboard = None
    else:
        caption = f"🎬 {title}\n{season}-fasl {episode}-qism"

        buttons = []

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

        keyboard = InlineKeyboardMarkup(buttons)

    await context.bot.send_video(
        chat_id=query.message.chat_id,
        video=row[0],
        caption=caption,
        reply_markup=keyboard
    )


# =====================================
# 14. TUGMALAR
# =====================================

async def callbacks(update, context):
    query = update.callback_query
    await query.answer()

    data = query.data
    user_id = query.from_user.id

    # Obunani tekshirish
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

    # Admin tugmalari
    if data.startswith("admin_") or data.startswith("kind_") \
            or data in ("add_more", "add_finish"):
        if not is_admin(user_id):
            return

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
            "O'chiriladigan kino kodini yuboring:",
            reply_markup=cancel_keyboard()
        )
        return

    if data == "admin_stats":
        await show_stats(query)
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

    # Yana qism qo'shish
    if data == "add_more":
        context.user_data["admin_step"] = "season"

        await query.message.reply_text(
            "Keyingi qismning fasl raqamini yuboring:"
        )
        return

    # Serial qo'shishni tugatish
    if data == "add_finish":
        context.user_data.clear()

        await query.message.reply_text(
            "✅ Serial qo'shish yakunlandi."
        )
        await query.message.reply_text(
            "Admin panel:",
            reply_markup=admin_keyboard()
        )
        return

    # Kino tanlash
    if data.startswith("m:"):
        movie_id = int(data.split(":")[1])
        movie = get_movie(movie_id)

        if not movie:
            await query.message.reply_text("Kino topilmadi.")
            return

        if movie[3] == "movie":
            await send_episode(
                query, context, movie_id, 0, 0
            )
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


# =====================================
# 15. MATN VA VIDEO HANDLERLARI
# =====================================

async def text_handler(update, context):
    if await process_admin_text(update, context):
        return

    await search_movie(update, context)


# =====================================
# 16. BOTNI ISHGA TUSHIRISH
# =====================================

def main():
    init_db()

    if TOKEN == "BOT_TOKENINGIZNI_SHU_YERGA":
        print("Avval BOT TOKENINGIZNI kiriting!")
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

    print("Zeroxy Movie Bot ishga tushdi!")
    app.run_polling()


if __name__ == "__main__":
    main()

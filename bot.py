import asyncio, os, random, sqlite3
from datetime import date
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi. .env faylga BotFather tokenini yozing.")

db = sqlite3.connect("game_arena.db")
db.execute("""CREATE TABLE IF NOT EXISTS users(
 user_id INTEGER PRIMARY KEY, username TEXT, name TEXT, points INTEGER DEFAULT 0,
 wins INTEGER DEFAULT 0, played INTEGER DEFAULT 0, daily_date TEXT)""")
db.commit()

dp = Dispatcher()
games = {}
duels = {}

def menu():
    b = InlineKeyboardBuilder()
    for label, data in [
        ("🧠 Viktorina", "quiz"), ("🔢 Raqam topish", "number"),
        ("✊ Tosh-qaychi-qog‘oz", "rps"), ("🧩 Topishmoq", "riddle"),
        ("🎲 Zarar tashlash", "dice"), ("⚔️ 1 ga 1 duel", "duel"),
        ("🏆 TOP-10", "top"), ("👤 Profil", "profile"),
        ("🎁 Kunlik bonus", "daily")
    ]:
        b.button(text=label, callback_data=data)
    b.adjust(2, 2, 2, 1, 2)
    return b.as_markup()

def user_row(user):
    cur = db.execute("SELECT user_id, username, name, points, wins, played, daily_date FROM users WHERE user_id=?", (user.id,))
    row = cur.fetchone()
    if not row:
        db.execute("INSERT INTO users(user_id,username,name) VALUES(?,?,?)",
                   (user.id, user.username or "", user.full_name))
        db.commit()
        return user_row(user)
    db.execute("UPDATE users SET username=?, name=? WHERE user_id=?",
               (user.username or "", user.full_name, user.id))
    db.commit()
    return row

def add_result(uid, points, win=False):
    db.execute("UPDATE users SET points=MAX(0,points+?), played=played+1, wins=wins+? WHERE user_id=?",
               (points, int(win), uid))
    db.commit()

async def show_menu(message, edit=False):
    text = ("🎮 <b>GAME ARENA</b>\n\n"
            "Xush kelibsiz! O‘yinni tanlang, ball to‘plang va do‘stlaringiz bilan bellashing.\n\n"
            "⭐ Har bir g‘alaba sizga ball olib keladi.")
    if edit:
        await message.edit_text(text, reply_markup=menu(), parse_mode="HTML")
    else:
        await message.answer(text, reply_markup=menu(), parse_mode="HTML")

@dp.message(CommandStart())
async def start(message: Message):
    user_row(message.from_user)
    await show_menu(message)

@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer("Menyudan o‘yinni tanlang. /start — asosiy menyu.")

@dp.callback_query(F.data == "home")
async def home(c: CallbackQuery):
    await c.answer()
    await show_menu(c.message, edit=True)

@dp.callback_query(F.data == "profile")
async def profile(c: CallbackQuery):
    row = user_row(c.from_user)
    await c.answer()
    text = (f"👤 <b>{c.from_user.full_name}</b>\n\n"
            f"⭐ Ball: <b>{row[3]}</b>\n"
            f"🏆 G‘alabalar: <b>{row[4]}</b>\n"
            f"🎮 O‘yinlar: <b>{row[5]}</b>")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Menyu", callback_data="home")]])
    await c.message.edit_text(text, reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "top")
async def top(c: CallbackQuery):
    rows = db.execute("SELECT name,points,wins FROM users ORDER BY points DESC LIMIT 10").fetchall()
    lines = ["🏆 <b>TOP-10 O‘YINCHILAR</b>\n"]
    if not rows:
        lines.append("Hozircha reyting bo‘sh.")
    for i, (name, pts, wins) in enumerate(rows, 1):
        lines.append(f"{i}. {name} — ⭐ {pts} | 🏆 {wins}")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Menyu", callback_data="home")]])
    await c.answer()
    await c.message.edit_text("\n".join(lines), reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "daily")
async def daily(c: CallbackQuery):
    row = user_row(c.from_user)
    today = date.today().isoformat()
    if row[6] == today:
        msg = "Bugungi bonusni olib bo‘lgansiz. Ertaga yana keling! 🙂"
    else:
        db.execute("UPDATE users SET points=points+50,daily_date=? WHERE user_id=?", (today,c.from_user.id))
        db.commit()
        msg = "🎁 Tabriklaymiz! Hisobingizga 50 ball qo‘shildi."
    await c.answer()
    await c.message.edit_text(msg, reply_markup=InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ Menyu", callback_data="home")]]))

@dp.callback_query(F.data == "quiz")
async def quiz(c: CallbackQuery):
    q = random.choice([
        ("O‘zbekiston poytaxti qaysi?", ["Samarqand","Toshkent","Buxoro"], 1),
        ("Bir haftada necha kun bor?", ["5","6","7"], 2),
        ("Quyosh qaysi tomondan chiqadi?", ["Sharq","G‘arb","Shimol"], 0),
        ("2 × 8 nechiga teng?", ["14","16","18"], 1)])
    games[c.from_user.id] = ("quiz", q[2])
    b = InlineKeyboardBuilder()
    for i, option in enumerate(q[1]):
        b.button(text=option, callback_data=f"answer:{i}")
    b.adjust(1)
    b.row(InlineKeyboardButton(text="⬅️ Menyu", callback_data="home"))
    await c.answer()
    await c.message.edit_text("🧠 <b>Viktorina</b>\n\n" + q[0], reply_markup=b.as_markup(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("answer:"))
async def quiz_answer(c: CallbackQuery):
    game = games.pop(c.from_user.id, None)
    if not game or game[0] != "quiz":
        await c.answer("Avval yangi savol boshlang.", show_alert=True); return
    correct = int(c.data.split(":")[1]) == game[1]
    add_result(c.from_user.id, 10 if correct else 0, correct)
    await c.answer("To‘g‘ri! +10 ball 🎉" if correct else "Afsus, noto‘g‘ri javob.", show_alert=True)
    await show_menu(c.message, edit=True)

@dp.callback_query(F.data == "number")
async def number(c: CallbackQuery):
    n = random.randint(1, 5)
    games[c.from_user.id] = ("number", n)
    b = InlineKeyboardBuilder()
    for i in range(1,6): b.button(text=str(i), callback_data=f"guess:{i}")
    b.adjust(5)
    b.row(InlineKeyboardButton(text="⬅️ Menyu", callback_data="home"))
    await c.answer()
    await c.message.edit_text("🔢 1 dan 5 gacha yashirilgan raqamni toping!", reply_markup=b.as_markup())

@dp.callback_query(F.data.startswith("guess:"))
async def guess(c: CallbackQuery):
    game = games.pop(c.from_user.id, None)
    if not game or game[0] != "number":
        await c.answer("Yangi o‘yin boshlang.", show_alert=True); return
    win = int(c.data.split(":")[1]) == game[1]
    add_result(c.from_user.id, 15 if win else 0, win)
    await c.answer("Topdingiz! +15 ball 🎉" if win else f"Topolmadingiz. Javob: {game[1]}", show_alert=True)
    await show_menu(c.message, edit=True)

@dp.callback_query(F.data == "rps")
async def rps(c: CallbackQuery):
    b = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✊ Tosh", callback_data="rps:0"),
         InlineKeyboardButton(text="✋ Qog‘oz", callback_data="rps:1"),
         InlineKeyboardButton(text="✌️ Qaychi", callback_data="rps:2")],
        [InlineKeyboardButton(text="⬅️ Menyu", callback_data="home")]])
    await c.answer()
    await c.message.edit_text("✊ Tosh, qog‘oz yoki qaychini tanlang:", reply_markup=b)

@dp.callback_query(F.data.startswith("rps:"))
async def rps_play(c: CallbackQuery):
    yours = int(c.data.split(":")[1]); bot_choice = random.randrange(3)
    names = ["Tosh","Qog‘oz","Qaychi"]
    outcome = (yours - bot_choice) % 3
    win = outcome == 1
    draw = outcome == 0
    pts = 5 if win else (1 if draw else 0)
    add_result(c.from_user.id, pts, win)
    result = "Durang! +1 ball" if draw else ("Siz yutdingiz! +5 ball 🎉" if win else "Bot yutdi. Keyingi safar omad!")
    await c.answer()
    await c.message.edit_text(f"Siz: {names[yours]}\nBot: {names[bot_choice]}\n\n{result}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔁 Yana o‘ynash", callback_data="rps")],
            [InlineKeyboardButton(text="⬅️ Menyu", callback_data="home")]]))

@dp.callback_query(F.data == "dice")
async def dice(c: CallbackQuery):
    await c.answer()
    await c.message.answer_dice()
    await asyncio.sleep(3)
    await c.message.answer("🎲 Zarar tashlandi! Bu demo rejimda ball avtomatik berilmaydi.")
    await show_menu(c.message)

@dp.callback_query(F.data == "riddle")
async def riddle(c: CallbackQuery):
    q = ("Qanoti yo‘q uchadi, oyog‘i yo‘q qochadi. Bu nima?", ["Vaqt","Tosh","Daraxt"], 0)
    games[c.from_user.id] = ("riddle", q[2])
    b = InlineKeyboardBuilder()
    for i, a in enumerate(q[1]): b.button(text=a, callback_data=f"riddleans:{i}")
    b.adjust(1); b.row(InlineKeyboardButton(text="⬅️ Menyu", callback_data="home"))
    await c.answer()
    await c.message.edit_text("🧩 " + q[0], reply_markup=b.as_markup())

@dp.callback_query(F.data.startswith("riddleans:"))
async def riddle_answer(c: CallbackQuery):
    game = games.pop(c.from_user.id, None)
    if not game or game[0] != "riddle":
        await c.answer("Yangi topishmoq boshlang.", show_alert=True); return
    win = int(c.data.split(":")[1]) == game[1]
    add_result(c.from_user.id, 10 if win else 0, win)
    await c.answer("Barakalla! +10 ball" if win else "Bu safar topolmadingiz.", show_alert=True)
    await show_menu(c.message, edit=True)

@dp.callback_query(F.data == "duel")
async def duel(c: CallbackQuery):
    await c.answer()
    await c.message.edit_text(
        "⚔️ <b>1 ga 1 DUEL</b>\n\nDo‘stingizni duelga chaqirish uchun uning Telegram username’ini yuboring.\n"
        "Masalan: @username\n\nHozircha duel takliflari username orqali yaratiladigan keyingi bosqichga tayyorlanadi.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Menyu", callback_data="home")]]),
        parse_mode="HTML")

async def main():
    bot = Bot(TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
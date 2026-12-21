"""
Ehtimollik kalkulyatori + bankroll boti (Telegram).
Bot bashorat yoki signal BERMAYDI: faqat matematik hisob-kitob va pul nazorati.

Ishga tushirish:
  pip install "python-telegram-bot==21.6"
  export BOT_TOKEN="BotFather bergan token"     (yoki .env faylga yozing)
  python bot.py
"""
import os, json, logging, hmac, tempfile, html
from datetime import date

from telegram import Update, InlineKeyboardButton as Btn, InlineKeyboardMarkup as Markup
from telegram.error import BadRequest
from telegram.ext import (Application, CommandHandler, CallbackQueryHandler,
                          MessageHandler, ContextTypes, filters)


def _load_env(path):
    """Oddiy .env o'qigich (qo'shimcha kutubxona kerak emas)."""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except FileNotFoundError:
        pass


_load_env(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# ---------------------------------------------------------------- sozlamalar
TOKEN = os.environ["BOT_TOKEN"]                       # token kodga yozilmaydi
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "onyettiyosh").lower().lstrip("@")
PASSWORD = os.environ.get("BOT_PASSWORD", "SIGNALTOPARBOTMAN")
MAX_USERS = 5
MAX_ATTEMPTS = 3
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
log = logging.getLogger("bot")


# ---------------------------------------------------------------- saqlash
def load():
    try:
        with open(DB_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        d = {}
    d.setdefault("admin_id", None)
    d.setdefault("users", {})     # uid -> ism
    d.setdefault("pending", {})   # uid -> ism
    d.setdefault("bank", {})      # uid -> {"limit": int, "rec": [[sana, summa], ...]}
    return d


def save():
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(DB_FILE))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(DB, f, ensure_ascii=False, indent=1)
    os.replace(tmp, DB_FILE)


DB = load()


def money(n):
    return f"{int(n):,}".replace(",", " ")


def esc(s):
    return html.escape(str(s))


# ---------------------------------------------------------------- rollar
def is_admin(user):
    if not user or (user.username or "").lower() != ADMIN_USERNAME:
        return False
    if DB["admin_id"] is None:
        DB["admin_id"] = user.id
        save()
    return DB["admin_id"] == user.id


def role(user):
    if is_admin(user):
        return "admin"
    if str(user.id) in DB["users"]:
        return "user"
    return None


# ---------------------------------------------------------------- tugmalar
def kb(rows):
    return Markup([[Btn(t, callback_data=d) for t, d in row] for row in rows])


BACK = [("⬅️ Ortga", "menu")]


def main_menu(admin):
    rows = [
        [("🍎 Apple of Fortune", "apple"), ("✈️ Aviator", "avi")],
        [("🤠 Wild West", "wild"), ("💰 Bankroll", "bank")],
        [("🆔 Mening ID raqamim", "myid"), ("ℹ️ Yordam", "help")],
    ]
    if admin:
        rows.append([("🛠 Admin panel", "admin")])
    return kb(rows)


async def show(q, text, markup):
    try:
        await q.edit_message_text(text, reply_markup=markup, parse_mode="HTML")
    except BadRequest as e:
        if "not modified" not in str(e).lower():
            raise


# ---------------------------------------------------------------- matnlar
WELCOME = ("Assalomu aleykum hurmatli foydalanuvchi, botdan foydalanish uchun "
           "kerakli parolni kiriting")

ABOUT = ("ℹ️ Bu bot <b>bashorat va signal bermaydi</b>. Bunday o'yinlar tasodifiy raqam "
         "generatori bilan ishlaydi, natijani oldindan bilib bo'lmaydi. Bot faqat "
         "ehtimollik va pul hisobini ko'rsatadi.")

HELP = ("ℹ️ <b>Yordam</b>\n\n"
        "🍎 <b>Apple of Fortune</b>: omon qolish ehtimoli va adolatli koeffitsient\n"
        "✈️ <b>Aviator</b>: tanlangan x ga yetish ehtimoli\n"
        "🤠 <b>Wild West</b>: o'rtacha yo'qotish (RTP bo'yicha)\n"
        "💰 <b>Bankroll</b>: yutuq/yutqazishni yozish va kunlik limit\n"
        "🆔 <b>ID</b>: Telegram ID raqamingiz\n\n"
        "Buyruqlar: /start, /id, /help, /cancel")


def menu_text(user):
    return (f"Hurmatli <b>{esc(user.first_name)}</b>, qaysi hisob-kitobni ko'ramiz?\n"
            f"Marhamat, pastdan tanlang.\n\n{ABOUT}")


def id_text(user, r):
    uname = f"@{esc(user.username)}" if user.username else "yo'q"
    holat = "Admin" if r == "admin" else "Foydalanuvchi"
    return (f"🆔 <b>Sizning ma'lumotlaringiz</b>\n\n"
            f"ID: <code>{user.id}</code>\n"
            f"Ism: {esc(user.full_name)}\n"
            f"Username: {uname}\n"
            f"Holat: {holat}")


def apple_text(bad, steps):
    n = 5
    p = ((n - bad) / n) ** steps
    fair = 1 / p
    return (f"🍎 <b>Apple of Fortune</b>\n"
            f"Qatorda {n} katak, {bad} tasi xavfli, {steps} qadam.\n\n"
            f"Omon qolish ehtimoli: <b>{p*100:.2f}%</b>\n"
            f"Adolatli koeffitsient: <b>{fair:.2f}x</b>\n"
            f"Yutqazish ehtimoli: <b>{(1-p)*100:.2f}%</b>\n\n"
            "Haqiqiy o'yin odatda adolatli koeffitsientdan <b>past</b> to'laydi, farq "
            "o'yin foydasi. Har bir raund mustaqil: oldingi natijalar keyingisini "
            "oldindan aytib bermaydi.")


def avi_text(x, rtp=0.97):
    p = rtp / x
    return (f"✈️ <b>Aviator</b> (taxminiy RTP {rtp*100:.0f}%)\n\n"
            f"Samolyot {x}x gacha yetib borish ehtimoli: <b>{p*100:.1f}%</b>\n"
            f"Oldin uchib ketish ehtimoli: <b>{(1-p)*100:.1f}%</b>\n\n"
            f"Qaysi x ni tanlamang, kutilgan natija bir xil: har 100 000 so'm "
            f"tikishdan o'rtacha ~{money(rtp*100000)} so'm qaytadi, "
            f"~{money((1-rtp)*100000)} so'm yo'qoladi.")


def wild_text(rtp):
    loss = (1 - rtp) * 1_000_000
    return (f"🤠 <b>Wild West (slot)</b> RTP {rtp*100:.0f}%\n\n"
            f"Jami 1 000 000 so'm tikilganda o'rtacha ~<b>{money(loss)} so'm</b> yo'qoladi. "
            "Slot natijasi har aylanishda tasodifiy; qachon yutuq tushishini "
            "hech narsa bashorat qila olmaydi.")


def bank_text(bank):
    today = str(date.today())
    t = sum(a for d, a in bank["rec"] if d == today)
    total = sum(a for _, a in bank["rec"])
    lim = bank["limit"]
    s = (f"💰 <b>Bankroll</b>\nBugun: <b>{'+' if t >= 0 else ''}{money(t)}</b> so'm\n"
         f"Jami: <b>{'+' if total >= 0 else ''}{money(total)}</b> so'm\n"
         f"Kunlik yo'qotish limiti: {money(lim) if lim else 'qo`yilmagan'}")
    last = bank["rec"][-5:]
    if last:
        s += "\n\nOxirgi yozuvlar:\n" + "\n".join(
            f"{d}: {'+' if a >= 0 else ''}{money(a)}" for d, a in reversed(last))
    if lim and t <= -lim:
        s += "\n\n🛑 <b>Limitga yetdingiz. Bugun to'xtang.</b>"
    return s


def bank_kb():
    return kb([[("➕ Natija yozish", "bank_add"), ("🎯 Limit", "bank_limit")],
               [("🗑 Tozalash", "bank_reset")], BACK])


# ---------------------------------------------------------------- buyruqlar
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    r = role(u)
    if r:
        ctx.user_data.clear()
        await update.message.reply_text(menu_text(u), reply_markup=main_menu(r == "admin"),
                                        parse_mode="HTML")
        return
    # joylar to'lgan bo'lsa - javob bermaymiz
    if len(DB["users"]) + len(DB["pending"]) >= MAX_USERS and str(u.id) not in DB["pending"]:
        return
    if str(u.id) in DB["pending"]:
        await update.message.reply_text("⏳ Admin tasdig'ini kuting.")
        return
    if ctx.user_data.get("locked"):
        return
    ctx.user_data["stage"] = "password"
    ctx.user_data["tries"] = 0
    await update.message.reply_text(WELCOME)


async def cmd_id(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    r = role(u)
    if r:
        await update.message.reply_text(id_text(u, r), parse_mode="HTML",
                                        reply_markup=kb([BACK]))


async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if role(update.effective_user):
        await update.message.reply_text(HELP, parse_mode="HTML", reply_markup=kb([BACK]))


async def cmd_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    r = role(u)
    if r:
        ctx.user_data.pop("await", None)
        await update.message.reply_text("Bekor qilindi.", reply_markup=main_menu(r == "admin"))


# ---------------------------------------------------------------- matn
async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    txt = (update.message.text or "").strip()
    r = role(u)

    if r is None:
        if ctx.user_data.get("stage") == "password" and not ctx.user_data.get("locked"):
            await check_password(update, ctx, txt)
        return  # begonalarga javob yo'q

    aw = ctx.user_data.pop("await", None)
    uid = str(u.id)

    if aw == "broadcast" and r == "admin":
        sent = 0
        for t in list(DB["users"]):
            try:
                await ctx.bot.send_message(int(t), f"📢 <b>Admin xabari</b>\n\n{esc(txt)}",
                                           parse_mode="HTML")
                sent += 1
            except Exception:
                pass
        await update.message.reply_text(f"✅ {sent}/{len(DB['users'])} ta foydalanuvchiga yuborildi.",
                                        reply_markup=kb([[("⬅️ Admin panel", "admin")]]))
        return

    if aw in ("bank_add", "bank_limit"):
        bank = DB["bank"].setdefault(uid, {"limit": 0, "rec": []})
        try:
            val = int(txt.replace(" ", "").replace(",", ""))
        except ValueError:
            ctx.user_data["await"] = aw
            await update.message.reply_text("Faqat butun son yozing. Masalan: -50000 (bekor: /cancel)")
            return
        if aw == "bank_add":
            bank["rec"].append([str(date.today()), val])
            bank["rec"] = bank["rec"][-500:]
            save()
            msg = f"✅ Yozildi: {'+' if val >= 0 else ''}{money(val)} so'm\n\n" + bank_text(bank)
        else:
            bank["limit"] = abs(val)
            save()
            msg = f"✅ Kunlik yo'qotish limiti: {money(abs(val))} so'm\n\n" + bank_text(bank)
        await update.message.reply_text(msg, reply_markup=bank_kb(), parse_mode="HTML")
    else:
        await update.message.reply_text("Menyu uchun /start bosing.")


async def check_password(update, ctx, txt):
    u = update.effective_user
    try:
        await update.message.delete()  # parol chatda qolmasin
    except Exception:
        pass
    if not hmac.compare_digest(txt.encode(), PASSWORD.encode()):
        ctx.user_data["tries"] = ctx.user_data.get("tries", 0) + 1
        if ctx.user_data["tries"] >= MAX_ATTEMPTS:
            ctx.user_data["locked"] = True
            ctx.user_data.pop("stage", None)
            return
        await ctx.bot.send_message(u.id, "❌ Parol noto'g'ri. Qayta kiriting.")
        return

    ctx.user_data.pop("stage", None)
    if len(DB["users"]) + len(DB["pending"]) >= MAX_USERS:
        return
    if DB["admin_id"] is None:
        await ctx.bot.send_message(u.id, "Admin hozircha mavjud emas. Keyinroq urinib ko'ring.")
        return
    name = u.full_name + (f" @{u.username}" if u.username else "")
    DB["pending"][str(u.id)] = name
    save()
    await ctx.bot.send_message(u.id, "✅ Parol to'g'ri. 2-bosqich: admin tasdig'ini kuting.")
    await ctx.bot.send_message(
        DB["admin_id"], f"🔐 Yangi so'rov:\n{esc(name)}\nID: <code>{u.id}</code>",
        reply_markup=kb([[("✅ Ruxsat", f"ok:{u.id}"), ("❌ Rad", f"no:{u.id}")]]),
        parse_mode="HTML")


# ---------------------------------------------------------------- tugmalar
async def on_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    u = q.from_user
    r = role(u)
    d = q.data
    await q.answer()
    if r is None:
        return
    admin = r == "admin"
    uid = str(u.id)

    if d == "menu":
        ctx.user_data.pop("await", None)
        await show(q, menu_text(u), main_menu(admin))

    elif d == "myid":
        await show(q, id_text(u, r), kb([BACK]))
    elif d == "help":
        await show(q, HELP, kb([BACK]))

    elif d == "apple":
        rows = [[(f"{b} ta xavfli", f"ab:{b}") for b in (1, 2)],
                [(f"{b} ta xavfli", f"ab:{b}") for b in (3, 4)], BACK]
        await show(q, "🍎 <b>Apple of Fortune</b>\nQatorda 5 katak. Nechta xavfli katak bor?", kb(rows))
    elif d.startswith("ab:"):
        b = d.split(":")[1]
        rows = [[(str(k), f"ak:{b}:{k}") for k in (1, 2, 3, 4)],
                [(str(k), f"ak:{b}:{k}") for k in (5, 6, 7, 8)],
                [("⬅️ Ortga", "apple")]]
        await show(q, "Nechta qadam (qator) o'tmoqchisiz?", kb(rows))
    elif d.startswith("ak:"):
        _, b, k = d.split(":")
        await show(q, apple_text(int(b), int(k)), kb([[("⬅️ Ortga", f"ab:{b}")], BACK]))

    elif d == "avi":
        xs = [1.5, 2, 3, 5, 10, 20]
        rows = [[(f"{x}x", f"ax:{x}") for x in xs[:3]], [(f"{x}x", f"ax:{x}") for x in xs[3:]], BACK]
        await show(q, "✈️ <b>Aviator</b>\nQaysi koeffitsient uchun ehtimolni ko'rmoqchisiz?", kb(rows))
    elif d.startswith("ax:"):
        await show(q, avi_text(float(d.split(":")[1])), kb([[("⬅️ Ortga", "avi")], BACK]))

    elif d == "wild":
        rows = [[("RTP 94%", "wr:0.94"), ("RTP 96%", "wr:0.96"), ("RTP 97%", "wr:0.97")], BACK]
        await show(q, "🤠 <b>Wild West</b>\nSlot RTP qiymatini tanlang (o'yin qoidalarida yozilgan bo'ladi):", kb(rows))
    elif d.startswith("wr:"):
        await show(q, wild_text(float(d.split(":")[1])), kb([[("⬅️ Ortga", "wild")], BACK]))

    elif d == "bank":
        bank = DB["bank"].setdefault(uid, {"limit": 0, "rec": []})
        await show(q, bank_text(bank), bank_kb())
    elif d == "bank_add":
        ctx.user_data["await"] = "bank_add"
        await show(q, "Natijani yozing: yutuq <code>+50000</code>, yutqazish <code>-30000</code>",
                   kb([[("⬅️ Ortga", "bank")]]))
    elif d == "bank_limit":
        ctx.user_data["await"] = "bank_limit"
        await show(q, "Kunlik maksimal yo'qotish summasini yozing (masalan <code>100000</code>):",
                   kb([[("⬅️ Ortga", "bank")]]))
    elif d == "bank_reset":
        DB["bank"][uid] = {"limit": 0, "rec": []}
        save()
        await show(q, "Tozalandi.\n\n" + bank_text(DB["bank"][uid]), bank_kb())

    # ---- admin
    elif d == "admin" and admin:
        ctx.user_data.pop("await", None)
        await show(q, f"🛠 <b>Admin panel</b>\nFoydalanuvchilar: {len(DB['users'])}/{MAX_USERS}\n"
                      f"Kutayotganlar: {len(DB['pending'])}",
                   kb([[("👥 Foydalanuvchilar", "a_users"), ("⏳ So'rovlar", "a_pend")],
                       [("📢 Xabar yuborish", "a_bc")], BACK]))
    elif d == "a_bc" and admin:
        ctx.user_data["await"] = "broadcast"
        await show(q, "Barcha foydalanuvchilarga yuboriladigan xabarni yozing (bekor: /cancel):",
                   kb([[("⬅️ Ortga", "admin")]]))
    elif d == "a_users" and admin:
        rows = [[(f"🗑 {n[:25]}", f"del:{i}")] for i, n in DB["users"].items()]
        await show(q, "👥 O'chirish uchun bosing:" if rows else "Foydalanuvchi yo'q.",
                   kb(rows + [[("⬅️ Ortga", "admin")]]))
    elif d == "a_pend" and admin:
        rows = [[(f"✅ {n[:18]}", f"ok:{i}"), ("❌", f"no:{i}")] for i, n in DB["pending"].items()]
        await show(q, "⏳ So'rovlar:" if rows else "So'rov yo'q.", kb(rows + [[("⬅️ Ortga", "admin")]]))
    elif d.startswith("del:") and admin:
        DB["users"].pop(d.split(":")[1], None)
        save()
        rows = [[(f"🗑 {n[:25]}", f"del:{i}")] for i, n in DB["users"].items()]
        await show(q, "O'chirildi." if rows else "Foydalanuvchi qolmadi.", kb(rows + [[("⬅️ Ortga", "admin")]]))
    elif d.startswith("ok:") and admin:
        t = d.split(":")[1]
        name = DB["pending"].pop(t, None)
        if name and len(DB["users"]) < MAX_USERS:
            DB["users"][t] = name
            save()
            await ctx.bot.send_message(int(t), "✅ Tasdiqlandi! /start bosing.")
            await show(q, f"✅ Ruxsat berildi: {esc(name)}", kb([[("⬅️ Ortga", "admin")]]))
        else:
            save()
            await show(q, "So'rov topilmadi yoki joy yo'q.", kb([[("⬅️ Ortga", "admin")]]))
    elif d.startswith("no:") and admin:
        t = d.split(":")[1]
        DB["pending"].pop(t, None)
        save()
        await show(q, "❌ Rad etildi.", kb([[("⬅️ Ortga", "admin")]]))


async def on_error(update, ctx):
    log.error("Xatolik", exc_info=ctx.error)


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    app.add_handler(CallbackQueryHandler(on_cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, on_text))
    app.add_error_handler(on_error)
    log.info("Bot ishga tushdi")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()

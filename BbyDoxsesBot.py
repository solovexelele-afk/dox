import logging
import asyncio
from datetime import datetime, timedelta
from telegram import ReplyKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = "8248352192:AAEM7860eRj1V_TKgAw8QIrlCcE_C9GOAlY"
ADMIN_ID = 6388236836

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("BbyDoxses")

MENU_KEYS = [
    ["🛰 SnOS", "📕 Doxs"],
    ["👤 Профиль", "⭐ Подписки"],
    ["🎟 Промокод", "⚙ Админ"]
]
reply_menu = ReplyKeyboardMarkup(MENU_KEYS, resize_keyboard=True)

# ===== "База" =====
SUBSCRIPTIONS = {}   # user_id: expiration_datetime
OWNER_SUBS = set()
PROMOCODES = {"FREEVIP": timedelta(days=1)}  # любой timedelta
USER_STATS = {}
HISTORY = []

def is_valid_user(text: str) -> bool:
    return text.startswith("@") or text.isdigit()

async def safe_delete(bot, chat_id, message_id):
    try:
        if message_id:
            await bot.delete_message(chat_id, message_id)
    except Exception as e:
        logger.debug(f"Не удалось удалить сообщение {message_id} в {chat_id}: {e}")

async def clear_old(context, chat_id):
    msgs = context.user_data.get("last_bot_messages", [])
    for m in msgs:
        await safe_delete(context.bot, chat_id, m)
    context.user_data["last_bot_messages"] = []

async def send(update, context, text):
    chat_id = update.effective_chat.id
    await clear_old(context, chat_id)
    msg = await context.bot.send_message(chat_id, text, reply_markup=reply_menu, parse_mode="Markdown")
    context.user_data["last_bot_messages"].append(msg.message_id)
    return msg

async def send_raw(context, chat_id, text):
    msg = await context.bot.send_message(chat_id, text, parse_mode="Markdown")
    context.user_data["last_bot_messages"].append(msg.message_id)
    return msg

# ===== СТАРТ =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    context.user_data["last_bot_messages"] = []
    USER_STATS.setdefault(uid, {"snos":0, "doxs":0})
    if uid == ADMIN_ID:
        OWNER_SUBS.add(uid)
    logger.info(f"[START] {uid} запустил бота")
    try: await safe_delete(context.bot, update.effective_chat.id, update.message.message_id)
    except: pass
    await send(update, context,
        "✨ *Добро пожаловать в BbyDoxses!* ✨\n"
        "Выберите пункт меню."
    )

# ===== ПРОФИЛЬ =====
async def profile(update: Update, ctx):
    uid = update.effective_user.id
    uname = update.effective_user.username or "не указан"
    sub_exp = SUBSCRIPTIONS.get(uid)
    sub = "⭐ Активна" if sub_exp and sub_exp > datetime.now() else "❌ Нет"
    sn = USER_STATS[uid]["snos"]
    dx = USER_STATS[uid]["doxs"]
    owner = "👑 OWNER" if uid in OWNER_SUBS else ""
    text = f"""
👤 *Профиль BbyDoxses* {owner}
━━━━━━━━━━━━
🆔 ID: `{uid}`
🔗 Username: @{uname}

⭐ Подписка: {sub}
📆 Истекает: {sub_exp.strftime("%Y-%m-%d %H:%M") if sub_exp else "—"}

📊 SnOS: {sn}
📁 Doxs: {dx}
"""
    await send(update, ctx, text)

# ===== ПОДПИСКИ =====
async def subscriptions(update: Update, ctx):
    uid = update.effective_user.id
    sub_exp = SUBSCRIPTIONS.get(uid)
    sub = "🟢 Активна" if sub_exp and sub_exp > datetime.now() else "🔴 Не активна"
    text = f"⭐ *Подписка*\nСтатус: {sub}\nИстекает: {sub_exp.strftime('%Y-%m-%d %H:%M') if sub_exp else '—'}\nДля активации используйте промокод."
    await send(update, ctx, text)

# ===== ПРОМОКОД =====
async def promo(update: Update, ctx):
    ctx.user_data["awaiting"] = "promo"
    await send_raw(ctx, update.effective_chat.id, "Введите промокод и время (например: FREEVIP 1d / 2h / 30m):")

def parse_timedelta(s):
    """Парсит '1d', '2h', '30m' в timedelta"""
    if s.endswith("d"): return timedelta(days=int(s[:-1]))
    if s.endswith("h"): return timedelta(hours=int(s[:-1]))
    if s.endswith("m"): return timedelta(minutes=int(s[:-1]))
    return timedelta(days=int(s))  # по умолчанию дни

# ===== АДМИН ПАНЕЛЬ =====
async def admin(update: Update, ctx):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await send(update, ctx, "⛔ Только админ может использовать панель.")
        return
    text = (
        "⚙ *Админ Панель*\n"
        "Команды:\n"
        "• addsub <id> <1d/2h/30m> — выдать подписку\n"
        "• delsub <id> — убрать подписку\n"
        "• addcode <код> <1d/2h/30m> — создать промокод\n"
        "• stats — статистика\n"
        "• history — последние действия\n"
    )
    ctx.user_data["awaiting"] = "admin"
    await send(update, ctx, text)

# ===== SNOS/DOXS =====
async def try_start_process(update, ctx, mode):
    uid = update.effective_user.id
    if uid not in OWNER_SUBS:
        sub_exp = SUBSCRIPTIONS.get(uid)
        if not sub_exp or sub_exp < datetime.now():
            return await send(update, ctx, "🔒 Для доступа нужна подписка ⭐")
    ctx.user_data["awaiting"] = mode
    await send_raw(ctx, update.effective_chat.id, "Введите username / ID:")

async def handle_menu(update: Update, ctx):
    text = update.message.text.lower().strip()
    uid = update.effective_user.id
    USER_STATS.setdefault(uid, {"snos":0, "doxs":0})
    if text == "🛰 snos": return await try_start_process(update, ctx, "snos")
    if text == "📕 doxs": return await try_start_process(update, ctx, "doxs")
    if text == "👤 профиль": return await profile(update, ctx)
    if text == "⭐ подписки": return await subscriptions(update, ctx)
    if text == "🎟 промокод": return await promo(update, ctx)
    if text == "⚙ админ": return await admin(update, ctx)
    if "awaiting" in ctx.user_data: return await handle_input(update, ctx)
    await send(update, ctx, "Выберите действие из меню.")

# ===== ОБРАБОТКА INPUT =====
async def handle_input(update: Update, ctx):
    mode = ctx.user_data.get("awaiting")
    inp = update.message.text.strip()
    uid = update.effective_user.id
    chat_id = update.effective_chat.id
    await safe_delete(ctx.bot, chat_id, update.message.message_id)

    # ПРОМОКОД
    if mode == "promo":
        parts = inp.split()
        code = parts[0]
        time_str = parts[1] if len(parts) > 1 else "1d"
        delta = parse_timedelta(time_str)
        if code in PROMOCODES:
            SUBSCRIPTIONS[uid] = datetime.now() + delta
            HISTORY.append((uid,"Промокод",code))
            logger.info(f"[PROMO] User {uid} активировал промокод {code} на {delta}")
            await send_raw(ctx, chat_id, f"🎉 Подписка активирована на {time_str}")
        else:
            await send_raw(ctx, chat_id, "❌ Неверный промокод")
        ctx.user_data.pop("awaiting", None)
        return

    # ADMIN INPUT
    if mode == "admin":
        parts = inp.split()
        if len(parts) >= 1:
            cmd = parts[0]
            if cmd == "addsub" and len(parts) >= 3:
                sub_id = int(parts[1])
                delta = parse_timedelta(parts[2])
                SUBSCRIPTIONS[sub_id] = datetime.now() + delta
                HISTORY.append((uid,"addsub",sub_id))
                await send_raw(ctx, chat_id, f"✔ Подписка выдана {sub_id} на {parts[2]}")
            elif cmd == "delsub" and len(parts) >= 2:
                sub_id = int(parts[1])
                SUBSCRIPTIONS[sub_id] = None
                HISTORY.append((uid,"delsub",sub_id))
                await send_raw(ctx, chat_id, f"✖ Подписка удалена у {sub_id}")
            elif cmd == "addcode" and len(parts) >= 3:
                code = parts[1]
                delta = parse_timedelta(parts[2])
                PROMOCODES[code] = delta
                HISTORY.append((uid,"addcode",code))
                await send_raw(ctx, chat_id, f"➕ Промокод {code} добавлен на {parts[2]}")
            elif cmd == "stats":
                total_users = len(USER_STATS)
                active_subs = sum(1 for s in SUBSCRIPTIONS.values() if s and s > datetime.now())
                total_snos = sum(v["snos"] for v in USER_STATS.values())
                total_doxs = sum(v["doxs"] for v in USER_STATS.values())
                await send_raw(ctx, chat_id, f"📊 Пользователи: {total_users}\n🟢 Активные: {active_subs}\n🛰 SnOS: {total_snos}\n📕 Doxs: {total_doxs}")
            elif cmd == "history":
                last_actions = HISTORY[-20:]
                lines = [f"{u} — {a} ({t})" for u,a,t in last_actions]
                await send_raw(ctx, chat_id, "📝 Последние действия:\n" + ("\n".join(lines) if lines else "Нет записей"))
        ctx.user_data.pop("awaiting", None)
        return

    # SNOS / Doxs
    if not is_valid_user(inp):
        return await send_raw(ctx, chat_id, "❗ Неверный формат (@username или ID).")
    steps = ["✨ Подготовка...","🔍 Анализ...","📡 Обработка...","⌛ Финализация..."]
    await clear_old(ctx, chat_id)
    for s in steps:
        msg = await send_raw(ctx, chat_id, s)
        await asyncio.sleep(6)
        await safe_delete(ctx.bot, chat_id, msg.message_id)

    if mode == "snos":
        USER_STATS[uid]["snos"] += 1
        HISTORY.append((uid,"SnOS",inp))
        await send_raw(ctx, chat_id, f"🛰 SnOS\nОбъект: {inp}\n⚠ Доступ отключён (демо)")
    else:
        USER_STATS[uid]["doxs"] += 1
        HISTORY.append((uid,"Doxs",inp))
        await send_raw(ctx, chat_id, f"📕 Doxs\nОбъект: {inp}\n⚠ Доступ отключён (демо)")

# ===== СТАРТ БОТА =====
def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu))
    app.run_polling()

if __name__ == "__main__":
    main()

import telebot, razorpay, json, os, uuid, time, random, logging
from telebot import types
from datetime import datetime, timedelta

# --- PRO LOGGING (Railway Logs mein error dikhayega) ---
logging.basicConfig(level=logging.INFO)

# --- CONFIG ---
TOKEN = "8605579853:AAGQMIxX30j93GPpH7RnDlBrGvU_ieur7wA"
RZP_ID = "rzp_test_SR49M7WzYgNEca"
RZP_SEC = "nQK3qocixBFneDLbn5uHMb5y"
ADMIN_ID = 7004552573
DB_FILE = "army_final_db.json"

bot = telebot.TeleBot(TOKEN, threaded=True, num_threads=10)
rzp = razorpay.Client(auth=(RZP_ID, RZP_SEC))

# --- DATABASE ENGINE (Safe Load/Save) ---
def load_db():
    try:
        if not os.path.exists(DB_FILE):
            return {"users": {}, "coupons": {"1Basic": [], "2Basic": [], "5Basic": []}, "orders": {}}
        with open(DB_FILE, 'r') as f: return json.load(f)
    except: return {"users": {}, "coupons": {"1Basic": [], "2Basic": [], "5Basic": []}, "orders": {}}

def save_db(data):
    with open(DB_FILE, 'w') as f: json.dump(data, f, indent=4)

# --- MAIN MENU ---
def main_menu_kb():
    mk = types.InlineKeyboardMarkup(row_width=2)
    mk.add(types.InlineKeyboardButton("🛍️ SHOP", callback_data="shop"),
           types.InlineKeyboardButton("📊 STOCK", callback_data="stock"))
    mk.add(types.InlineKeyboardButton("👥 REFER", callback_data="refer"),
           types.InlineKeyboardButton("📜 HISTORY", callback_data="history"))
    mk.add(types.InlineKeyboardButton("💰 REDEEM", callback_data="redeem"),
           types.InlineKeyboardButton("🎡 SPIN", callback_data="spin_info"))
    mk.add(types.InlineKeyboardButton("👨‍💻 ADMIN", url="https://t.me/INPUT03"))
    return mk

@bot.message_handler(commands=['start'])
def start(m):
    uid = str(m.chat.id); db = load_db()
    if uid not in db['users']:
        db['users'][uid] = {"coins": 0, "history": [], "last_spin": "", "active_discount": None}
        save_db(db)
    bot.send_message(uid, "🔱 **INPUT ARMY - GLORY SHOP PRO**\n\nChoose an option:", reply_markup=main_menu_kb(), parse_mode="Markdown")

# --- SPIN & DISCOUNT LOGIC (24H VALIDITY) ---
@bot.callback_query_handler(func=lambda c: c.data == "spin_info")
def spin_info(c):
    bot.edit_message_text("🎡 **DAILY SPIN**\n\nRewards: 5-20 Coins or 3-7% Discount!\n*(Discounts valid for 24h only)*", 
                          c.message.chat.id, c.message.id, reply_markup=types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("🌀 SPIN NOW", callback_data="do_spin")), parse_mode="Markdown")

@bot.callback_query_handler(func=lambda c: c.data == "do_spin")
def spin_run(c):
    uid = str(c.message.chat.id); db = load_db()
    today = datetime.now().strftime("%Y-%m-%d")
    
    if db['users'][uid].get('last_spin') == today:
        bot.answer_callback_query(c.id, "❌ Aaj ka spin ho gaya!", show_alert=True)
        return

    # Animation
    bot.edit_message_text("🎡 Spinning... [ ⏳ ]", uid, c.message.id)
    time.sleep(1)
    
    rewards = [("5 Coins", "c5"), ("10 Coins", "c10"), ("20 Coins", "c20"), ("3% OFF", "d3"), ("5% OFF", "d5"), ("7% OFF", "d7"), ("Try Again", "x")]
    res_name, res_id = random.choice(rewards)
    
    db['users'][uid]['last_spin'] = today
    if res_id.startswith("c"):
        db['users'][uid]['coins'] += int(res_id[1:])
    elif res_id.startswith("d"):
        # Discount validity check
        expiry = (datetime.now() + timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
        db['users'][uid]['active_discount'] = {"val": int(res_id[1:]), "exp": expiry}

    save_db(db)
    bot.edit_message_text(f"🎡 **RESULT:** {res_name}!\n\nCheck your next purchase for benefits.", uid, c.message.id, reply_markup=main_menu_kb(), parse_mode="Markdown")

# --- SHOP & AUTO-VERIFY ---
@bot.callback_query_handler(func=lambda c: c.data == "shop")
def shop(c):
    mk = types.InlineKeyboardMarkup(row_width=1)
    for n, p in [('1Basic', 90), ('2Basic', 170), ('5Basic', 400)]:
        mk.add(types.InlineKeyboardButton(f"🛒 {n} - ₹{p}", callback_data=f"buy|{n}|{p}"))
    mk.add(types.InlineKeyboardButton("🔙 BACK", callback_data="home"))
    bot.edit_message_text("🛒 **SELECT YOUR PLAN:**", c.message.chat.id, c.message.id, reply_markup=mk, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda c: c.data.startswith("buy|"))
def process_buy(c):
    uid = str(c.message.chat.id); _, cat, price = c.data.split("|"); db = load_db()
    final_price = int(price)
    
    # Apply 24h Discount if valid
    disc = db['users'][uid].get('active_discount')
    if disc:
        if datetime.now() < datetime.strptime(disc['exp'], "%Y-%m-%d %H:%M:%S"):
            final_price -= (final_price * disc['val']) // 100
        else:
            db['users'][uid]['active_discount'] = None
            save_db(db)

    oid = f"IA-{uuid.uuid4().hex[:5].upper()}"
    try:
        link = rzp.payment_link.create({"amount": final_price*100, "currency": "INR", "description": f"Order {oid}"})
        db['users'][uid]['history'].append({"oid": oid, "amt": final_price, "status": "⏳ PENDING", "date": datetime.now().strftime("%d/%b %H:%M")})
        db['orders'][link['id']] = {"uid": uid, "oid": oid, "cat": cat}
        save_db(db)
        
        mk = types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("💳 PAY NOW", url=link['short_url']))
        mk.add(types.InlineKeyboardButton("✅ VERIFY", callback_data=f"chk|{link['id']}"))
        bot.send_message(uid, f"🆔 **ORDER ID:** `{oid}`\n💰 **PRICE:** ₹{final_price}\n\nPay karke Verify dabayein.", reply_markup=mk, parse_mode="Markdown")
    except: bot.send_message(uid, "❌ RZP Key Error!")

@bot.callback_query_handler(func=lambda c: c.data == "history")
def show_history(c):
    db = load_db(); h = db['users'][str(c.message.chat.id)].get('history', [])
    txt = "📜 **YOUR ORDER HISTORY:**\n\n" + ("\n".join([f"🆔 `{i['oid']}` | {i['status']} | ₹{i['amt']}" for i in h[-10:]]) if h else "No orders yet.")
    bot.edit_message_text(txt, c.message.chat.id, c.message.id, reply_markup=main_menu_kb(), parse_mode="Markdown")

@bot.callback_query_handler(func=lambda c: c.data == "home")
def go_home(c):
    bot.edit_message_text("🔱 **MAIN MENU**", c.message.chat.id, c.message.id, reply_markup=main_menu_kb(), parse_mode="Markdown")

# --- ADMIN POWER ---
@bot.message_handler(commands=['broadcast'])
def broadcast(m):
    if m.chat.id == ADMIN_ID:
        txt = m.text.replace("/broadcast ", ""); db = load_db()
        for u in db['users']:
            try: bot.send_message(u, f"📢 **ADMIN MESSAGE:**\n\n{txt}", parse_mode="Markdown")
            except: pass

@bot.message_handler(commands=['addcredit'])
def add_credit(m):
    if m.chat.id == ADMIN_ID:
        try:
            _, tid, amt = m.text.split(); db = load_db()
            db['users'][tid]['coins'] += int(amt); save_db(db)
            bot.send_message(ADMIN_ID, "✅ Added!"); bot.send_message(tid, f"🎁 Admin added {amt} coins!")
        except: pass

# --- ANTI-MUT SYSTEM (Auto-Restart Polling) ---
if __name__ == "__main__":
    bot.remove_webhook()
    while True:
        try:
            bot.infinity_polling(timeout=20, long_polling_timeout=10)
        except Exception as e:
            logging.error(f"Restarting bot due to error: {e}")
            time.sleep(5)

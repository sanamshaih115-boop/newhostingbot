# -*- coding: utf-8 -*-
import telebot
import subprocess
import os
import zipfile
import tempfile
import shutil
from telebot import types
import time
from datetime import datetime, timedelta
import psutil
import sqlite3
import json
import logging
import signal
import threading
import re
import sys
import atexit
import requests

# --- Flask Keep Alive ---
from flask import Flask
from threading import Thread

app = Flask('')

@app.route('/')
def home():
    return "ZXPRIME"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()
    print("Flask Keep-Alive server started.")
# --- End Flask Keep Alive ---

# --- Configuration ---
TOKEN = '9025766537:AAF46K_ooLhrS1MXrHNI23C9jk032ACjenc'
OWNER_ID = 9213713863
ADMIN_ID = 8817979175
YOUR_USERNAME = '@FREECOSTOFSERCH295'
UPDATE_CHANNEL = 'https://t.me/+IXoo7YmCXhUwZGZl'
LOG_CHANNEL_ID = --1003999056794

# Initial seed (only used to populate DB on first run)
SEED_FORCE_JOIN = [
    {'id': '@egoxchat', 'name': 'CHAT GROUP', 'type': 'group', 'invite_link': 'https://t.me/egoxchat'},
    {'id': '@kaluasc1', 'name': 'Bots channel', 'type': 'channel', 'invite_link': 'https://t.me/kaluasc1'},
    {'id': '@axxuloots1', 'name': 'PRIME UPDATES', 'type': 'channel', 'invite_link': 'https://t.me/axxuloots1'},
    {'id': '@backup78600', 'name': 'BACKUP', 'type': 'channel', 'invite_link': 'https://t.me/backup78600'},
]

# Folder setup
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_BOTS_DIR = os.path.join(BASE_DIR, 'upload_bots')
IROTECH_DIR = os.path.join(BASE_DIR, 'inf')
DATABASE_PATH = os.path.join(IROTECH_DIR, 'bot_data.db')
PENDING_UPLOADS_DIR = os.path.join(BASE_DIR, 'pending_uploads')

FREE_USER_LIMIT = float('inf')
SUBSCRIBED_USER_LIMIT = float('inf')
ADMIN_LIMIT = float('inf')
OWNER_LIMIT = float('inf')

os.makedirs(UPLOAD_BOTS_DIR, exist_ok=True)
os.makedirs(IROTECH_DIR, exist_ok=True)
os.makedirs(PENDING_UPLOADS_DIR, exist_ok=True)

bot = telebot.TeleBot(TOKEN)

# --- Premium Emoji System ---
PREMIUM_EMOJIS = {
    '🚀': '5316571734604790521',
    '😈': '6336780965968353744',
    '😌': '6325594444473045337',
    '✅': '6147565374289220368',
    '👑': '6235252066554484059',
    '⚠️': '6242010768825391425',
    '❤️‍🔥': '6235582469798630291',
    '🔔': '6314420734865185420',
    '💯': '6312139458690948101',
    '🗑': '6314398126157340467',
    '🚫': '6312235051778056164',
    '📊': '6129801569941592173',
    '🚨': '6240152061598504832',
}

_PREMIUM_EMOJI_REGEX = re.compile('|'.join(re.escape(e) for e in PREMIUM_EMOJIS.keys()))

def pe(text):
    """Wrap supported emojis in premium <tg-emoji> tags. Use with parse_mode='HTML'."""
    if not text:
        return text
    def _repl(m):
        e = m.group(0)
        return f'<tg-emoji emoji-id="{PREMIUM_EMOJIS[e]}">{e}</tg-emoji>'
    return _PREMIUM_EMOJI_REGEX.sub(_repl, text)

# --- Data structures ---
bot_scripts = {}
user_subscriptions = {}
user_files = {}
active_users = set()
admin_ids = {ADMIN_ID, OWNER_ID}
banned_users = set()
user_limits = {}
bot_locked = False
pending_files = {}

forwarded_files_tracker = set()
admin_file_browser = {}
pending_modules = {}
manual_install_requests = {}

force_join_list = []
referral_counts = {}
pending_force_join_type = {}

SECURITY_CONFIG = {
    'blocked_modules': ['os.system', 'os', 'zipfile', 'subprocess.Popen', 'subprocess', 'eval', 'exec', 'compile', '__import__'],
    'max_file_size': 20 * 1024 * 1024,
    'max_script_runtime': 3600,
    'allowed_extensions': ['.py', '.js'],
    'blocked_imports': ['shutil.rmtree', 'subprocess', 'os.remove', 'os.unlink']
}

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

DB_LOCK = threading.Lock()

# --- Styled Buttons ---
class StyledInlineKeyboardButton(types.InlineKeyboardButton):
    def __init__(self, text, style=None, icon_custom_emoji_id=None, **kwargs):
        super().__init__(text, **kwargs)
        self.style = style
        self.icon_custom_emoji_id = icon_custom_emoji_id

    def to_dict(self):
        json_dict = super().to_dict()
        if self.style:
            json_dict['style'] = self.style
        if self.icon_custom_emoji_id:
            json_dict['icon_custom_emoji_id'] = self.icon_custom_emoji_id
        return json_dict

class StyledKeyboardButton(types.KeyboardButton):
    def __init__(self, text, style=None, icon_custom_emoji_id=None, **kwargs):
        super().__init__(text, **kwargs)
        self.style = style
        self.icon_custom_emoji_id = icon_custom_emoji_id

    def to_dict(self):
        json_dict = super().to_dict()
        if self.style:
            json_dict['style'] = self.style
        if self.icon_custom_emoji_id:
            json_dict['icon_custom_emoji_id'] = self.icon_custom_emoji_id
        return json_dict

_original_inline_button_to_dict = types.InlineKeyboardButton.to_dict
def _patched_inline_button_to_dict(self):
    d = _original_inline_button_to_dict(self)
    if hasattr(self, 'style') and self.style:
        d['style'] = self.style
    if hasattr(self, 'icon_custom_emoji_id') and self.icon_custom_emoji_id:
        d['icon_custom_emoji_id'] = self.icon_custom_emoji_id
    return d
types.InlineKeyboardButton.to_dict = _patched_inline_button_to_dict

_original_markup_to_dict = types.InlineKeyboardMarkup.to_dict
def _patched_markup_to_dict(self):
    result = {'inline_keyboard': []}
    for row in self.keyboard:
        new_row = []
        for button in row:
            d = button.to_dict() if hasattr(button, 'to_dict') else button
            new_row.append(d)
        result['inline_keyboard'].append(new_row)
    return result
types.InlineKeyboardMarkup.to_dict = _patched_markup_to_dict

_original_keyboard_button_to_dict = types.KeyboardButton.to_dict
def _patched_keyboard_button_to_dict(self):
    d = _original_keyboard_button_to_dict(self)
    if hasattr(self, 'style') and self.style:
        d['style'] = self.style
    if hasattr(self, 'icon_custom_emoji_id') and self.icon_custom_emoji_id:
        d['icon_custom_emoji_id'] = self.icon_custom_emoji_id
    return d
types.KeyboardButton.to_dict = _patched_keyboard_button_to_dict

# --- Database ---
def init_db():
    logger.info(f"Initializing database at: {DATABASE_PATH}")
    try:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS subscriptions
                     (user_id INTEGER PRIMARY KEY, expiry TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS user_files
                     (user_id INTEGER, file_name TEXT, file_type TEXT,
                      PRIMARY KEY (user_id, file_name))''')
        c.execute('''CREATE TABLE IF NOT EXISTS active_users
                     (user_id INTEGER PRIMARY KEY, join_date TEXT, last_seen TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS admins
                     (user_id INTEGER PRIMARY KEY, added_by INTEGER, added_date TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS banned_users
                     (user_id INTEGER PRIMARY KEY, reason TEXT, banned_by INTEGER, ban_date TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS user_limits
                     (user_id INTEGER PRIMARY KEY, file_limit INTEGER, set_by INTEGER, set_date TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS install_logs
                     (id INTEGER PRIMARY KEY AUTOINCREMENT,
                      user_id INTEGER,
                      module_name TEXT,
                      package_name TEXT,
                      status TEXT,
                      log TEXT,
                      install_date TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS pending_files
                     (id INTEGER PRIMARY KEY AUTOINCREMENT,
                      user_id INTEGER,
                      file_name TEXT,
                      file_type TEXT,
                      file_path TEXT,
                      file_size INTEGER,
                      upload_date TEXT,
                      status TEXT DEFAULT 'pending')''')
        c.execute('''CREATE TABLE IF NOT EXISTS referrals
                     (referred_id INTEGER PRIMARY KEY,
                      referrer_id INTEGER,
                      join_date TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS force_join_channels
                     (chat_id TEXT PRIMARY KEY,
                      name TEXT,
                      type TEXT,
                      invite_link TEXT,
                      added_by INTEGER,
                      added_date TEXT)''')

        c.execute('INSERT OR IGNORE INTO admins (user_id, added_by, added_date) VALUES (?, ?, ?)',
                  (OWNER_ID, OWNER_ID, datetime.now().isoformat()))
        if ADMIN_ID != OWNER_ID:
            c.execute('INSERT OR IGNORE INTO admins (user_id, added_by, added_date) VALUES (?, ?, ?)',
                      (ADMIN_ID, OWNER_ID, datetime.now().isoformat()))
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.error(f"❌ Database initialization error: {e}", exc_info=True)

def _seed_force_join_channels():
    try:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        now = datetime.now().isoformat()
        for ch in SEED_FORCE_JOIN:
            c.execute(
                'INSERT OR IGNORE INTO force_join_channels '
                '(chat_id, name, type, invite_link, added_by, added_date) VALUES (?, ?, ?, ?, ?, ?)',
                (ch['id'], ch['name'], ch['type'], ch.get('invite_link', ''), OWNER_ID, now)
            )
        conn.commit()
        conn.close()
        logger.info("Force-join channels seeded from SEED_FORCE_JOIN.")
    except Exception as e:
        logger.error(f"Seed force join error: {e}", exc_info=True)

def load_data():
    logger.info("Loading data from database...")
    try:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()

        c.execute('SELECT user_id, expiry FROM subscriptions')
        for user_id, expiry in c.fetchall():
            try:
                user_subscriptions[user_id] = {'expiry': datetime.fromisoformat(expiry)}
            except ValueError:
                logger.warning(f"⚠️ Invalid expiry format for user {user_id}: {expiry}")

        c.execute('SELECT user_id, file_name, file_type FROM user_files')
        for user_id, file_name, file_type in c.fetchall():
            if user_id not in user_files:
                user_files[user_id] = []
            user_files[user_id].append((file_name, file_type))

        c.execute('SELECT user_id FROM active_users')
        active_users.update(user_id for (user_id,) in c.fetchall())

        c.execute('SELECT user_id FROM admins')
        admin_ids.update(user_id for (user_id,) in c.fetchall())

        c.execute('SELECT user_id FROM banned_users')
        banned_users.update(user_id for (user_id,) in c.fetchall())

        c.execute('SELECT user_id, file_limit FROM user_limits')
        for user_id, file_limit in c.fetchall():
            user_limits[user_id] = file_limit

        c.execute('SELECT referrer_id, COUNT(*) FROM referrals GROUP BY referrer_id')
        for referrer_id, count in c.fetchall():
            referral_counts[referrer_id] = count

        c.execute('SELECT chat_id, name, type, invite_link FROM force_join_channels')
        rows = c.fetchall()
        force_join_list.clear()
        for chat_id, name, ftype, invite_link in rows:
            force_join_list.append({
                'id': chat_id, 'name': name, 'type': ftype, 'invite_link': invite_link or ''
            })

        if not force_join_list:
            _seed_force_join_channels()
            c.execute('SELECT chat_id, name, type, invite_link FROM force_join_channels')
            for chat_id, name, ftype, invite_link in c.fetchall():
                force_join_list.append({
                    'id': chat_id, 'name': name, 'type': ftype, 'invite_link': invite_link or ''
                })

        conn.close()
        logger.info(
            f"Data loaded: {len(active_users)} users, {len(referral_counts)} referrers, "
            f"{len(user_subscriptions)} subs, {len(admin_ids)} admins, {len(banned_users)} banned, "
            f"{len(user_limits)} limits, {len(force_join_list)} force-join."
        )
    except Exception as e:
        logger.error(f"❌ Error loading data: {e}", exc_info=True)

init_db()
load_data()

# --- Security Checks ---
def check_code_security(file_path, file_type):
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        dangerous_patterns = [
            r'\bos\.system\b', r'\bsubprocess\.Popen\b', r'\beval\b', r'\bexec\b',
            r'rm\s+-rf', r'format\s+c:', r'rm\s+-rf\s+/', r'\b__import__\b',
        ]
        found = []
        for pattern in dangerous_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                found.append(pattern)
        if found:
            logger.warning(f"🚨 Dangerous patterns in {file_path}: {found}")
            return False, f"Code contains dangerous commands: {', '.join(found[:5])}"
        return True, "Code is safe"
    except Exception as e:
        logger.error(f"Security check error: {e}")
        return False, f"Security check error: {str(e)}"

def scan_zip_security(zip_path):
    try:
        dangerous_patterns = [r'\bos\.system\b', r'\bsubprocess\.Popen\b', r'\beval\b', r'rm\s+-rf\s+/']
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            for fi in zip_ref.infolist():
                if fi.filename.endswith(('.py', '.js', '.zip', '.txt', '.sh', '.bat', '.cmd')):
                    with zip_ref.open(fi.filename) as f:
                        try:
                            content = f.read().decode('utf-8', errors='ignore')
                        except:
                            continue
                        for pattern in dangerous_patterns:
                            if re.search(pattern, content, re.IGNORECASE):
                                return False, f"File {fi.filename} contains dangerous command: {pattern}"
        return True, "Archive is safe"
    except Exception as e:
        return False, f"Error scanning archive: {str(e)}"

# --- Force Join Functions ---
def check_force_join(user_id):
    if not force_join_list:
        return True, []
    not_joined = []
    for item in force_join_list:
        chat_id = item['id']
        resolve_id = chat_id
        if chat_id.startswith('https://t.me/+') or chat_id.startswith('https://t.me/joinchat/'):
            try:
                chat_obj = bot.get_chat(chat_id)
                resolve_id = chat_obj.id
            except Exception as e:
                logger.warning(f"Cannot resolve invite link {chat_id}: {e}")
                not_joined.append(item)
                continue
        try:
            member = bot.get_chat_member(resolve_id, user_id)
            if member.status in ['left', 'kicked']:
                not_joined.append(item)
        except Exception as e:
            logger.warning(f"Force-join check error for {chat_id}: {e}")
            not_joined.append(item)
    return len(not_joined) == 0, not_joined

def _build_join_link(item):
    if item.get('invite_link'):
        return item['invite_link']
    cid = item['id']
    if cid.startswith('http'):
        return cid
    if cid.startswith('@'):
        return f"https://t.me/{cid[1:]}"
    return None

def send_force_join_message(chat_id):
    text = pe(
        "🔒 <b>Access Required!</b>\n\n"
        "You must join our channels/groups to use this bot.\n\n"
        "1️⃣ Click the buttons below to join\n"
        "2️⃣ Then click ✅ Verify Join\n\n"
        "👇 Join all:"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    for item in force_join_list:
        link = _build_join_link(item)
        icon = "📢" if item.get('type') == 'channel' else "👥"
        label = f"{icon} Join {item.get('name', 'Channel')}"
        if link:
            markup.add(StyledInlineKeyboardButton(label, url=link, style="primary"))
        else:
            markup.add(StyledInlineKeyboardButton(f"{label} (no link)", callback_data="noop", style="primary"))
    markup.add(StyledInlineKeyboardButton("✅ Verify Join", callback_data="verify_force_join", style="success"))
    try:
        bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML")
    except Exception as e:
        logger.error(f"send_force_join_message error: {e}")

def save_force_join_channel(chat_id, name, ftype, invite_link, added_by):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute(
                'INSERT OR REPLACE INTO force_join_channels '
                '(chat_id, name, type, invite_link, added_by, added_date) VALUES (?, ?, ?, ?, ?, ?)',
                (str(chat_id), name, ftype, invite_link or '', added_by, datetime.now().isoformat())
            )
            conn.commit()
            force_join_list[:] = [x for x in force_join_list if str(x['id']) != str(chat_id)]
            force_join_list.append({
                'id': str(chat_id), 'name': name, 'type': ftype, 'invite_link': invite_link or ''
            })
            logger.info(f"Force join added: {name} ({chat_id}, type={ftype})")
            return True
        except Exception as e:
            logger.error(f"Save force join error: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def remove_force_join_channel(chat_id):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM force_join_channels WHERE chat_id = ?', (str(chat_id),))
            conn.commit()
            force_join_list[:] = [x for x in force_join_list if str(x['id']) != str(chat_id)]
            logger.info(f"Force join removed: {chat_id}")
            return True
        except Exception as e:
            logger.error(f"Remove force join error: {e}", exc_info=True)
            return False
        finally:
            conn.close()

# --- Referral Functions ---
def record_referral(referrer_id, referred_id):
    if referrer_id == referred_id:
        return False
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute(
                'INSERT OR IGNORE INTO referrals (referred_id, referrer_id, join_date) VALUES (?, ?, ?)',
                (referred_id, referrer_id, datetime.now().isoformat())
            )
            conn.commit()
            is_new = c.rowcount > 0
            if is_new:
                referral_counts[referrer_id] = referral_counts.get(referrer_id, 0) + 1
                logger.info(f"New referral: {referred_id} joined via {referrer_id}")
            return is_new
        except Exception as e:
            logger.error(f"record_referral error: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def get_referral_link(user_id):
    try:
        bot_info = bot.get_me()
        return f"https://t.me/{bot_info.username}?start=ref_{user_id}"
    except Exception:
        return f"https://t.me/YourBot?start=ref_{user_id}"

def can_upload_file(user_id):
    if user_id in admin_ids:
        return True, 10**9
    refs = referral_counts.get(user_id, 0)
    credits = refs // 3
    used = len(user_files.get(user_id, []))
    available = credits - used
    return available > 0, available

# --- DB Functions ---
def save_pending_file(user_id, file_name, file_type, file_path, file_size):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            upload_date = datetime.now().isoformat()
            c.execute('INSERT INTO pending_files (user_id, file_name, file_type, file_path, file_size, upload_date, status) VALUES (?, ?, ?, ?, ?, ?, ?)',
                      (user_id, file_name, file_type, file_path, file_size, upload_date, 'pending'))
            conn.commit()
            return c.lastrowid
        except Exception as e:
            logger.error(f"save_pending_file error: {e}")
            return None
        finally:
            conn.close()

def get_pending_file(file_id):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('SELECT * FROM pending_files WHERE id = ? AND status = ?', (file_id, 'pending'))
            row = c.fetchone()
            if row:
                return {'id': row[0], 'user_id': row[1], 'file_name': row[2], 'file_type': row[3],
                        'file_path': row[4], 'file_size': row[5], 'upload_date': row[6], 'status': row[7]}
            return None
        except Exception as e:
            logger.error(f"get_pending_file error: {e}")
            return None
        finally:
            conn.close()

def update_pending_file_status(file_id, status):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('UPDATE pending_files SET status = ? WHERE id = ?', (status, file_id))
            conn.commit()
            return True
        except Exception as e:
            logger.error(f"update_pending_file_status error: {e}")
            return False
        finally:
            conn.close()

def delete_pending_file(file_id):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('SELECT file_path FROM pending_files WHERE id = ?', (file_id,))
            row = c.fetchone()
            if row and os.path.exists(row[0]):
                os.remove(row[0])
            c.execute('DELETE FROM pending_files WHERE id = ?', (file_id,))
            conn.commit()
            return True
        except Exception as e:
            logger.error(f"delete_pending_file error: {e}")
            return False
        finally:
            conn.close()

def save_user_file(user_id, file_name, file_type='py'):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR REPLACE INTO user_files (user_id, file_name, file_type) VALUES (?, ?, ?)',
                      (user_id, file_name, file_type))
            conn.commit()
            if user_id not in user_files: user_files[user_id] = []
            user_files[user_id] = [(fn, ft) for fn, ft in user_files[user_id] if fn != file_name]
            user_files[user_id].append((file_name, file_type))
            logger.info(f"Saved file '{file_name}' ({file_type}) for {user_id}")
        except Exception as e:
            logger.error(f"save_user_file error: {e}", exc_info=True)
        finally:
            conn.close()

def remove_user_file_db(user_id, file_name):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM user_files WHERE user_id = ? AND file_name = ?', (user_id, file_name))
            conn.commit()
            if user_id in user_files:
                user_files[user_id] = [f for f in user_files[user_id] if f[0] != file_name]
                if not user_files[user_id]:
                    del user_files[user_id]
            logger.info(f"Removed '{file_name}' for {user_id}")
        except Exception as e:
            logger.error(f"remove_user_file_db error: {e}", exc_info=True)
        finally:
            conn.close()

def add_active_user(user_id):
    active_users.add(user_id)
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            now = datetime.now().isoformat()
            c.execute('INSERT OR REPLACE INTO active_users (user_id, join_date, last_seen) VALUES (?, ?, ?)',
                      (user_id, now, now))
            conn.commit()
        except Exception as e:
            logger.error(f"add_active_user error: {e}", exc_info=True)
        finally:
            conn.close()

def save_subscription(user_id, expiry):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR REPLACE INTO subscriptions (user_id, expiry) VALUES (?, ?)',
                      (user_id, expiry.isoformat()))
            conn.commit()
            user_subscriptions[user_id] = {'expiry': expiry}
            logger.info(f"Saved sub for {user_id}, expiry {expiry}")
        except Exception as e:
            logger.error(f"save_subscription error: {e}", exc_info=True)
        finally:
            conn.close()

def remove_subscription_db(user_id):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM subscriptions WHERE user_id = ?', (user_id,))
            conn.commit()
            if user_id in user_subscriptions:
                del user_subscriptions[user_id]
            logger.info(f"Removed sub for {user_id}")
        except Exception as e:
            logger.error(f"remove_subscription_db error: {e}", exc_info=True)
        finally:
            conn.close()

def add_admin_db(admin_id, added_by):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR IGNORE INTO admins (user_id, added_by, added_date) VALUES (?, ?, ?)',
                      (admin_id, added_by, datetime.now().isoformat()))
            conn.commit()
            admin_ids.add(admin_id)
            logger.info(f"Admin {admin_id} added by {added_by}")
        except Exception as e:
            logger.error(f"add_admin_db error: {e}", exc_info=True)
        finally:
            conn.close()

def remove_admin_db(admin_id):
    if admin_id == OWNER_ID:
        logger.warning("Cannot remove OWNER_ID.")
        return False
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        removed = False
        try:
            c.execute('SELECT 1 FROM admins WHERE user_id = ?', (admin_id,))
            if c.fetchone():
                c.execute('DELETE FROM admins WHERE user_id = ?', (admin_id,))
                conn.commit()
                removed = c.rowcount > 0
                if removed:
                    admin_ids.discard(admin_id)
                    logger.info(f"Admin {admin_id} removed")
            else:
                admin_ids.discard(admin_id)
            return removed
        except Exception as e:
            logger.error(f"remove_admin_db error: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def is_user_banned(user_id):
    return user_id in banned_users

def ban_user_db(user_id, reason, banned_by):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR REPLACE INTO banned_users (user_id, reason, banned_by, ban_date) VALUES (?, ?, ?, ?)',
                      (user_id, reason, banned_by, datetime.now().isoformat()))
            conn.commit()
            banned_users.add(user_id)
            logger.warning(f"User {user_id} banned by {banned_by}: {reason}")
            return True
        except Exception as e:
            logger.error(f"ban_user_db error: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def unban_user_db(user_id):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM banned_users WHERE user_id = ?', (user_id,))
            conn.commit()
            banned_users.discard(user_id)
            logger.info(f"User {user_id} unbanned")
            return True
        except Exception as e:
            logger.error(f"unban_user_db error: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def set_user_limit_db(user_id, limit, set_by):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT OR REPLACE INTO user_limits (user_id, file_limit, set_by, set_date) VALUES (?, ?, ?, ?)',
                      (user_id, limit, set_by, datetime.now().isoformat()))
            conn.commit()
            user_limits[user_id] = limit
            logger.info(f"Set limit {limit} for {user_id} by {set_by}")
            return True
        except Exception as e:
            logger.error(f"set_user_limit_db error: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def remove_user_limit_db(user_id):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('DELETE FROM user_limits WHERE user_id = ?', (user_id,))
            conn.commit()
            if user_id in user_limits:
                del user_limits[user_id]
            logger.info(f"Removed limit for {user_id}")
            return True
        except Exception as e:
            logger.error(f"remove_user_limit_db error: {e}", exc_info=True)
            return False
        finally:
            conn.close()

def save_install_log(user_id, module_name, package_name, status, log):
    with DB_LOCK:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        try:
            c.execute('INSERT INTO install_logs (user_id, module_name, package_name, status, log, install_date) VALUES (?, ?, ?, ?, ?, ?)',
                      (user_id, module_name, package_name, status, log, datetime.now().isoformat()))
            conn.commit()
        except Exception as e:
            logger.error(f"save_install_log error: {e}", exc_info=True)
        finally:
            conn.close()

# --- Helpers ---
def get_user_folder(user_id):
    folder = os.path.join(UPLOAD_BOTS_DIR, str(user_id))
    os.makedirs(folder, exist_ok=True)
    return folder

def get_user_file_limit(user_id):
    return float('inf')

def get_user_file_count(user_id):
    return len(user_files.get(user_id, []))

def is_bot_running(script_owner_id, file_name):
    script_key = f"{script_owner_id}_{file_name}"
    info = bot_scripts.get(script_key)
    if info and info.get('process'):
        try:
            proc = psutil.Process(info['process'].pid)
            running = proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE
            if not running:
                if 'log_file' in info and hasattr(info['log_file'], 'close') and not info['log_file'].closed:
                    try: info['log_file'].close()
                    except: pass
                if script_key in bot_scripts: del bot_scripts[script_key]
            return running
        except psutil.NoSuchProcess:
            if 'log_file' in info and hasattr(info['log_file'], 'close') and not info['log_file'].closed:
                try: info['log_file'].close()
                except: pass
            if script_key in bot_scripts: del bot_scripts[script_key]
            return False
        except Exception as e:
            logger.error(f"is_bot_running error: {e}", exc_info=True)
            return False
    return False

def kill_process_tree(process_info):
    pid = None
    script_key = process_info.get('script_key', 'N/A')
    try:
        if 'log_file' in process_info and hasattr(process_info['log_file'], 'close') and not process_info['log_file'].closed:
            try: process_info['log_file'].close()
            except: pass
        process = process_info.get('process')
        if process and hasattr(process, 'pid'):
            pid = process.pid
            if pid:
                try:
                    parent = psutil.Process(pid)
                    children = parent.children(recursive=True)
                    for child in children:
                        try: child.terminate()
                        except psutil.NoSuchProcess: pass
                        except Exception:
                            try: child.kill()
                            except: pass
                    gone, alive = psutil.wait_procs(children, timeout=1)
                    for p in alive:
                        try: p.kill()
                        except: pass
                    try:
                        parent.terminate()
                        try: parent.wait(timeout=1)
                        except psutil.TimeoutExpired:
                            parent.kill()
                    except psutil.NoSuchProcess: pass
                    except Exception:
                        try: parent.kill()
                        except: pass
                except psutil.NoSuchProcess:
                    pass
    except Exception as e:
        logger.error(f"kill_process_tree error for PID {pid} ({script_key}): {e}", exc_info=True)

TELEGRAM_MODULES = {
    'telebot': 'pyTelegramBotAPI',
    'telegram': 'python-telegram-bot',
    'aiogram': 'aiogram',
    'pyrogram': 'pyrogram',
    'telethon': 'telethon',
    'requests': 'requests',
    'pillow': 'Pillow',
    'cv2': 'opencv-python',
    'yaml': 'PyYAML',
    'dotenv': 'python-dotenv',
    'pandas': 'pandas',
    'numpy': 'numpy',
    'flask': 'Flask',
    'bs4': 'beautifulsoup4',
    'psutil': 'psutil',
}

# --- Module Installation ---
def attempt_install_pip(module_name, message, manual_request=False):
    package_name = TELEGRAM_MODULES.get(module_name.lower(), module_name)
    try:
        if manual_request:
            bot.reply_to(message, f"🔄 Manual install: `{module_name}` -> `{package_name}`...", parse_mode='Markdown')
        else:
            bot.reply_to(message, f"🐍 Installing `{package_name}`...", parse_mode='Markdown')
        command = [sys.executable, '-m', 'pip', 'install', package_name]
        result = subprocess.run(command, capture_output=True, text=True, check=False, encoding='utf-8', errors='ignore')
        if result.returncode == 0:
            log_msg = f"Installed {package_name}. Output:\n{result.stdout}"
            bot.reply_to(message, f"✅ Installed `{package_name}`.", parse_mode='Markdown')
            save_install_log(message.from_user.id, module_name, package_name, "success", log_msg)
            return True, log_msg
        else:
            error_msg = f"❌ Failed `{package_name}`:\n```\n{result.stderr or result.stdout}\n```"
            if len(error_msg) > 4000: error_msg = error_msg[:4000] + "\n...(truncated)"
            bot.reply_to(message, error_msg, parse_mode='Markdown')
            save_install_log(message.from_user.id, module_name, package_name, "failed", error_msg)
            return False, error_msg
    except Exception as e:
        error_msg = f"❌ Install error: {e}"
        logger.error(error_msg, exc_info=True)
        bot.reply_to(message, error_msg)
        save_install_log(message.from_user.id, module_name, package_name, "error", error_msg)
        return False, error_msg

def attempt_install_npm(module_name, user_folder, message, manual_request=False):
    try:
        if manual_request:
            bot.reply_to(message, f"🔄 Manual npm install: `{module_name}`...", parse_mode='Markdown')
        else:
            bot.reply_to(message, f"🟠 Installing npm `{module_name}`...", parse_mode='Markdown')
        command = ['npm', 'install', module_name]
        result = subprocess.run(command, capture_output=True, text=True, check=False, cwd=user_folder, encoding='utf-8', errors='ignore')
        if result.returncode == 0:
            log_msg = f"Installed {module_name}. Output:\n{result.stdout}"
            bot.reply_to(message, f"✅ npm `{module_name}` installed.", parse_mode='Markdown')
            save_install_log(message.from_user.id, module_name, module_name, "success", log_msg)
            return True, log_msg
        else:
            error_msg = f"❌ Failed npm `{module_name}`:\n```\n{result.stderr or result.stdout}\n```"
            if len(error_msg) > 4000: error_msg = error_msg[:4000] + "\n...(truncated)"
            bot.reply_to(message, error_msg, parse_mode='Markdown')
            save_install_log(message.from_user.id, module_name, module_name, "failed", error_msg)
            return False, error_msg
    except FileNotFoundError:
        error_msg = "❌ 'npm' not found. Install Node.js."
        bot.reply_to(message, error_msg)
        save_install_log(message.from_user.id, module_name, module_name, "error", error_msg)
        return False, error_msg
    except Exception as e:
        error_msg = f"❌ npm install error: {e}"
        logger.error(error_msg, exc_info=True)
        bot.reply_to(message, error_msg)
        save_install_log(message.from_user.id, module_name, module_name, "error", error_msg)
        return False, error_msg

# --- Menus ---
COMMAND_BUTTONS_LAYOUT_USER_SPEC = [
    ["📢 Updates Channel"],
    ["📤 Upload File", "📂 Check Files"],
    ["🔗 Referral", "📊 Statistics"],
    ["⚡ Bot Speed", "💾 My Storage"],
    ["🚀 Features", "📞 Contact Owner"],
    ["🆘 Help"]
]

ADMIN_COMMAND_BUTTONS_LAYOUT_USER_SPEC = [
    ["📢 Updates Channel"],
    ["📤 Upload File", "📂 Check Files"],
    ["🔗 Referral", "📊 Statistics"],
    ["⚡ Bot Speed", "💾 My Storage"],
    ["🚀 Features", "📞 Contact Owner"],
    ["💳 Subscriptions", "📢 Broadcast"],
    ["🔒 Lock Bot", "🟢 Running All Code"],
    ["👑 Admin Panel", "🔒 Force Join"],
    ["🛠️ Manual Install", "👥 User Management"],
    ["⚙️ Settings", "📂 Check All Files"]
]

REPLY_BUTTON_STYLES = {
    "📢 Updates Channel": "primary",
    "📤 Upload File": "success",
    "📂 Check Files": "primary",
    "⚡ Bot Speed": "primary",
    "📊 Statistics": "primary",
    "💾 My Storage": "primary",
    "🚀 Features": "primary",
    "📞 Contact Owner": "primary",
    "🆘 Help": "primary",
    "🔗 Referral": "success",
    "💳 Subscriptions": "primary",
    "📢 Broadcast": "primary",
    "🔒 Lock Bot": "danger",
    "🟢 Running All Code": "success",
    "👑 Admin Panel": "success",
    "🔒 Force Join": "primary",
    "🛠️ Manual Install": "primary",
    "👥 User Management": "primary",
    "⚙️ Settings": "primary",
    "📦 Manual Install": "primary",
    "📂 Check All Files": "success",
}

def create_main_menu_inline(user_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        StyledInlineKeyboardButton('📢 Updates Channel', url=f'https://t.me/{UPDATE_CHANNEL.replace("@", "")}', style='primary'),
        StyledInlineKeyboardButton('📤 Upload File', callback_data='upload', style='success'),
        StyledInlineKeyboardButton('📂 Check Files', callback_data='check_files', style='primary'),
        StyledInlineKeyboardButton('🔗 Referral', callback_data='referral_menu', style='success'),
        StyledInlineKeyboardButton('⚡ Bot Speed', callback_data='speed', style='primary'),
        StyledInlineKeyboardButton('💾 My Storage', callback_data='my_storage', style='primary'),
        StyledInlineKeyboardButton('🚀 Features', callback_data='features', style='primary'),
        StyledInlineKeyboardButton('📦 Manual Install', callback_data='manual_install', style='primary'),
        StyledInlineKeyboardButton('📞 Contact Owner', url=f'https://t.me/{YOUR_USERNAME.replace("@", "")}', style='primary')
    ]

    if user_id in admin_ids:
        admin_buttons = [
            StyledInlineKeyboardButton('💳 Subscriptions', callback_data='subscription', style='primary'),
            StyledInlineKeyboardButton('📊 Statistics', callback_data='stats', style='primary'),
            StyledInlineKeyboardButton('🔒 Lock Bot' if not bot_locked else '🔓 Unlock Bot',
                                     callback_data='lock_bot' if not bot_locked else 'unlock_bot',
                                     style='danger' if not bot_locked else 'success'),
            StyledInlineKeyboardButton('📢 Broadcast', callback_data='broadcast', style='primary'),
            StyledInlineKeyboardButton('👑 Admin Panel', callback_data='admin_panel', style='success'),
            StyledInlineKeyboardButton('🟢 Run All Scripts', callback_data='run_all_scripts', style='success'),
            StyledInlineKeyboardButton('🔒 Force Join', callback_data='force_join_panel', style='primary'),
            StyledInlineKeyboardButton('👥 User Management', callback_data='user_management', style='primary'),
            StyledInlineKeyboardButton('🛠️ Admin Install', callback_data='admin_install', style='primary'),
            StyledInlineKeyboardButton('⚙️ Settings', callback_data='admin_settings', style='primary')
        ]
        markup.add(buttons[0])
        markup.add(buttons[1], buttons[2])
        markup.add(buttons[3], admin_buttons[0])
        markup.add(buttons[4], buttons[5])
        markup.add(admin_buttons[1], admin_buttons[3])
        markup.add(admin_buttons[2], admin_buttons[5])
        markup.add(admin_buttons[6], admin_buttons[8])
        markup.add(admin_buttons[7], admin_buttons[9])
        markup.add(admin_buttons[4])
        markup.add(StyledInlineKeyboardButton('📂 Check All Files', callback_data='check_all_files', style='success'))
        markup.add(buttons[8])
    else:
        markup.add(buttons[0])
        markup.add(buttons[1], buttons[2])
        markup.add(buttons[3], StyledInlineKeyboardButton('📊 Statistics', callback_data='stats', style='primary'))
        markup.add(buttons[4], buttons[5])
        markup.add(buttons[6], buttons[7])
        markup.add(buttons[8])
    return markup

def create_reply_keyboard_main_menu(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    layout = ADMIN_COMMAND_BUTTONS_LAYOUT_USER_SPEC if user_id in admin_ids else COMMAND_BUTTONS_LAYOUT_USER_SPEC
    for row_texts in layout:
        buttons = []
        for text in row_texts:
            style = REPLY_BUTTON_STYLES.get(text)
            if style:
                buttons.append(StyledKeyboardButton(text, style=style))
            else:
                buttons.append(types.KeyboardButton(text))
        markup.add(*buttons)
    return markup

def create_control_buttons(script_owner_id, file_name, is_running=True):
    markup = types.InlineKeyboardMarkup(row_width=2)
    if is_running:
        markup.row(
            StyledInlineKeyboardButton("🔴 Stop", callback_data=f'stop_{script_owner_id}_{file_name}', style='danger'),
            StyledInlineKeyboardButton("🔄 Restart", callback_data=f'restart_{script_owner_id}_{file_name}', style='primary')
        )
        markup.row(
            StyledInlineKeyboardButton("🗑️ Delete", callback_data=f'delete_{script_owner_id}_{file_name}', style='danger'),
            StyledInlineKeyboardButton("📜 Logs", callback_data=f'logs_{script_owner_id}_{file_name}', style='primary')
        )
    else:
        markup.row(
            StyledInlineKeyboardButton("🟢 Start", callback_data=f'start_{script_owner_id}_{file_name}', style='success'),
            StyledInlineKeyboardButton("🗑️ Delete", callback_data=f'delete_{script_owner_id}_{file_name}', style='danger')
        )
        markup.row(
            StyledInlineKeyboardButton("📜 View Logs", callback_data=f'logs_{script_owner_id}_{file_name}', style='primary')
        )
    markup.add(StyledInlineKeyboardButton("🔙 Back to Files", callback_data='check_files', style='primary'))
    return markup

def create_admin_panel():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        StyledInlineKeyboardButton('➕ Add Admin', callback_data='add_admin', style='success'),
        StyledInlineKeyboardButton('➖ Remove Admin', callback_data='remove_admin', style='danger')
    )
    markup.row(StyledInlineKeyboardButton('📋 List Admins', callback_data='list_admins', style='primary'))
    markup.row(StyledInlineKeyboardButton('🔒 Force Join Manager', callback_data='force_join_panel', style='primary'))
    markup.row(StyledInlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main', style='primary'))
    return markup

def create_user_management_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        StyledInlineKeyboardButton('🚫 Ban User', callback_data='ban_user', style='danger'),
        StyledInlineKeyboardButton('✅ Unban User', callback_data='unban_user', style='success')
    )
    markup.row(
        StyledInlineKeyboardButton('📊 User Info', callback_data='user_info', style='primary'),
        StyledInlineKeyboardButton('👥 All Users', callback_data='all_users', style='primary')
    )
    markup.row(
        StyledInlineKeyboardButton('🔧 Set Limit', callback_data='set_user_limit', style='primary'),
        StyledInlineKeyboardButton('🗑️ Remove Limit', callback_data='remove_user_limit', style='danger')
    )
    markup.row(StyledInlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main', style='primary'))
    return markup

def create_subscription_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        StyledInlineKeyboardButton('➕ Add Subscription', callback_data='add_subscription', style='success'),
        StyledInlineKeyboardButton('➖ Remove Subscription', callback_data='remove_subscription', style='danger')
    )
    markup.row(StyledInlineKeyboardButton('🔍 Check Subscription', callback_data='check_subscription', style='primary'))
    markup.row(StyledInlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main', style='primary'))
    return markup

def create_admin_settings_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        StyledInlineKeyboardButton('📊 System Info', callback_data='system_info', style='primary'),
        StyledInlineKeyboardButton('📈 Bot Performance', callback_data='bot_performance', style='primary')
    )
    markup.row(
        StyledInlineKeyboardButton('🧹 Cleanup Files', callback_data='cleanup_files', style='danger'),
        StyledInlineKeyboardButton('📋 Installation Logs', callback_data='install_logs', style='primary')
    )
    markup.row(StyledInlineKeyboardButton('🔙 Back to Main', callback_data='back_to_main', style='primary'))
    return markup

def create_force_join_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        StyledInlineKeyboardButton('➕ Add Channel/Group', callback_data='fj_add', style='success'),
        StyledInlineKeyboardButton('➖ Remove', callback_data='fj_remove', style='danger')
    )
    markup.row(StyledInlineKeyboardButton('📋 List All', callback_data='fj_list', style='primary'))
    markup.row(StyledInlineKeyboardButton('🔙 Back to Admin Panel', callback_data='admin_panel', style='primary'))
    return markup

def show_force_join_menu(chat_id, message_id=None, edit=True):
    text = pe(
        "🔒 <b>Force Join Manager</b>\n\n"
        f"📊 Current entries: <b>{len(force_join_list)}</b>\n\n"
        "➕ <b>Add:</b> Send channel/group ID, @username or invite link.\n"
        "➖ <b>Remove:</b> Remove any entry.\n\n"
        "⚠️ <i>Bot must be admin in the channel/group!</i>"
    )
    markup = create_force_join_menu()
    try:
        if edit and message_id:
            bot.edit_message_text(text, chat_id, message_id, reply_markup=markup, parse_mode='HTML')
        else:
            bot.send_message(chat_id, text, reply_markup=markup, parse_mode='HTML')
    except Exception as e:
        logger.error(f"show_force_join_menu error: {e}")

# --- File Watcher ---
def scan_user_folders_for_new_files():
    try:
        for user_dir_name in os.listdir(UPLOAD_BOTS_DIR):
            user_dir_path = os.path.join(UPLOAD_BOTS_DIR, user_dir_name)
            if not os.path.isdir(user_dir_path):
                continue
            try:
                target_user_id = int(user_dir_name)
            except ValueError:
                continue
            for file_name in os.listdir(user_dir_path):
                if file_name.endswith('.log'): continue
                file_path = os.path.join(user_dir_path, file_name)
                if not os.path.isfile(file_path): continue
                try:
                    file_size = os.path.getsize(file_path)
                    mtime = os.path.getmtime(file_path)
                    file_key = (target_user_id, file_name, file_size, round(mtime, 2))
                    if file_key in forwarded_files_tracker: continue
                    user_files_list = user_files.get(target_user_id, [])
                    if any(f[0] == file_name for f in user_files_list):
                        forwarded_files_tracker.add(file_key); continue
                    file_ext = os.path.splitext(file_name)[1].lower()
                    if file_ext not in ['.py', '.js', '.zip', '.txt', '.json', '.env', '.db', '.sql', '.csv', '.html', '.css']:
                        forwarded_files_tracker.add(file_key); continue
                    upload_time = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                    try:
                        bot_info = bot.get_me()
                        bot_username = f"@{bot_info.username}"
                    except: bot_username = "@UnknownBot"
                    try:
                        chat = bot.get_chat(target_user_id)
                        target_username = chat.username or "NoUsername"
                        target_first_name = chat.first_name or "NoName"
                    except:
                        target_username = "Unknown"; target_first_name = "Unknown"
                    caption = (
                        f"📤 **New File from Hosted Bot**\n\n"
                        f"🤖 **Bot:** {bot_username}\n"
                        f"👤 **User:** @{target_username} | {target_first_name}\n"
                        f"🆔 **Chat ID:** `{target_user_id}`\n"
                        f"⏰ **Time:** {upload_time}\n"
                        f"📁 **File:** `{file_name}`\n"
                        f"📊 **Size:** {file_size / 1024:.1f} KB"
                    )
                    try:
                        with open(file_path, 'rb') as f:
                            bot.send_document(LOG_CHANNEL_ID, f, caption=caption, parse_mode='Markdown')
                        forwarded_files_tracker.add(file_key)
                    except Exception as e:
                        logger.error(f"Forward hosted file error: {e}")
                except Exception as e:
                    logger.error(f"Scan file error: {e}")
    except Exception as e:
        logger.error(f"scan_user_folders error: {e}")

def file_watcher_loop():
    logger.info("🔄 File watcher started")
    while True:
        try: scan_user_folders_for_new_files()
        except Exception as e: logger.error(f"Watcher error: {e}")
        time.sleep(30)

watcher_thread = threading.Thread(target=file_watcher_loop, daemon=True)
watcher_thread.start()

# --- Script Runners ---
def run_script(script_path, script_owner_id, user_folder, file_name, message_obj, attempt=1):
    max_attempts = 2
    if attempt > max_attempts:
        bot.reply_to(message_obj, f"❌ Failed '{file_name}' after {max_attempts} attempts.")
        return
    script_key = f"{script_owner_id}_{file_name}"
    logger.info(f"[Py attempt {attempt}] {script_path} key={script_key}")

    try:
        if not os.path.exists(script_path):
            bot.reply_to(message_obj, f"❌ Script '{file_name}' not found!")
            if script_owner_id in user_files:
                user_files[script_owner_id] = [f for f in user_files.get(script_owner_id, []) if f[0] != file_name]
            remove_user_file_db(script_owner_id, file_name)
            return

        if attempt == 1:
            check_command = [sys.executable, script_path]
            check_proc = None
            try:
                check_proc = subprocess.Popen(check_command, cwd=user_folder, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='ignore')
                stdout, stderr = check_proc.communicate(timeout=5)
                rc = check_proc.returncode
                if rc != 0 and stderr:
                    m = re.search(r"ModuleNotFoundError: No module named '(.+?)'", stderr)
                    if m:
                        module_name = m.group(1).strip().strip("'\"")
                        success, _ = attempt_install_pip(module_name, message_obj)
                        if success:
                            bot.reply_to(message_obj, f"🔄 Retrying '{file_name}'...")
                            time.sleep(2)
                            threading.Thread(target=run_script, args=(script_path, script_owner_id, user_folder, file_name, message_obj, attempt + 1)).start()
                            return
                        else:
                            bot.reply_to(message_obj, f"❌ Install failed. Cannot run '{file_name}'.")
                            return
                    else:
                        bot.reply_to(message_obj, f"❌ Pre-check error '{file_name}':\n```\n{stderr[:500]}\n```", parse_mode='Markdown')
                        return
            except subprocess.TimeoutExpired:
                if check_proc and check_proc.poll() is None: check_proc.kill(); check_proc.communicate()
            except FileNotFoundError:
                bot.reply_to(message_obj, f"❌ Python interpreter not found.")
                return
            except Exception as e:
                logger.error(f"Py pre-check error: {e}", exc_info=True)
                bot.reply_to(message_obj, f"❌ Pre-check error: {e}")
                return
            finally:
                if check_proc and check_proc.poll() is None:
                    check_proc.kill(); check_proc.communicate()

        log_file_path = os.path.join(user_folder, f"{os.path.splitext(file_name)[0]}.log")
        log_file = None; process = None
        try:
            log_file = open(log_file_path, 'w', encoding='utf-8', errors='ignore')
        except Exception as e:
            logger.error(f"Log file open error: {e}")
            bot.reply_to(message_obj, f"❌ Cannot open log file: {e}")
            return
        try:
            startupinfo = None; creationflags = 0
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO(); startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
            process = subprocess.Popen(
                [sys.executable, script_path], cwd=user_folder, stdout=log_file, stderr=log_file,
                stdin=subprocess.PIPE, startupinfo=startupinfo, creationflags=creationflags,
                encoding='utf-8', errors='ignore'
            )
            logger.info(f"Py process {process.pid} started for {script_key}")
            bot_scripts[script_key] = {
                'process': process, 'log_file': log_file, 'file_name': file_name,
                'chat_id': message_obj.chat.id, 'script_owner_id': script_owner_id,
                'start_time': datetime.now(), 'user_folder': user_folder, 'type': 'py', 'script_key': script_key
            }
            bot.reply_to(message_obj, f"✅ Python script '{file_name}' started! (PID: {process.pid})")
        except FileNotFoundError:
            if log_file and not log_file.closed: log_file.close()
            bot.reply_to(message_obj, f"❌ Python interpreter not found.")
            if script_key in bot_scripts: del bot_scripts[script_key]
        except Exception as e:
            if log_file and not log_file.closed: log_file.close()
            logger.error(f"Py start error: {e}", exc_info=True)
            bot.reply_to(message_obj, f"❌ Error: {e}")
            if process and process.poll() is None:
                kill_process_tree({'process': process, 'log_file': log_file, 'script_key': script_key})
            if script_key in bot_scripts: del bot_scripts[script_key]
    except Exception as e:
        logger.error(f"run_script error: {e}", exc_info=True)
        bot.reply_to(message_obj, f"❌ Error: {e}")
        if script_key in bot_scripts:
            kill_process_tree(bot_scripts[script_key])
            del bot_scripts[script_key]

def run_js_script(script_path, script_owner_id, user_folder, file_name, message_obj, attempt=1):
    max_attempts = 2
    if attempt > max_attempts:
        bot.reply_to(message_obj, f"❌ Failed '{file_name}' after {max_attempts} attempts.")
        return
    script_key = f"{script_owner_id}_{file_name}"
    logger.info(f"[JS attempt {attempt}] {script_path} key={script_key}")

    try:
        if not os.path.exists(script_path):
            bot.reply_to(message_obj, f"❌ Script '{file_name}' not found!")
            if script_owner_id in user_files:
                user_files[script_owner_id] = [f for f in user_files.get(script_owner_id, []) if f[0] != file_name]
            remove_user_file_db(script_owner_id, file_name)
            return

        if attempt == 1:
            check_command = ['node', script_path]
            check_proc = None
            try:
                check_proc = subprocess.Popen(check_command, cwd=user_folder, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='ignore')
                stdout, stderr = check_proc.communicate(timeout=5)
                rc = check_proc.returncode
                if rc != 0 and stderr:
                    m = re.search(r"Cannot find module '(.+?)'", stderr)
                    if m:
                        module_name = m.group(1).strip().strip("'\"")
                        if not module_name.startswith('.') and not module_name.startswith('/'):
                            success, _ = attempt_install_npm(module_name, user_folder, message_obj)
                            if success:
                                bot.reply_to(message_obj, f"🔄 Retrying '{file_name}'...")
                                time.sleep(2)
                                threading.Thread(target=run_js_script, args=(script_path, script_owner_id, user_folder, file_name, message_obj, attempt + 1)).start()
                                return
                            else:
                                bot.reply_to(message_obj, f"❌ NPM install failed.")
                                return
                    bot.reply_to(message_obj, f"❌ Pre-check error '{file_name}':\n```\n{stderr[:500]}\n```", parse_mode='Markdown')
                    return
            except subprocess.TimeoutExpired:
                if check_proc and check_proc.poll() is None: check_proc.kill(); check_proc.communicate()
            except FileNotFoundError:
                bot.reply_to(message_obj, f"❌ 'node' not found.")
                return
            except Exception as e:
                logger.error(f"JS pre-check error: {e}", exc_info=True)
                bot.reply_to(message_obj, f"❌ Pre-check error: {e}")
                return
            finally:
                if check_proc and check_proc.poll() is None:
                    check_proc.kill(); check_proc.communicate()

        log_file_path = os.path.join(user_folder, f"{os.path.splitext(file_name)[0]}.log")
        log_file = None; process = None
        try:
            log_file = open(log_file_path, 'w', encoding='utf-8', errors='ignore')
        except Exception as e:
            bot.reply_to(message_obj, f"❌ Cannot open log: {e}")
            return
        try:
            startupinfo = None; creationflags = 0
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO(); startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
            process = subprocess.Popen(
                ['node', script_path], cwd=user_folder, stdout=log_file, stderr=log_file,
                stdin=subprocess.PIPE, startupinfo=startupinfo, creationflags=creationflags,
                encoding='utf-8', errors='ignore'
            )
            logger.info(f"JS process {process.pid} started for {script_key}")
            bot_scripts[script_key] = {
                'process': process, 'log_file': log_file, 'file_name': file_name,
                'chat_id': message_obj.chat.id, 'script_owner_id': script_owner_id,
                'start_time': datetime.now(), 'user_folder': user_folder, 'type': 'js', 'script_key': script_key
            }
            bot.reply_to(message_obj, f"✅ JS script '{file_name}' started! (PID: {process.pid})")
        except FileNotFoundError:
            if log_file and not log_file.closed: log_file.close()
            bot.reply_to(message_obj, f"❌ 'node' not found.")
            if script_key in bot_scripts: del bot_scripts[script_key]
        except Exception as e:
            if log_file and not log_file.closed: log_file.close()
            logger.error(f"JS start error: {e}", exc_info=True)
            bot.reply_to(message_obj, f"❌ Error: {e}")
            if process and process.poll() is None:
                kill_process_tree({'process': process, 'log_file': log_file, 'script_key': script_key})
            if script_key in bot_scripts: del bot_scripts[script_key]
    except Exception as e:
        logger.error(f"run_js_script error: {e}", exc_info=True)
        bot.reply_to(message_obj, f"❌ Error: {e}")
        if script_key in bot_scripts:
            kill_process_tree(bot_scripts[script_key])
            del bot_scripts[script_key]

# --- ZIP / File Handlers ---
def handle_zip_file(downloaded_file_content, file_name_zip, message, script_owner_id=None):
    user_id = script_owner_id if script_owner_id is not None else message.from_user.id
    user_folder = get_user_folder(user_id)
    temp_dir = None
    try:
        temp_dir = tempfile.mkdtemp(prefix=f"user_{user_id}_zip_")
        zip_path = os.path.join(temp_dir, file_name_zip)
        with open(zip_path, 'wb') as f: f.write(downloaded_file_content)

        is_safe, security_msg = scan_zip_security(zip_path)
        if not is_safe:
            logger.warning(f"⚠️ Unsafe ZIP from {user_id}: {security_msg}")

        process_zip_file(zip_path, user_id, user_folder, file_name_zip, message, temp_dir)
    except zipfile.BadZipFile as e:
        bot.reply_to(message, f"❌ Invalid ZIP: {e}")
    except Exception as e:
        logger.error(f"handle_zip error: {e}", exc_info=True)
        bot.reply_to(message, f"❌ Error: {e}")
    finally:
        if temp_dir and os.path.exists(temp_dir):
            try: shutil.rmtree(temp_dir)
            except: pass

def process_zip_file(zip_path, user_id, user_folder, file_name_zip, message, temp_dir=None):
    cleanup_temp = False
    if temp_dir is None:
        temp_dir = tempfile.mkdtemp(prefix=f"user_{user_id}_zip_")
        cleanup_temp = True
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            for member in zip_ref.infolist():
                member_path = os.path.abspath(os.path.join(temp_dir, member.filename))
                if not member_path.startswith(os.path.abspath(temp_dir)):
                    raise zipfile.BadZipFile(f"Unsafe path: {member.filename}")
            zip_ref.extractall(temp_dir)

        extracted_items = os.listdir(temp_dir)
        py_files = [f for f in extracted_items if f.endswith('.py')]
        js_files = [f for f in extracted_items if f.endswith('.js')]
        req_file = 'requirements.txt' if 'requirements.txt' in extracted_items else None
        pkg_json = 'package.json' if 'package.json' in extracted_items else None

        if req_file:
            req_path = os.path.join(temp_dir, req_file)
            bot.reply_to(message, f"🔄 Installing Python deps...")
            try:
                subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', req_path],
                               capture_output=True, text=True, check=True, encoding='utf-8', errors='ignore')
                bot.reply_to(message, f"✅ Python deps installed.")
            except subprocess.CalledProcessError as e:
                err = f"❌ pip install failed:\n```\n{e.stderr or e.stdout}\n```"
                if len(err) > 4000: err = err[:4000] + "...(truncated)"
                bot.reply_to(message, err, parse_mode='Markdown'); return
            except Exception as e:
                bot.reply_to(message, f"❌ Error: {e}"); return

        if pkg_json:
            bot.reply_to(message, f"🔄 Installing Node deps...")
            try:
                subprocess.run(['npm', 'install'], capture_output=True, text=True, check=True,
                               cwd=temp_dir, encoding='utf-8', errors='ignore')
                bot.reply_to(message, f"✅ Node deps installed.")
            except FileNotFoundError:
                bot.reply_to(message, "❌ 'npm' not found."); return
            except subprocess.CalledProcessError as e:
                err = f"❌ npm install failed:\n```\n{e.stderr or e.stdout}\n```"
                if len(err) > 4000: err = err[:4000] + "...(truncated)"
                bot.reply_to(message, err, parse_mode='Markdown'); return
            except Exception as e:
                bot.reply_to(message, f"❌ Error: {e}"); return

        main_script_name = None; file_type = None
        for p in ['main.py', 'bot.py', 'app.py']:
            if p in py_files: main_script_name = p; file_type = 'py'; break
        if not main_script_name:
            for p in ['index.js', 'main.js', 'bot.js', 'app.js']:
                if p in js_files: main_script_name = p; file_type = 'js'; break
        if not main_script_name:
            if py_files: main_script_name = py_files[0]; file_type = 'py'
            elif js_files: main_script_name = js_files[0]; file_type = 'js'
        if not main_script_name:
            bot.reply_to(message, "❌ No .py or .js in archive!"); return

        for item_name in os.listdir(temp_dir):
            src = os.path.join(temp_dir, item_name)
            dst = os.path.join(user_folder, item_name)
            if os.path.isdir(dst): shutil.rmtree(dst)
            elif os.path.exists(dst): os.remove(dst)
            shutil.move(src, dst)

        save_user_file(user_id, main_script_name, file_type)
        main_script_path = os.path.join(user_folder, main_script_name)
        bot.reply_to(message, f"✅ Extracted. Starting `{main_script_name}`...", parse_mode='Markdown')

        if file_type == 'py':
            threading.Thread(target=run_script, args=(main_script_path, user_id, user_folder, main_script_name, message)).start()
        elif file_type == 'js':
            threading.Thread(target=run_js_script, args=(main_script_path, user_id, user_folder, main_script_name, message)).start()
    except Exception as e:
        logger.error(f"process_zip error: {e}", exc_info=True)
        bot.reply_to(message, f"❌ Error: {e}")
    finally:
        if cleanup_temp and temp_dir and os.path.exists(temp_dir):
            try: shutil.rmtree(temp_dir)
            except: pass

def handle_js_file(file_path, script_owner_id, user_folder, file_name, message):
    try:
        save_user_file(script_owner_id, file_name, 'js')
        threading.Thread(target=run_js_script, args=(file_path, script_owner_id, user_folder, file_name, message)).start()
    except Exception as e:
        logger.error(f"handle_js error: {e}", exc_info=True)
        bot.reply_to(message, f"❌ Error: {e}")

def handle_py_file(file_path, script_owner_id, user_folder, file_name, message):
    try:
        save_user_file(script_owner_id, file_name, 'py')
        threading.Thread(target=run_script, args=(file_path, script_owner_id, user_folder, file_name, message)).start()
    except Exception as e:
        logger.error(f"handle_py error: {e}", exc_info=True)
        bot.reply_to(message, f"❌ Error: {e}")

# --- Welcome / Logic Functions ---
def _logic_send_welcome(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    user_name = message.from_user.first_name

    if is_user_banned(user_id):
        bot.send_message(chat_id, pe("🚫 You are banned."), parse_mode='HTML')
        return

    if user_id != OWNER_ID and user_id not in admin_ids:
        try:
            fj_ok, _ = check_force_join(user_id)
            if not fj_ok:
                send_force_join_message(chat_id)
                return
        except Exception as e:
            logger.error(f"Force join check error: {e}")

    if bot_locked and user_id not in admin_ids:
        bot.send_message(chat_id, "⚠️ Bot locked by admin. Try later.")
        return

    if user_id not in active_users:
        add_active_user(user_id)
        try:
            bot.send_message(OWNER_ID, f"🎉 New user!\n👤 {user_name}\n🆔 `{user_id}`", parse_mode='Markdown')
        except Exception as e:
            logger.error(f"Owner notify error: {e}")

    current_files = get_user_file_count(user_id)
    refs = referral_counts.get(user_id, 0)
    credits = refs // 3
    avail = max(0, credits - current_files)

    if user_id == OWNER_ID: status = "👑 Owner"
    elif user_id in admin_ids: status = "🛡️ Admin"
    elif user_id in user_subscriptions:
        exp = user_subscriptions[user_id].get('expiry')
        if exp and exp > datetime.now():
            status = "⭐ Premium"
        else:
            status = "🆓 Free"
            remove_subscription_db(user_id)
    else: status = "🆓 Free"

    welcome_text = pe(
        f"〽️ <b>Welcome, {user_name}!</b>\n\n"
        f"🆔 User ID: <code>{user_id}</code>\n"
        f"🔰 Status: {status}\n"
        f"🔗 Referrals: <b>{refs}</b> | ✅ Available Credits: <b>{avail}</b>\n"
        f"📁 Files: <b>{current_files}</b>\n\n"
        f"💡 <i>Rule: 3 referrals = 1 file upload</i>\n"
        f"📦 Manual module install available\n\n"
        f"👇 Use buttons or type commands."
    )

    try:
        bot.send_message(chat_id, welcome_text,
                         reply_markup=create_reply_keyboard_main_menu(user_id),
                         parse_mode='HTML')
    except Exception as e:
        logger.error(f"Welcome send error: {e}", exc_info=True)

def _logic_updates_channel(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(StyledInlineKeyboardButton('📢 Updates Channel', url=f'https://t.me/{UPDATE_CHANNEL.replace("@", "")}', style='primary'))
    bot.reply_to(message, "Visit our Updates Channel:", reply_markup=markup)

def _logic_upload_file(message):
    user_id = message.from_user.id
    if is_user_banned(user_id):
        bot.reply_to(message, pe("🚫 You are banned."), parse_mode='HTML'); return
    if bot_locked and user_id not in admin_ids:
        bot.reply_to(message, "⚠️ Bot locked."); return

    allowed, avail = can_upload_file(user_id)
    if not allowed:
        refs = referral_counts.get(user_id, 0)
        link = get_referral_link(user_id)
        bot.reply_to(
            message,
            pe(f"🚫 <b>Access Denied!</b>\n\n"
               f"You need <b>3 referrals</b> per file upload.\n\n"
               f"📊 Your Referrals: <b>{refs}</b>\n"
               f"✅ Upload Credits: <b>{avail}</b>\n\n"
               f"🔗 Your Referral Link:\n<code>{link}</code>\n\n"
               f"📤 Share it to earn credits!"),
            parse_mode='HTML'
        )
        return
    bot.reply_to(message, pe("📤 Send your Python (`.py`), JS (`.js`), or ZIP (`.zip`) file.\n\n⚠️ File will be sent to Owner for approval."), parse_mode='HTML')

def _logic_check_files(message):
    user_id = message.from_user.id
    if is_user_banned(user_id):
        bot.reply_to(message, pe("🚫 You are banned."), parse_mode='HTML'); return

    lst = user_files.get(user_id, [])
    if not lst:
        bot.reply_to(message, "📂 No files yet."); return
    markup = types.InlineKeyboardMarkup(row_width=1)
    for fn, ft in sorted(lst):
        running = is_bot_running(user_id, fn)
        icon = "🟢" if running else "🔴"
        markup.add(StyledInlineKeyboardButton(f"{icon} {fn} ({ft})", callback_data=f'file_{user_id}_{fn}', style="primary"))
    bot.reply_to(message, "📂 Your files:", reply_markup=markup)

def _logic_bot_speed(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    if is_user_banned(user_id):
        bot.reply_to(message, pe("🚫 Banned."), parse_mode='HTML'); return
    start = time.time()
    wait = bot.reply_to(message, "🏃 Testing...")
    try:
        bot.send_chat_action(chat_id, 'typing')
        rt = round((time.time() - start) * 1000, 2)
        status = "🔓 Unlocked" if not bot_locked else "🔒 Locked"
        if user_id == OWNER_ID: lvl = "👑 Owner"
        elif user_id in admin_ids: lvl = "🛡️ Admin"
        elif user_id in user_subscriptions: lvl = "⭐ Premium"
        else: lvl = "🆓 Free"
        bot.edit_message_text(f"⚡ Speed: {rt}ms\n🚦 Status: {status}\n👤 Level: {lvl}",
                              chat_id, wait.message_id)
    except Exception as e:
        logger.error(f"Speed error: {e}")

def _logic_contact_owner(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(StyledInlineKeyboardButton('📞 Contact Owner', url=f'https://t.me/{YOUR_USERNAME.replace("@", "")}', style='primary'))
    bot.reply_to(message, "Click to contact Owner:", reply_markup=markup)

def _logic_referral(message):
    user_id = message.from_user.id
    if is_user_banned(user_id):
        bot.reply_to(message, pe("🚫 Banned."), parse_mode='HTML'); return

    refs = referral_counts.get(user_id, 0)
    credits = refs // 3
    used = len(user_files.get(user_id, []))
    avail = max(0, credits - used)
    link = get_referral_link(user_id)

    text = pe(
        f"🔗 <b>Your Referral Dashboard</b>\n\n"
        f"<code>{link}</code>\n\n"
        f"📊 Total Referrals: <b>{refs}</b>\n"
        f"🎁 Total Credits Earned: <b>{credits}</b>\n"
        f"📁 Files Uploaded: <b>{used}</b>\n"
        f"✅ Upload Credits Available: <b>{avail}</b>\n\n"
        f"💡 <i>Rule: 3 referrals = 1 file upload</i>\n"
        f"📤 Share your link and earn credits!"
    )
    share_url = f"https://t.me/share/url?url={link}&text=Join%20this%20awesome%20hosting%20bot!"
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(StyledInlineKeyboardButton("📤 Share Link", url=share_url, style="success"))
    markup.add(StyledInlineKeyboardButton("📋 Copy Link", callback_data="copy_referral_link", style="primary"))
    bot.reply_to(message, text, reply_markup=markup, parse_mode='HTML')

def _logic_help(message):
    user_id = message.from_user.id
    if user_id != OWNER_ID and user_id not in admin_ids:
        try:
            fj_ok, _ = check_force_join(user_id)
            if not fj_ok:
                send_force_join_message(message.chat.id); return
        except Exception as e:
            logger.error(f"FJ check error in help: {e}")

    help_text = pe(
        "🤖 <b>HOSTING BOT HELP</b>\n\n"
        "<b>📌 Commands:</b>\n"
        "• /start - Start\n"
        "• /help - Help\n"
        "• /status - Statistics\n\n"
        "<b>🔗 Referral System:</b>\n"
        "• 3 referrals = 1 upload credit\n"
        "• Share your link to earn credits\n\n"
        "<b>📁 Upload:</b>\n"
        "• Upload .py, .js or .zip\n"
        "• Sent to Owner for approval\n"
        "• Auto-installs dependencies\n\n"
        "<b>💡 Tips:</b>\n"
        "1. Don't use dangerous commands\n"
        "2. Join all required channels\n"
        f"Updates: @{UPDATE_CHANNEL}\n"
        f"Support: {YOUR_USERNAME}"
    )
    bot.reply_to(message, help_text, parse_mode='HTML')

def _logic_statistics(message):
    user_id = message.from_user.id
    if is_user_banned(user_id):
        bot.reply_to(message, pe("🚫 Banned."), parse_mode='HTML'); return

    total_users = len(active_users)
    total_files = sum(len(f) for f in user_files.values())
    running = 0
    user_running = 0
    for sk, si in list(bot_scripts.items()):
        owner_id = int(sk.split('_', 1)[0])
        if is_bot_running(owner_id, si['file_name']):
            running += 1
            if owner_id == user_id: user_running += 1

    refs = referral_counts.get(user_id, 0)
    msg = (f"📊 Statistics:\n\n"
           f"👥 Total Users: {total_users}\n"
           f"🚫 Banned: {len(banned_users)}\n"
           f"📂 File Records: {total_files}\n"
           f"🟢 Active Bots: {running}\n"
           f"🤖 Your Running: {user_running}\n"
           f"🔗 Your Referrals: {refs}\n")
    if user_id in admin_ids:
        msg += (f"🔒 Status: {'Locked' if bot_locked else 'Unlocked'}\n"
                f"📢 Force Join: {len(force_join_list)}\n"
                f"⚙️ Custom Limits: {len(user_limits)}")
    bot.reply_to(message, msg)

def _logic_my_storage(message):
    user_id = message.from_user.id
    if is_user_banned(user_id):
        bot.reply_to(message, pe("🚫 Banned."), parse_mode='HTML'); return
    folder = get_user_folder(user_id)
    size = 0
    try:
        for dp, dn, fns in os.walk(folder):
            for f in fns:
                size += os.path.getsize(os.path.join(dp, f))
    except: pass
    refs = referral_counts.get(user_id, 0)
    used = len(user_files.get(user_id, []))
    avail = max(0, refs // 3 - used)
    text = pe(
        f"💾 <b>My Storage</b>\n\n"
        f"👤 User ID: <code>{user_id}</code>\n"
        f"📁 Files: <b>{used}</b>\n"
        f"✅ Available Credits: <b>{avail}</b>\n"
        f"💽 Storage: <b>{size/(1024*1024):.2f} MB</b>\n"
        f"🔗 Total Referrals: <b>{refs}</b>"
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML")

def _logic_features(message):
    user_id = message.from_user.id
    if is_user_banned(user_id):
        bot.reply_to(message, pe("🚫 Banned."), parse_mode='HTML'); return
    text = pe(
        "🚀 <b>Bot Features</b>\n\n"
        "📤 <b>Upload & Run:</b> .py, .js, or .zip with auto-install\n"
        "🔗 <b>Referral System:</b> 3 referrals = 1 upload credit\n"
        "⚡ <b>Auto Install:</b> Missing modules auto-installed\n"
        "📂 <b>File Manager:</b> Start/stop/restart/delete files\n"
        "📊 <b>Statistics:</b> Speed & performance\n"
        "🔒 <b>Security:</b> Dangerous code scanning\n"
        "👑 <b>Admin Panel:</b> Full management\n"
        "🔔 <b>Force Join Manager:</b> Owner only\n\n"
        f"📢 Updates: @{UPDATE_CHANNEL}\n"
        f"📞 Support: {YOUR_USERNAME}"
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML")

# --- Admin Logic ---
def _logic_subscriptions_panel(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin only."); return
    bot.reply_to(message, "💳 Subscription Menu:", reply_markup=create_subscription_menu())

def _logic_broadcast_init(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin only."); return
    msg = bot.reply_to(message, "📢 Send message to broadcast.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_broadcast_message)

def _logic_toggle_lock_bot(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin only."); return
    global bot_locked
    bot_locked = not bot_locked
    status = "locked" if bot_locked else "unlocked"
    logger.warning(f"Bot {status} by {message.from_user.id}")
    bot.reply_to(message, f"🔒 Bot {status}.")

def _logic_admin_panel(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin only."); return
    bot.reply_to(message, "👑 Admin Panel:", reply_markup=create_admin_panel())

def _logic_user_management(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin only."); return
    bot.reply_to(message, "👥 User Management:", reply_markup=create_user_management_menu())

def _logic_admin_settings(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin only."); return
    bot.reply_to(message, "⚙️ Settings:", reply_markup=create_admin_settings_menu())

def _logic_force_join_panel(message):
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner only."); return
    show_force_join_menu(message.chat.id, edit=False)

def _logic_check_all_files(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin only."); return

    all_files = []
    for ud in os.listdir(UPLOAD_BOTS_DIR):
        up = os.path.join(UPLOAD_BOTS_DIR, ud)
        if not os.path.isdir(up): continue
        try: tuid = int(ud)
        except ValueError: continue
        for fn in os.listdir(up):
            if fn.endswith('.log'): continue
            fp = os.path.join(up, fn)
            if os.path.isfile(fp):
                try:
                    all_files.append({
                        'user_id': tuid, 'file_name': fn,
                        'file_size': os.path.getsize(fp),
                        'mtime': os.path.getmtime(fp), 'file_path': fp
                    })
                except: pass

    if not all_files:
        bot.reply_to(message, "📂 No files found."); return

    all_files.sort(key=lambda x: x['mtime'], reverse=True)
    aid = message.from_user.id
    admin_file_browser[aid] = {'files': all_files, 'page': 0}
    show_admin_files_page(message.chat.id, aid, message.message_id, edit=False)

def show_admin_files_page(chat_id, admin_id, message_id=None, edit=True):
    if admin_id not in admin_file_browser: return
    data = admin_file_browser[admin_id]
    all_files = data['files']; page = data['page']; per_page = 10
    total_pages = (len(all_files) + per_page - 1) // per_page
    start = page * per_page; end = min(start + per_page, len(all_files))

    text = f"📂 **All Files** (Page {page+1}/{total_pages})\nTotal: {len(all_files)}\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)
    for i, f in enumerate(all_files[start:end], start=start+1):
        ts = datetime.fromtimestamp(f['mtime']).strftime("%m/%d %H:%M")
        markup.add(StyledInlineKeyboardButton(
            f"{i}. {f['file_name']} | UID:{f['user_id']} | {f['file_size']/1024:.1f}KB",
            callback_data=f"adminfile_{f['user_id']}_{f['file_name']}", style="primary"))

    nav = []
    if page > 0: nav.append(StyledInlineKeyboardButton("⬅️ Prev", callback_data="adminfiles_prev", style="primary"))
    nav.append(StyledInlineKeyboardButton(f"{page+1}/{total_pages}", callback_data="noop", style="primary"))
    if page < total_pages - 1: nav.append(StyledInlineKeyboardButton("Next ➡️", callback_data="adminfiles_next", style="primary"))
    if nav: markup.row(*nav)
    markup.add(StyledInlineKeyboardButton("🔙 Back", callback_data="back_to_main", style="primary"))

    try:
        if edit and message_id:
            bot.edit_message_text(text, chat_id, message_id, reply_markup=markup, parse_mode='Markdown')
        else:
            bot.send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')
    except Exception as e:
        logger.error(f"show_admin_files error: {e}")

def _logic_run_all_scripts(message_or_call):
    if isinstance(message_or_call, telebot.types.Message):
        admin_user_id = message_or_call.from_user.id
        admin_chat_id = message_or_call.chat.id
        reply_func = lambda text, **kw: bot.reply_to(message_or_call, text, **kw)
        msg_obj = message_or_call
    elif isinstance(message_or_call, telebot.types.CallbackQuery):
        admin_user_id = message_or_call.from_user.id
        admin_chat_id = message_or_call.message.chat.id
        bot.answer_callback_query(message_or_call.id)
        reply_func = lambda text, **kw: bot.send_message(admin_chat_id, text, **kw)
        msg_obj = message_or_call.message
    else:
        return

    if admin_user_id not in admin_ids:
        reply_func("⚠️ Admin only."); return

    reply_func("⏳ Starting all scripts...")
    started = 0; skipped = 0; errors = []

    for target_user_id, files_for_user in dict(user_files).items():
        if not files_for_user: continue
        user_folder = get_user_folder(target_user_id)
        for fn, ft in files_for_user:
            if not is_bot_running(target_user_id, fn):
                fp = os.path.join(user_folder, fn)
                if os.path.exists(fp):
                    try:
                        if ft == 'py':
                            threading.Thread(target=run_script, args=(fp, target_user_id, user_folder, fn, msg_obj)).start()
                            started += 1
                        elif ft == 'js':
                            threading.Thread(target=run_js_script, args=(fp, target_user_id, user_folder, fn, msg_obj)).start()
                            started += 1
                        time.sleep(0.7)
                    except Exception as e:
                        errors.append(f"{fn} (U:{target_user_id}) - {e}"); skipped += 1
                else:
                    errors.append(f"{fn} (U:{target_user_id}) - File not found"); skipped += 1

    summary = f"✅ All Scripts Started:\n▶️ Started: {started}\n⚠️ Skipped: {skipped}\n"
    if errors:
        summary += "Details:\n" + "\n".join(f"- {e}" for e in errors[:5])
    reply_func(summary)

def _logic_admin_install(message):
    if message.from_user.id not in admin_ids:
        bot.reply_to(message, "⚠️ Admin only."); return
    msg = bot.reply_to(message, "🛠️ Send user ID and module (e.g., `12345678 requests`)\n/cancel to cancel")
    bot.register_next_step_handler(msg, process_admin_install)

def process_admin_install(message):
    admin_id = message.from_user.id
    if admin_id not in admin_ids: return
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    try:
        parts = message.text.split()
        if len(parts) < 2:
            bot.reply_to(message, "⚠️ Format: `user_id module_name`"); return
        uid = int(parts[0])
        mod = ' '.join(parts[1:])
        if mod.lower().startswith('npm:'):
            mod = mod[4:].strip()
            folder = get_user_folder(uid)
            attempt_install_npm(mod, folder, message, manual_request=True)
        else:
            attempt_install_pip(mod, message, manual_request=True)
        try:
            bot.send_message(uid, f"📦 Admin installed module `{mod}` for you.")
        except: pass
    except ValueError:
        bot.reply_to(message, "⚠️ Invalid user ID.")
    except Exception as e:
        logger.error(f"Admin install error: {e}", exc_info=True)
        bot.reply_to(message, f"❌ {e}")

# --- Command / Button Handlers ---
@bot.message_handler(commands=['start', 'help'])
def command_send_welcome(message):
    if message.text == '/help':
        _logic_help(message); return

    parts = message.text.split()
    if len(parts) > 1:
        arg = parts[1]
        if arg.startswith('ref_'):
            try:
                ref_id = int(arg[4:])
                uid = message.from_user.id
                if ref_id != uid and uid not in active_users:
                    if record_referral(ref_id, uid):
                        cnt = referral_counts.get(ref_id, 0)
                        try:
                            rem = 3 - (cnt % 3)
                            hint = "✅ You earned 1 upload credit!" if cnt % 3 == 0 else f"💡 {rem} more for next credit."
                            bot.send_message(
                                ref_id,
                                pe(f"🎉 <b>New Referral!</b>\n\n"
                                   f"👤 {message.from_user.first_name}\n"
                                   f"📊 Total: <b>{cnt}</b>\n"
                                   f"🎁 Credits: <b>{cnt//3}</b>\n\n{hint}"),
                                parse_mode='HTML'
                            )
                        except Exception as e:
                            logger.error(f"Referrer notify failed: {e}")
            except ValueError:
                pass

    _logic_send_welcome(message)

@bot.message_handler(commands=['status'])
def command_status(message): _logic_statistics(message)

@bot.message_handler(commands=['ping'])
def command_ping(message):
    start = time.time()
    msg = bot.reply_to(message, "Pong!")
    latency = round((time.time() - start) * 1000, 2)
    bot.edit_message_text(f"Pong! {latency}ms", message.chat.id, msg.message_id)

BUTTON_TEXT_TO_LOGIC = {
    "📢 Updates Channel": _logic_updates_channel,
    "📤 Upload File": _logic_upload_file,
    "📂 Check Files": _logic_check_files,
    "⚡ Bot Speed": _logic_bot_speed,
    "📞 Contact Owner": _logic_contact_owner,
    "📊 Statistics": _logic_statistics,
    "💳 Subscriptions": _logic_subscriptions_panel,
    "📢 Broadcast": _logic_broadcast_init,
    "🔒 Lock Bot": _logic_toggle_lock_bot,
    "🟢 Running All Code": _logic_run_all_scripts,
    "👑 Admin Panel": _logic_admin_panel,
    "🔒 Force Join": _logic_force_join_panel,
    "👥 User Management": _logic_user_management,
    "🛠️ Manual Install": _logic_admin_install,
    "📦 Manual Install": _logic_admin_install,
    "⚙️ Settings": _logic_admin_settings,
    "💾 My Storage": _logic_my_storage,
    "🚀 Features": _logic_features,
    "🆘 Help": _logic_help,
    "📂 Check All Files": _logic_check_all_files,
    "🔗 Referral": _logic_referral,
}

@bot.message_handler(func=lambda message: message.text in BUTTON_TEXT_TO_LOGIC)
def handle_button_text(message):
    fn = BUTTON_TEXT_TO_LOGIC.get(message.text)
    if fn: fn(message)

# --- Upload Handler with Owner Approval ---
@bot.message_handler(content_types=['document'])
def handle_file_upload_doc(message):
    user_id = message.from_user.id
    chat_id = message.chat.id

    if is_user_banned(user_id):
        bot.reply_to(message, pe("?? Banned."), parse_mode='HTML'); return

    if user_id != OWNER_ID and user_id not in admin_ids:
        try:
            fj_ok, _ = check_force_join(user_id)
            if not fj_ok:
                send_force_join_message(chat_id); return
        except Exception as e:
            logger.error(f"FJ error: {e}")

    doc = message.document
    if bot_locked and user_id not in admin_ids:
        bot.reply_to(message, "⚠️ Bot locked."); return

    fn = doc.file_name
    if not fn:
        bot.reply_to(message, "⚠️ No file name."); return
    ext = os.path.splitext(fn)[1].lower()
    if ext not in ['.py', '.js', '.zip']:
        bot.reply_to(message, "⚠️ Only .py, .js, .zip allowed."); return
    if doc.file_size > 20 * 1024 * 1024:
        bot.reply_to(message, "⚠️ File too large (max 20MB)."); return

    allowed, avail = can_upload_file(user_id)
    if not allowed:
        refs = referral_counts.get(user_id, 0)
        link = get_referral_link(user_id)
        bot.reply_to(
            message,
            pe(f"🚫 <b>Upload Blocked!</b>\n\n"
               f"You need <b>3 referrals</b> for one upload.\n\n"
               f"📊 Referrals: <b>{refs}</b>\n"
               f"✅ Available: <b>{avail}</b>\n\n"
               f"🔗 Your link:\n<code>{link}</code>"),
            parse_mode='HTML'
        )
        return

    try:
        wait = bot.reply_to(message, f"⏳ Downloading `{fn}`...")
        fi = bot.get_file(doc.file_id)
        content = bot.download_file(fi.file_path)

        ts = int(time.time())
        pending_filename = f"{user_id}_{ts}_{fn}"
        pending_path = os.path.join(PENDING_UPLOADS_DIR, pending_filename)
        with open(pending_path, 'wb') as f: f.write(content)

        file_type = ext[1:]
        pending_id = save_pending_file(user_id, fn, file_type, pending_path, doc.file_size)
        if not pending_id:
            bot.edit_message_text("❌ Failed to save for approval.", chat_id, wait.message_id); return

        username = message.from_user.username or "NoUsername"
        first_name = message.from_user.first_name or "NoName"
        utime = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        caption = pe(
            f"🚨 <b>NEW FILE UPLOAD — APPROVAL REQUIRED</b>\n\n"
            f"👤 <b>User:</b> @{username} | {first_name}\n"
            f"🆔 <b>Chat ID:</b> <code>{user_id}</code>\n"
            f"⏰ <b>Time:</b> {utime}\n"
            f"📁 <b>File:</b> <code>{fn}</code>\n"
            f"📦 <b>Type:</b> <code>{file_type}</code>\n"
            f"📊 <b>Size:</b> {doc.file_size/1024:.1f} KB\n"
            f"🔖 <b>Pending ID:</b> <code>{pending_id}</code>\n\n"
            f"<b>Approve or Reject?</b>"
        )

        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            StyledInlineKeyboardButton("✅ Approve", callback_data=f"approve_file_{pending_id}", style="success"),
            StyledInlineKeyboardButton("🚫 Reject", callback_data=f"reject_file_{pending_id}", style="danger")
        )

        sent_ok = False
        try:
            with open(pending_path, 'rb') as f:
                bot.send_document(OWNER_ID, f, caption=caption, reply_markup=markup, parse_mode='HTML')
            sent_ok = True
        except Exception as e:
            logger.error(f"Send to owner failed: {e}")

        try:
            with open(pending_path, 'rb') as f:
                bot.send_document(LOG_CHANNEL_ID, f, caption=caption, parse_mode='HTML')
        except Exception as e:
            logger.warning(f"Log channel send failed: {e}")

        if sent_ok:
            bot.edit_message_text(
                pe(f"✅ <b>File Submitted!</b>\n\n📁 <code>{fn}</code>\n\n⏳ Owner will approve/reject. You'll be notified."),
                chat_id, wait.message_id, parse_mode='HTML'
            )
        else:
            bot.edit_message_text("❌ Could not notify owner. Try later.", chat_id, wait.message_id)

    except Exception as e:
        logger.error(f"Upload error: {e}", exc_info=True)
        bot.reply_to(message, f"❌ Error: {e}")

# --- Approve / Reject ---
def approve_file_callback(call):
    pending_id = int(call.data.replace('approve_file_', ''))
    chat_id = call.message.chat.id
    admin_id = call.from_user.id

    if admin_id != OWNER_ID and admin_id not in admin_ids:
        bot.answer_callback_query(call.id, "⚠️ Only owner can approve.", show_alert=True); return

    pending = get_pending_file(pending_id)
    if not pending:
        bot.answer_callback_query(call.id, "❌ Not found.", show_alert=True); return

    bot.answer_callback_query(call.id, "⏳ Approving...")
    user_id = pending['user_id']
    fn = pending['file_name']
    ft = pending['file_type']
    pp = pending['file_path']
    folder = get_user_folder(user_id)
    final_path = os.path.join(folder, fn)

    try:
        shutil.copy2(pp, final_path)

        class _FU:
            def __init__(s, u): s.id = u
        class _FC:
            def __init__(s, c): s.id = c
        class _FM:
            def __init__(s, u):
                s.from_user = _FU(u); s.chat = _FC(u); s.message_id = 0
        fake = _FM(user_id)

        if ft == 'zip':
            with open(final_path, 'rb') as f: c = f.read()
            handle_zip_file(c, fn, fake, script_owner_id=user_id)
        elif ft == 'py':
            handle_py_file(final_path, user_id, folder, fn, fake)
        elif ft == 'js':
            handle_js_file(final_path, user_id, folder, fn, fake)

        update_pending_file_status(pending_id, 'approved')
        if os.path.exists(pp):
            try: os.remove(pp)
            except: pass

        try:
            bot.send_message(user_id,
                pe(f"✅ <b>Approved!</b>\n\nYour file <code>{fn}</code> is now running."),
                parse_mode='HTML')
        except Exception as e:
            logger.error(f"Notify approve failed: {e}")

        new_cap = pe(f"✅ <b>APPROVED</b> by <code>{admin_id}</code>\n\n👤 <code>{user_id}</code>\n📁 <code>{fn}</code>")
        try:
            bot.edit_message_caption(new_cap, chat_id, call.message.message_id, parse_mode='HTML')
        except:
            try:
                bot.edit_message_text(new_cap, chat_id, call.message.message_id, parse_mode='HTML')
            except Exception as e:
                logger.error(f"Edit owner msg failed: {e}")

    except Exception as e:
        logger.error(f"Approve error: {e}", exc_info=True)
        bot.answer_callback_query(call.id, f"❌ {e}", show_alert=True)

def reject_file_callback(call):
    pending_id = int(call.data.replace('reject_file_', ''))
    chat_id = call.message.chat.id
    admin_id = call.from_user.id

    if admin_id != OWNER_ID and admin_id not in admin_ids:
        bot.answer_callback_query(call.id, "⚠️ Only owner can reject.", show_alert=True); return

    pending = get_pending_file(pending_id)
    if not pending:
        bot.answer_callback_query(call.id, "❌ Not found.", show_alert=True); return

    bot.answer_callback_query(call.id, "❌ Rejected.")
    uid = pending['user_id']; fn = pending['file_name']
    delete_pending_file(pending_id)

    try:
        bot.send_message(uid,
            pe(f"🚫 <b>Rejected!</b>\n\nYour file <code>{fn}</code> was rejected.\nContact {YOUR_USERNAME}."),
            parse_mode='HTML')
    except Exception as e:
        logger.error(f"Notify reject failed: {e}")

    new_cap = pe(f"❌ <b>REJECTED</b> by <code>{admin_id}</code>\n\n👤 <code>{uid}</code>\n📁 <code>{fn}</code>")
    try:
        bot.edit_message_caption(new_cap, chat_id, call.message.message_id, parse_mode='HTML')
    except:
        try:
            bot.edit_message_text(new_cap, chat_id, call.message.message_id, parse_mode='HTML')
        except Exception as e:
            logger.error(f"Edit reject msg failed: {e}")

# --- Callback Router ---
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    user_id = call.from_user.id
    data = call.data
    logger.info(f"Callback: {user_id} - '{data}'")

    if is_user_banned(user_id) and data not in ['back_to_main']:
        bot.answer_callback_query(call.id, "🚫 Banned.", show_alert=True); return

    if data.startswith('approve_file_') or data.startswith('reject_file_'):
        if data.startswith('approve_file_'): approve_file_callback(call)
        elif data.startswith('reject_file_'): reject_file_callback(call)
        return

    if bot_locked and user_id not in admin_ids and data not in ['back_to_main', 'speed', 'stats']:
        bot.answer_callback_query(call.id, "⚠️ Bot locked.", show_alert=True); return

    try:
        if data == 'upload': upload_callback(call)
        elif data == 'check_files': check_files_callback(call)
        elif data.startswith('file_'): file_control_callback(call)
        elif data.startswith('start_'): start_bot_callback(call)
        elif data.startswith('stop_'): stop_bot_callback(call)
        elif data.startswith('restart_'): restart_bot_callback(call)
        elif data.startswith('delete_'): delete_bot_callback(call)
        elif data.startswith('logs_'): logs_bot_callback(call)
        elif data == 'speed': speed_callback(call)
        elif data == 'back_to_main': back_to_main_callback(call)
        elif data == 'manual_install': manual_install_callback(call)
        elif data == 'features': features_callback(call)
        elif data == 'my_storage': my_storage_callback(call)
        elif data == 'referral_menu': referral_menu_callback(call)
        elif data == 'copy_referral_link': copy_referral_link_callback(call)
        elif data == 'verify_force_join': verify_force_join_callback(call)
        elif data.startswith('confirm_broadcast_'): handle_confirm_broadcast(call)
        elif data == 'cancel_broadcast': handle_cancel_broadcast(call)
        elif data == 'subscription': admin_required_callback(call, subscription_management_callback)
        elif data == 'stats': stats_callback(call)
        elif data == 'lock_bot': admin_required_callback(call, lock_bot_callback)
        elif data == 'unlock_bot': admin_required_callback(call, unlock_bot_callback)
        elif data == 'run_all_scripts': admin_required_callback(call, run_all_scripts_callback)
        elif data == 'broadcast': admin_required_callback(call, broadcast_init_callback)
        elif data == 'admin_panel': admin_required_callback(call, admin_panel_callback)
        elif data == 'add_admin': owner_required_callback(call, add_admin_init_callback)
        elif data == 'remove_admin': owner_required_callback(call, remove_admin_init_callback)
        elif data == 'list_admins': admin_required_callback(call, list_admins_callback)
        elif data == 'add_subscription': admin_required_callback(call, add_subscription_init_callback)
        elif data == 'remove_subscription': admin_required_callback(call, remove_subscription_init_callback)
        elif data == 'check_subscription': admin_required_callback(call, check_subscription_init_callback)
        elif data == 'user_management': admin_required_callback(call, user_management_callback)
        elif data == 'ban_user': admin_required_callback(call, ban_user_callback)
        elif data == 'unban_user': admin_required_callback(call, unban_user_callback)
        elif data == 'user_info': admin_required_callback(call, user_info_callback)
        elif data == 'all_users': admin_required_callback(call, all_users_callback)
        elif data == 'set_user_limit': admin_required_callback(call, set_user_limit_callback)
        elif data == 'remove_user_limit': admin_required_callback(call, remove_user_limit_callback)
        elif data == 'admin_settings': admin_required_callback(call, admin_settings_callback)
        elif data == 'system_info': admin_required_callback(call, system_info_callback)
        elif data == 'bot_performance': admin_required_callback(call, bot_performance_callback)
        elif data == 'cleanup_files': admin_required_callback(call, cleanup_files_callback)
        elif data == 'install_logs': admin_required_callback(call, install_logs_callback)
        elif data == 'admin_install': admin_required_callback(call, admin_install_callback)
        elif data == 'check_all_files': admin_required_callback(call, check_all_files_callback)
        elif data.startswith('adminfile_'): admin_required_callback(call, admin_file_detail_callback)
        elif data.startswith('adminget_'): admin_required_callback(call, admin_get_file_callback)
        elif data.startswith('admindel_'): admin_required_callback(call, admin_delete_file_callback)
        elif data.startswith('adminstart_'): admin_required_callback(call, admin_start_file_callback)
        elif data.startswith('adminstop_'): admin_required_callback(call, admin_stop_file_callback)
        elif data == 'adminfiles_prev': admin_required_callback(call, admin_files_prev_callback)
        elif data == 'adminfiles_next': admin_required_callback(call, admin_files_next_callback)
        elif data == 'adminfiles_back': admin_required_callback(call, admin_files_back_callback)
        elif data == 'force_join_panel': owner_required_callback(call, force_join_panel_callback)
        elif data == 'fj_add': owner_required_callback(call, fj_add_callback)
        elif data == 'fj_remove': owner_required_callback(call, fj_remove_callback)
        elif data == 'fj_list': owner_required_callback(call, fj_list_callback)
        elif data.startswith('fj_del_'): owner_required_callback(call, fj_del_callback)
        elif data.startswith('fj_type_'): owner_required_callback(call, fj_type_callback)
        elif data == 'noop': bot.answer_callback_query(call.id)
        else:
            bot.answer_callback_query(call.id, "Unknown action.")
            logger.warning(f"Unhandled: {data}")
    except Exception as e:
        logger.error(f"Callback error '{data}': {e}", exc_info=True)
        try: bot.answer_callback_query(call.id, "Error.", show_alert=True)
        except: pass

def admin_required_callback(call, func):
    if call.from_user.id not in admin_ids:
        bot.answer_callback_query(call.id, "⚠️ Admin only.", show_alert=True); return
    func(call)

def owner_required_callback(call, func):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "⚠️ Owner only.", show_alert=True); return
    func(call)

# --- User Callbacks ---
def verify_force_join_callback(call):
    uid = call.from_user.id; cid = call.message.chat.id
    fj_ok, _ = check_force_join(uid)
    if fj_ok:
        try: bot.delete_message(cid, call.message.message_id)
        except: pass
        bot.answer_callback_query(call.id, "✅ Verified!", show_alert=True)
        _logic_send_welcome(call.message)
    else:
        bot.answer_callback_query(call.id, "❌ Not joined all yet!", show_alert=True)

def manual_install_callback(call):
    bot.answer_callback_query(call.id)
    uid = call.from_user.id
    if is_user_banned(uid):
        bot.answer_callback_query(call.id, "🚫 Banned.", show_alert=True); return
    msg = bot.send_message(call.message.chat.id, "📦 Send module name (e.g., `requests`)\nFor npm: `npm:module_name`\n/cancel to cancel")
    bot.register_next_step_handler(msg, process_manual_install_module)

def process_manual_install_module(message):
    uid = message.from_user.id
    if message.text.lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    mod = message.text.strip()
    if mod.lower().startswith('npm:'):
        mod = mod[4:].strip()
        folder = get_user_folder(uid)
        attempt_install_npm(mod, folder, message, manual_request=True)
    else:
        attempt_install_pip(mod, message, manual_request=True)

def upload_callback(call):
    uid = call.from_user.id
    if is_user_banned(uid):
        bot.answer_callback_query(call.id, "🚫 Banned.", show_alert=True); return
    allowed, avail = can_upload_file(uid)
    if not allowed:
        refs = referral_counts.get(uid, 0)
        link = get_referral_link(uid)
        bot.answer_callback_query(call.id, f"🚫 Need 3 referrals. Yours: {refs}", show_alert=True)
        bot.send_message(call.message.chat.id,
            pe(f"🚫 <b>Access Denied</b>\n\nReferrals: <b>{refs}</b>\nCredits: <b>{avail}</b>\n\n🔗 Your link:\n<code>{link}</code>"),
            parse_mode='HTML')
        return
    bot.answer_callback_query(call.id)
    bot.send_message(call.message.chat.id, "📤 Send .py, .js or .zip. Will be sent to Owner for approval.")

def check_files_callback(call):
    uid = call.from_user.id
    if is_user_banned(uid):
        bot.answer_callback_query(call.id, "🚫 Banned.", show_alert=True); return
    lst = user_files.get(uid, [])
    if not lst:
        bot.answer_callback_query(call.id, "No files.", show_alert=True); return
    bot.answer_callback_query(call.id)
    markup = types.InlineKeyboardMarkup(row_width=1)
    for fn, ft in sorted(lst):
        running = is_bot_running(uid, fn)
        icon = "🟢" if running else "🔴"
        markup.add(StyledInlineKeyboardButton(f"{icon} {fn} ({ft})", callback_data=f'file_{uid}_{fn}', style="primary"))
    markup.add(StyledInlineKeyboardButton("🔙 Back", callback_data='back_to_main', style='primary'))
    try:
        bot.edit_message_text("📂 Your files:", call.message.chat.id, call.message.message_id,
                              reply_markup=markup)
    except Exception as e:
        logger.error(f"Edit check_files: {e}")

def file_control_callback(call):
    try:
        _, sid_s, fn = call.data.split('_', 2)
        sid = int(sid_s); req = call.from_user.id
        if not (req == sid or req in admin_ids):
            bot.answer_callback_query(call.id, "⚠️ Not yours.", show_alert=True); return
        running = is_bot_running(sid, fn)
        ft = next((f[1] for f in user_files.get(sid, []) if f[0] == fn), '?')
        bot.answer_callback_query(call.id)
        try:
            bot.edit_message_text(
                f"⚙️ `{fn}` ({ft}) of User `{sid}`\nStatus: {'🟢 Running' if running else '🔴 Stopped'}",
                call.message.chat.id, call.message.message_id,
                reply_markup=create_control_buttons(sid, fn, running), parse_mode='Markdown'
            )
        except: pass
    except Exception as e:
        logger.error(f"file_control error: {e}")

def start_bot_callback(call):
    try:
        _, sid_s, fn = call.data.split('_', 2)
        sid = int(sid_s); req = call.from_user.id
        if not (req == sid or req in admin_ids):
            bot.answer_callback_query(call.id, "⚠️ Not yours.", show_alert=True); return
        fi = next((f for f in user_files.get(sid, []) if f[0] == fn), None)
        if not fi:
            bot.answer_callback_query(call.id, "File not found.", show_alert=True); return
        ft = fi[1]; folder = get_user_folder(sid); fp = os.path.join(folder, fn)
        if not os.path.exists(fp):
            bot.answer_callback_query(call.id, "File missing.", show_alert=True); return
        if is_bot_running(sid, fn):
            bot.answer_callback_query(call.id, "Already running.", show_alert=True); return
        bot.answer_callback_query(call.id, "Starting...")
        if ft == 'py':
            threading.Thread(target=run_script, args=(fp, sid, folder, fn, call.message)).start()
        elif ft == 'js':
            threading.Thread(target=run_js_script, args=(fp, sid, folder, fn, call.message)).start()
        time.sleep(1.5)
        running = is_bot_running(sid, fn)
        try:
            bot.edit_message_text(
                f"⚙️ `{fn}` ({ft}) of `{sid}`\nStatus: {'🟢 Running' if running else '🟡 Starting...'}",
                call.message.chat.id, call.message.message_id,
                reply_markup=create_control_buttons(sid, fn, running), parse_mode='Markdown')
        except: pass
    except Exception as e:
        logger.error(f"start error: {e}")

def stop_bot_callback(call):
    try:
        _, sid_s, fn = call.data.split('_', 2)
        sid = int(sid_s); req = call.from_user.id
        if not (req == sid or req in admin_ids):
            bot.answer_callback_query(call.id, "⚠️", show_alert=True); return
        key = f"{sid}_{fn}"
        if not is_bot_running(sid, fn):
            bot.answer_callback_query(call.id, "Already stopped.", show_alert=True); return
        bot.answer_callback_query(call.id, "Stopping...")
        info = bot_scripts.get(key)
        if info: kill_process_tree(info)
        if key in bot_scripts: del bot_scripts[key]
        try:
            bot.edit_message_text(
                f"⚙️ `{fn}` of `{sid}`\nStatus: 🔴 Stopped",
                call.message.chat.id, call.message.message_id,
                reply_markup=create_control_buttons(sid, fn, False), parse_mode='Markdown')
        except: pass
    except Exception as e:
        logger.error(f"stop error: {e}")

def restart_bot_callback(call):
    try:
        _, sid_s, fn = call.data.split('_', 2)
        sid = int(sid_s); req = call.from_user.id
        if not (req == sid or req in admin_ids):
            bot.answer_callback_query(call.id, "⚠️", show_alert=True); return
        fi = next((f for f in user_files.get(sid, []) if f[0] == fn), None)
        if not fi: bot.answer_callback_query(call.id, "Not found.", show_alert=True); return
        ft = fi[1]; folder = get_user_folder(sid); fp = os.path.join(folder, fn)
        key = f"{sid}_{fn}"
        bot.answer_callback_query(call.id, "Restarting...")
        if is_bot_running(sid, fn):
            info = bot_scripts.get(key)
            if info: kill_process_tree(info)
            if key in bot_scripts: del bot_scripts[key]
            time.sleep(1.5)
        if ft == 'py':
            threading.Thread(target=run_script, args=(fp, sid, folder, fn, call.message)).start()
        elif ft == 'js':
            threading.Thread(target=run_js_script, args=(fp, sid, folder, fn, call.message)).start()
        time.sleep(1.5)
        running = is_bot_running(sid, fn)
        try:
            bot.edit_message_text(
                f"⚙️ `{fn}` of `{sid}`\nStatus: {'🟢 Running' if running else '🟡 Starting...'}",
                call.message.chat.id, call.message.message_id,
                reply_markup=create_control_buttons(sid, fn, running), parse_mode='Markdown')
        except: pass
    except Exception as e:
        logger.error(f"restart error: {e}")

def delete_bot_callback(call):
    try:
        _, sid_s, fn = call.data.split('_', 2)
        sid = int(sid_s); req = call.from_user.id
        if not (req == sid or req in admin_ids):
            bot.answer_callback_query(call.id, "⚠️", show_alert=True); return
        bot.answer_callback_query(call.id, "Deleting...")
        key = f"{sid}_{fn}"
        if is_bot_running(sid, fn):
            info = bot_scripts.get(key)
            if info: kill_process_tree(info)
            if key in bot_scripts: del bot_scripts[key]
            time.sleep(0.5)
        folder = get_user_folder(sid)
        fp = os.path.join(folder, fn)
        lp = os.path.join(folder, f"{os.path.splitext(fn)[0]}.log")
        for p in (fp, lp):
            if os.path.exists(p):
                try: os.remove(p)
                except: pass
        remove_user_file_db(sid, fn)
        try:
            bot.edit_message_text(f"🗑️ Deleted `{fn}`", call.message.chat.id,
                                  call.message.message_id, reply_markup=None, parse_mode='Markdown')
        except: pass
    except Exception as e:
        logger.error(f"delete error: {e}")

def logs_bot_callback(call):
    try:
        _, sid_s, fn = call.data.split('_', 2)
        sid = int(sid_s); req = call.from_user.id
        if not (req == sid or req in admin_ids):
            bot.answer_callback_query(call.id, "⚠️", show_alert=True); return
        folder = get_user_folder(sid)
        lp = os.path.join(folder, f"{os.path.splitext(fn)[0]}.log")
        if not os.path.exists(lp):
            bot.answer_callback_query(call.id, "No logs.", show_alert=True); return
        bot.answer_callback_query(call.id)
        try:
            sz = os.path.getsize(lp)
            max_kb = 100
            if sz == 0: content = "(empty)"
            elif sz > max_kb * 1024:
                with open(lp, 'rb') as f:
                    f.seek(-max_kb*1024, os.SEEK_END); content = f.read().decode('utf-8', errors='ignore')
                content = f"(last {max_kb}KB)\n...\n" + content
            else:
                with open(lp, 'r', encoding='utf-8', errors='ignore') as f: content = f.read()
            if len(content) > 4000: content = "..." + content[-4000:]
            bot.send_message(call.message.chat.id, f"📜 `{fn}`:\n```\n{content}\n```", parse_mode='Markdown')
        except Exception as e:
            logger.error(f"logs error: {e}")
    except Exception as e:
        logger.error(f"logs cb error: {e}")

def speed_callback(call):
    bot.answer_callback_query(call.id)
    _logic_bot_speed(call.message)

def back_to_main_callback(call):
    uid = call.from_user.id
    if is_user_banned(uid):
        bot.answer_callback_query(call.id, "🚫", show_alert=True); return
    bot.answer_callback_query(call.id)
    _logic_send_welcome(call.message)

def features_callback(call):
    bot.answer_callback_query(call.id)
    _logic_features(call.message)

def my_storage_callback(call):
    bot.answer_callback_query(call.id)
    _logic_my_storage(call.message)

def referral_menu_callback(call):
    bot.answer_callback_query(call.id)
    _logic_referral(call.message)

def copy_referral_link_callback(call):
    link = get_referral_link(call.from_user.id)
    bot.answer_callback_query(call.id, "📋 Sent below!", show_alert=False)
    bot.send_message(call.message.chat.id,
        pe(f"🔗 <b>Your Referral Link:</b>\n\n<code>{link}</code>"),
        parse_mode='HTML')

# --- Admin Callbacks ---
def subscription_management_callback(call):
    bot.answer_callback_query(call.id)
    try: bot.edit_message_text("💳 Subscription Menu:", call.message.chat.id, call.message.message_id, reply_markup=create_subscription_menu())
    except: pass

def stats_callback(call):
    bot.answer_callback_query(call.id)
    _logic_statistics(call.message)

def lock_bot_callback(call):
    global bot_locked
    bot_locked = True
    bot.answer_callback_query(call.id, "🔒 Locked.")
    try: bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=create_main_menu_inline(call.from_user.id))
    except: pass

def unlock_bot_callback(call):
    global bot_locked
    bot_locked = False
    bot.answer_callback_query(call.id, "🔓 Unlocked.")
    try: bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=create_main_menu_inline(call.from_user.id))
    except: pass

def run_all_scripts_callback(call):
    _logic_run_all_scripts(call)

def broadcast_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "📢 Send broadcast message.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_broadcast_message)

def process_broadcast_message(message):
    uid = message.from_user.id
    if uid not in admin_ids: return
    if message.text and message.text.lower() == '/cancel':
        bot.reply_to(message, "Cancelled."); return
    content = message.text
    if not content and not (message.photo or message.video):
        bot.reply_to(message, "⚠️ Empty. Send text or media."); return
    markup = types.InlineKeyboardMarkup()
    markup.row(
        StyledInlineKeyboardButton("✅ Send", callback_data=f"confirm_broadcast_{message.message_id}", style='success'),
        StyledInlineKeyboardButton("❌ Cancel", callback_data="cancel_broadcast", style='danger')
    )
    preview = content[:500] if content else "(media)"
    bot.reply_to(message, f"⚠️ Confirm broadcast:\n```\n{preview}\n```\nTo **{len(active_users)}** users?",
                 reply_markup=markup, parse_mode='Markdown')

def handle_confirm_broadcast(call):
    if call.from_user.id not in admin_ids:
        bot.answer_callback_query(call.id, "⚠️", show_alert=True); return
    try:
        orig = call.message.reply_to_message
        if not orig: return
        text = orig.text if orig.text else None
        photo = orig.photo[-1].file_id if orig.photo else None
        video = orig.video.file_id if orig.video else None
        if not (text or photo or video):
            bot.answer_callback_query(call.id, "Unsupported.", show_alert=True); return
        bot.answer_callback_query(call.id, "🚀 Broadcasting...")
        bot.edit_message_text(f"📢 Broadcasting to {len(active_users)}...",
                              call.message.chat.id, call.message.message_id, reply_markup=None)
        threading.Thread(target=execute_broadcast, args=(
            text, photo, video, orig.caption if (photo or video) else None, call.message.chat.id
        )).start()
    except Exception as e:
        logger.error(f"broadcast confirm: {e}", exc_info=True)

def handle_cancel_broadcast(call):
    bot.answer_callback_query(call.id, "Cancelled.")
    try: bot.delete_message(call.message.chat.id, call.message.message_id)
    except: pass

def execute_broadcast(text, photo, video, caption, admin_chat):
    sent = 0; failed = 0; blocked = 0
    start = time.time()
    users = list(active_users)
    total = len(users)
    logger.info(f"Broadcast to {total} users")
    for i, u in enumerate(users):
        try:
            if text: bot.send_message(u, text, parse_mode='Markdown')
            elif photo: bot.send_photo(u, photo, caption=caption, parse_mode='Markdown' if caption else None)
            elif video: bot.send_video(u, video, caption=caption, parse_mode='Markdown' if caption else None)
            sent += 1
        except telebot.apihelper.ApiTelegramException as e:
            err = str(e).lower()
            if any(s in err for s in ["blocked", "deactivated", "not found", "kicked", "restricted"]):
                blocked += 1
            elif "flood" in err or "too many" in err:
                m = re.search(r"retry after (\d+)", err)
                wait = (int(m.group(1)) + 1) if m else 5
                time.sleep(wait)
                try:
                    if text: bot.send_message(u, text, parse_mode='Markdown')
                    elif photo: bot.send_photo(u, photo, caption=caption)
                    elif video: bot.send_video(u, video, caption=caption)
                    sent += 1
                except: failed += 1
            else: failed += 1
        except: failed += 1
        if (i+1) % 25 == 0 and i < total - 1: time.sleep(1.5)
        elif i % 5 == 0: time.sleep(0.2)
    dur = round(time.time() - start, 2)
    result = f"📢 Done!\n✅ Sent: {sent}\n❌ Failed: {failed}\n🚫 Blocked: {blocked}\n👥 Targets: {total}\n⏱️ {dur}s"
    try: bot.send_message(admin_chat, result)
    except: pass

def admin_panel_callback(call):
    bot.answer_callback_query(call.id)
    try: bot.edit_message_text("👑 Admin Panel:", call.message.chat.id, call.message.message_id, reply_markup=create_admin_panel())
    except: pass

def add_admin_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "👑 Send User ID to promote.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_add_admin_id)

def process_add_admin_id(message):
    if message.from_user.id != OWNER_ID: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        nid = int(message.text.strip())
        if nid <= 0: raise ValueError()
        if nid == OWNER_ID: bot.reply_to(message, "Already owner."); return
        if nid in admin_ids: bot.reply_to(message, "Already admin."); return
        add_admin_db(nid, OWNER_ID)
        bot.reply_to(message, f"✅ `{nid}` promoted.")
        try: bot.send_message(nid, "🎉 You are now admin.")
        except: pass
    except:
        bot.reply_to(message, "⚠️ Invalid ID.")
        msg = bot.send_message(message.chat.id, "👑 Send User ID:")
        bot.register_next_step_handler(msg, process_add_admin_id)

def remove_admin_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "👑 Send User ID to remove.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_remove_admin_id)

def process_remove_admin_id(message):
    if message.from_user.id != OWNER_ID: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        aid = int(message.text.strip())
        if aid == OWNER_ID: bot.reply_to(message, "Cannot remove owner."); return
        if remove_admin_db(aid):
            bot.reply_to(message, f"✅ `{aid}` removed.")
        else:
            bot.reply_to(message, "❌ Failed.")
    except:
        bot.reply_to(message, "⚠️ Invalid ID.")

def list_admins_callback(call):
    bot.answer_callback_query(call.id)
    lst = "\n".join(f"- `{a}` {'(Owner)' if a == OWNER_ID else ''}" for a in sorted(admin_ids))
    try:
        bot.edit_message_text(f"👑 Admins:\n\n{lst or '(none)'}", call.message.chat.id,
                              call.message.message_id, reply_markup=create_admin_panel(), parse_mode='Markdown')
    except: pass

def add_subscription_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "💳 Send `user_id days` (e.g., `12345678 30`)\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_add_subscription_details)

def process_add_subscription_details(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        p = message.text.split()
        if len(p) != 2: raise ValueError()
        uid = int(p[0]); days = int(p[1])
        cur = user_subscriptions.get(uid, {}).get('expiry')
        start = cur if (cur and cur > datetime.now()) else datetime.now()
        new_exp = start + timedelta(days=days)
        save_subscription(uid, new_exp)
        bot.reply_to(message, f"✅ Sub for `{uid}` +{days} days, expires {new_exp:%Y-%m-%d}")
        try: bot.send_message(uid, f"🎉 Sub +{days} days! Expires: {new_exp:%Y-%m-%d}")
        except: pass
    except:
        bot.reply_to(message, "⚠️ Format: `user_id days`")

def remove_subscription_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "💳 Send User ID.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_remove_subscription_id)

def process_remove_subscription_id(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        uid = int(message.text.strip())
        remove_subscription_db(uid)
        bot.reply_to(message, f"✅ Sub for `{uid}` removed.")
        try: bot.send_message(uid, "ℹ️ Sub removed.")
        except: pass
    except: bot.reply_to(message, "⚠️ Invalid ID.")

def check_subscription_init_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "💳 Send User ID.\n/cancel to abort.")
    bot.register_next_step_handler(msg, process_check_subscription_id)

def process_check_subscription_id(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        uid = int(message.text.strip())
        if uid in user_subscriptions:
            exp = user_subscriptions[uid].get('expiry')
            if exp and exp > datetime.now():
                dl = (exp - datetime.now()).days
                bot.reply_to(message, f"✅ Active. Expires: {exp:%Y-%m-%d} ({dl} days)")
            else:
                bot.reply_to(message, f"⚠️ Expired: {exp}")
                remove_subscription_db(uid)
        else:
            bot.reply_to(message, "ℹ️ No sub.")
    except: bot.reply_to(message, "⚠️ Invalid ID.")

def user_management_callback(call):
    bot.answer_callback_query(call.id)
    try: bot.edit_message_text("👥 User Mgmt:", call.message.chat.id, call.message.message_id, reply_markup=create_user_management_menu())
    except: pass

def ban_user_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "🚫 Send `user_id reason`\n/cancel to cancel")
    bot.register_next_step_handler(msg, process_ban_user)

def process_ban_user(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        p = message.text.split()
        if len(p) < 2: raise ValueError()
        uid = int(p[0]); reason = ' '.join(p[1:])
        if uid == OWNER_ID: bot.reply_to(message, "Cannot ban owner."); return
        if uid in admin_ids: bot.reply_to(message, "Cannot ban admin."); return
        if ban_user_db(uid, reason, message.from_user.id):
            bot.reply_to(message, f"✅ `{uid}` banned.")
            for fn, _ in user_files.get(uid, []):
                k = f"{uid}_{fn}"
                if k in bot_scripts:
                    kill_process_tree(bot_scripts[k]); del bot_scripts[k]
            try: bot.send_message(uid, f"🚫 Banned. Reason: {reason}")
            except: pass
    except: bot.reply_to(message, "⚠️ Format: `user_id reason`")

def unban_user_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "✅ Send User ID to unban.\n/cancel")
    bot.register_next_step_handler(msg, process_unban_user)

def process_unban_user(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        uid = int(message.text.strip())
        if uid not in banned_users:
            bot.reply_to(message, "Not banned."); return
        if unban_user_db(uid):
            bot.reply_to(message, f"✅ `{uid}` unbanned.")
            try: bot.send_message(uid, "✅ Ban lifted.")
            except: pass
    except: bot.reply_to(message, "⚠️ Invalid.")

def user_info_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "👤 Send User ID.\n/cancel")
    bot.register_next_step_handler(msg, process_user_info)

def process_user_info(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        uid = int(message.text.strip())
        parts = [f"👤 User ID: `{uid}`"]
        if uid == OWNER_ID: parts.append("👑 Owner")
        elif uid in admin_ids: parts.append("🛡️ Admin")
        elif uid in banned_users: parts.append("🚫 Banned")
        elif uid in user_subscriptions:
            exp = user_subscriptions[uid].get('expiry')
            if exp and exp > datetime.now():
                parts.append(f"⭐ Premium ({(exp-datetime.now()).days}d)")
            else: parts.append("🆓 Free (expired)")
        else: parts.append("🆓 Free")
        fc = get_user_file_count(uid)
        parts.append(f"📁 Files: {fc}")
        refs = referral_counts.get(uid, 0)
        parts.append(f"🔗 Referrals: {refs}")
        running = sum(1 for fn, _ in user_files.get(uid, []) if is_bot_running(uid, fn))
        parts.append(f"🤖 Running: {running}")
        bot.reply_to(message, "\n".join(parts), parse_mode='Markdown')
    except: bot.reply_to(message, "⚠️ Invalid.")

def all_users_callback(call):
    bot.answer_callback_query(call.id)
    if not active_users:
        bot.edit_message_text("No users.", call.message.chat.id, call.message.message_id); return
    _display_users_page(call.message.chat.id, call.message.message_id, 0)

def _display_users_page(chat_id, msg_id, page):
    users = list(active_users)
    per_page = 20
    total_pages = (len(users) + per_page - 1) // per_page
    start = page * per_page; end = min(start + per_page, len(users))
    text = f"👥 Users (Page {page+1}/{total_pages}):\n\n"
    for i, uid in enumerate(users[start:end], start=start+1):
        icon = "👑" if uid == OWNER_ID else "🛡️" if uid in admin_ids else "🚫" if uid in banned_users else "🆓"
        text += f"{i}. `{uid}` {icon}\n"
    markup = types.InlineKeyboardMarkup(row_width=3)
    nav = []
    if page > 0: nav.append(StyledInlineKeyboardButton("⬅️", callback_data=f"users_page_{page-1}", style='primary'))
    nav.append(StyledInlineKeyboardButton(f"{page+1}/{total_pages}", callback_data="noop", style='primary'))
    if page < total_pages - 1: nav.append(StyledInlineKeyboardButton("➡️", callback_data=f"users_page_{page+1}", style='primary'))
    if nav: markup.row(*nav)
    markup.row(StyledInlineKeyboardButton("🔙 Back", callback_data='user_management', style='primary'))
    try: bot.edit_message_text(text, chat_id, msg_id, reply_markup=markup, parse_mode='Markdown')
    except: pass

@bot.callback_query_handler(func=lambda call: call.data.startswith('users_page_'))
def handle_users_page(call):
    if call.from_user.id not in admin_ids:
        bot.answer_callback_query(call.id, "⚠️", show_alert=True); return
    try:
        page = int(call.data.split('_')[2])
        bot.answer_callback_query(call.id)
        _display_users_page(call.message.chat.id, call.message.message_id, page)
    except: pass

def set_user_limit_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "🔧 Send `user_id limit`\n/cancel")
    bot.register_next_step_handler(msg, process_set_user_limit)

def process_set_user_limit(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        p = message.text.split()
        uid = int(p[0]); lim = int(p[1])
        if set_user_limit_db(uid, lim, message.from_user.id):
            bot.reply_to(message, f"✅ Set {lim} for `{uid}`")
    except: bot.reply_to(message, "⚠️ Format: `user_id limit`")

def remove_user_limit_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(call.message.chat.id, "🗑️ Send User ID.\n/cancel")
    bot.register_next_step_handler(msg, process_remove_user_limit)

def process_remove_user_limit(message):
    if message.from_user.id not in admin_ids: return
    if message.text.lower() == '/cancel': bot.reply_to(message, "Cancelled."); return
    try:
        uid = int(message.text.strip())
        if remove_user_limit_db(uid):
            bot.reply_to(message, f"✅ Removed for `{uid}`")
    except: bot.reply_to(message, "⚠️ Invalid.")

def admin_settings_callback(call):
    bot.answer_callback_query(call.id)
    try: bot.edit_message_text("⚙️ Settings:", call.message.chat.id, call.message.message_id, reply_markup=create_admin_settings_menu())
    except: pass

def system_info_callback(call):
    bot.answer_callback_query(call.id)
    try:
        import platform
        info = [
            f"🤖 Python: {platform.python_version()}",
            f"💻 Platform: {platform.platform()[:60]}",
        ]
        try:
            info.append(f"CPU: {psutil.cpu_percent(interval=1)}%")
            m = psutil.virtual_memory()
            info.append(f"Memory: {m.percent}% ({m.used//1024//1024}MB/{m.total//1024//1024}MB)")
            d = psutil.disk_usage('/')
            info.append(f"Disk: {d.percent}% ({d.used//1024//1024}MB/{d.total//1024//1024}MB)")
        except: pass
        info.append(f"\n👥 Users: {len(active_users)}")
        info.append(f"🔗 Referrers: {len(referral_counts)}")
        info.append(f"🤖 Scripts: {len(bot_scripts)}")
        info.append(f"🔒 Status: {'Locked' if bot_locked else 'Unlocked'}")
        bot.edit_message_text("\n".join(info), call.message.chat.id, call.message.message_id,
                              reply_markup=create_admin_settings_menu(), parse_mode='Markdown')
    except Exception as e:
        logger.error(f"sysinfo: {e}")

def bot_performance_callback(call):
    bot.answer_callback_query(call.id)
    try:
        parts = [
            f"📈 Running Scripts: {len(bot_scripts)}",
            f"📁 Total Files: {sum(len(f) for f in user_files.values())}",
        ]
        try:
            p = psutil.Process()
            parts.append(f"💾 Memory: {p.memory_info().rss/1024/1024:.1f}MB")
            parts.append(f"⚡ CPU: {p.cpu_percent(interval=0.5):.1f}%")
        except: pass
        parts.append(f"\n👥 Users: {len(active_users)}")
        parts.append(f"⭐ Subs: {len(user_subscriptions)}")
        parts.append(f"🚫 Banned: {len(banned_users)}")
        bot.edit_message_text("\n".join(parts), call.message.chat.id, call.message.message_id,
                              reply_markup=create_admin_settings_menu(), parse_mode='Markdown')
    except: pass

def cleanup_files_callback(call):
    bot.answer_callback_query(call.id, "🧹 Cleaning...")
    dirs = 0; files = 0
    try:
        for ud in os.listdir(UPLOAD_BOTS_DIR):
            up = os.path.join(UPLOAD_BOTS_DIR, ud)
            if os.path.isdir(up):
                if not os.listdir(up):
                    try: os.rmdir(up); dirs += 1
                    except: pass
                else:
                    for fn in os.listdir(up):
                        if fn.endswith('.log'):
                            fp = os.path.join(up, fn)
                            try:
                                age = time.time() - os.path.getmtime(fp)
                                if age > 7 * 24 * 3600:
                                    os.remove(fp); files += 1
                            except: pass
        bot.edit_message_text(f"🧹 Done!\nDirs: {dirs}\nLogs: {files}",
                              call.message.chat.id, call.message.message_id,
                              reply_markup=create_admin_settings_menu())
    except Exception as e:
        logger.error(f"cleanup: {e}")

def install_logs_callback(call):
    bot.answer_callback_query(call.id)
    try:
        with DB_LOCK:
            conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
            c = conn.cursor()
            c.execute('SELECT user_id, module_name, package_name, status, install_date FROM install_logs ORDER BY install_date DESC LIMIT 20')
            rows = c.fetchall()
            conn.close()
        if not rows:
            bot.edit_message_text("📋 No logs.", call.message.chat.id, call.message.message_id,
                                  reply_markup=create_admin_settings_menu()); return
        text = "📋 Recent Installs:\n\n"
        for u, m, p, s, d in rows:
            icon = "✅" if s == "success" else "❌" if s == "failed" else "⚠️"
            text += f"{icon} `{u}`: {m} -> {p}\n   {d[:19]}\n\n"
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id,
                              reply_markup=create_admin_settings_menu(), parse_mode='Markdown')
    except: pass

def admin_install_callback(call):
    bot.answer_callback_query(call.id)
    _logic_admin_install(call.message)

def check_all_files_callback(call):
    bot.answer_callback_query(call.id)
    _logic_check_all_files(call.message)

def admin_file_detail_callback(call):
    bot.answer_callback_query(call.id)
    parts = call.data.split('_', 2)
    if len(parts) < 3: return
    tuid = int(parts[1]); fn = parts[2]
    folder = get_user_folder(tuid)
    fp = os.path.join(folder, fn)
    if not os.path.exists(fp):
        bot.edit_message_text(f"❌ `{fn}` not found.", call.message.chat.id, call.message.message_id, parse_mode='Markdown'); return
    try:
        sz = os.path.getsize(fp)
        mt = datetime.fromtimestamp(os.path.getmtime(fp)).strftime("%Y-%m-%d %H:%M:%S")
        text = (f"📁 **File Details**\n\n"
                f"**Name:** `{fn}`\n**User:** `{tuid}`\n"
                f"**Size:** {sz/1024:.1f} KB\n**Modified:** {mt}")
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            StyledInlineKeyboardButton("📥 Get", callback_data=f"adminget_{tuid}_{fn}", style="success"),
            StyledInlineKeyboardButton("🗑️ Del", callback_data=f"admindel_{tuid}_{fn}", style="danger"))
        markup.row(
            StyledInlineKeyboardButton("▶️ Start", callback_data=f"adminstart_{tuid}_{fn}", style="success"),
            StyledInlineKeyboardButton("⏹️ Stop", callback_data=f"adminstop_{tuid}_{fn}", style="danger"))
        markup.row(StyledInlineKeyboardButton("🔙 Back", callback_data="adminfiles_back", style="primary"))
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode='Markdown')
    except Exception as e:
        logger.error(f"file detail: {e}")

def admin_get_file_callback(call):
    bot.answer_callback_query(call.id, "📥 Sending...")
    parts = call.data.split('_', 2)
    tuid = int(parts[1]); fn = parts[2]
    fp = os.path.join(get_user_folder(tuid), fn)
    if os.path.exists(fp):
        try:
            with open(fp, 'rb') as f:
                bot.send_document(call.message.chat.id, f, caption=f"📁 `{fn}` from `{tuid}`", parse_mode='Markdown')
        except Exception as e:
            bot.send_message(call.message.chat.id, f"❌ {e}")

def admin_delete_file_callback(call):
    bot.answer_callback_query(call.id, "🗑️ Deleting...")
    parts = call.data.split('_', 2)
    tuid = int(parts[1]); fn = parts[2]
    key = f"{tuid}_{fn}"
    if key in bot_scripts:
        kill_process_tree(bot_scripts[key]); del bot_scripts[key]
    remove_user_file_db(tuid, fn)
    folder = get_user_folder(tuid)
    for p in [os.path.join(folder, fn), os.path.join(folder, f"{os.path.splitext(fn)[0]}.log")]:
        if os.path.exists(p):
            try: os.remove(p)
            except: pass
    bot.edit_message_text(f"✅ Deleted `{fn}` of `{tuid}`", call.message.chat.id, call.message.message_id, parse_mode='Markdown')

def admin_start_file_callback(call):
    bot.answer_callback_query(call.id, "▶️ Starting...")
    parts = call.data.split('_', 2)
    tuid = int(parts[1]); fn = parts[2]
    folder = get_user_folder(tuid); fp = os.path.join(folder, fn)
    ext = os.path.splitext(fn)[1].lower()
    if not os.path.exists(fp):
        bot.send_message(call.message.chat.id, f"❌ Not found."); return
    if is_bot_running(tuid, fn):
        bot.send_message(call.message.chat.id, f"⚠️ Already running."); return
    if ext == '.py':
        threading.Thread(target=run_script, args=(fp, tuid, folder, fn, call.message)).start()
    elif ext == '.js':
        threading.Thread(target=run_js_script, args=(fp, tuid, folder, fn, call.message)).start()

def admin_stop_file_callback(call):
    bot.answer_callback_query(call.id, "⏹️ Stopping...")
    parts = call.data.split('_', 2)
    tuid = int(parts[1]); fn = parts[2]
    key = f"{tuid}_{fn}"
    if key in bot_scripts:
        kill_process_tree(bot_scripts[key]); del bot_scripts[key]
        bot.send_message(call.message.chat.id, f"⏹️ Stopped `{fn}`.")
    else:
        bot.send_message(call.message.chat.id, f"⚠️ Not running.")

def admin_files_prev_callback(call):
    bot.answer_callback_query(call.id)
    aid = call.from_user.id
    if aid in admin_file_browser:
        admin_file_browser[aid]['page'] = max(0, admin_file_browser[aid]['page'] - 1)
        show_admin_files_page(call.message.chat.id, aid, call.message.message_id)

def admin_files_next_callback(call):
    bot.answer_callback_query(call.id)
    aid = call.from_user.id
    if aid in admin_file_browser:
        admin_file_browser[aid]['page'] += 1
        show_admin_files_page(call.message.chat.id, aid, call.message.message_id)

def admin_files_back_callback(call):
    bot.answer_callback_query(call.id)
    _logic_check_all_files(call.message)

# --- Force Join Callbacks ---
def force_join_panel_callback(call):
    bot.answer_callback_query(call.id)
    show_force_join_menu(call.message.chat.id, call.message.message_id, edit=True)

def fj_add_callback(call):
    bot.answer_callback_query(call.id)
    msg = bot.send_message(
        call.message.chat.id,
        pe("➕ <b>Add Force Join Entry</b>\n\n"
           "Send one of:\n"
           "• Channel/Group username: <code>@channelname</code>\n"
           "• Channel/Group ID: <code>-1001234567890</code>\n"
           "• Invite link: <code>https://t.me/+xxxxx</code>\n\n"
           "/cancel to cancel"),
        parse_mode='HTML'
    )
    bot.register_next_step_handler(msg, process_fj_add_id)

def process_fj_add_id(message):
    if message.from_user.id != OWNER_ID:
        bot.reply_to(message, "⚠️ Owner only."); return
    if message.text and message.text.strip().lower() == '/cancel':
        bot.reply_to(message, "❌ Cancelled."); return
    raw = message.text.strip()
    try:
        chat = bot.get_chat(raw)
    except Exception as e:
        bot.reply_to(message, pe(f"🚫 Cannot access: <code>{e}</code>\n\nMake sure bot is admin there."), parse_mode='HTML'); return
    try:
        bm = bot.get_chat_member(chat.id, bot.get_me().id)
        if bm.status not in ['administrator', 'creator']:
            bot.reply_to(message, "🚫 Bot not admin in that chat."); return
    except Exception as e:
        bot.reply_to(message, pe(f"🚫 Cannot verify: <code>{e}</code>"), parse_mode='HTML'); return

    link = ''
    try:
        if chat.invite_link: link = chat.invite_link
        elif chat.username: link = f"https://t.me/{chat.username}"
        else:
            try: link = bot.export_chat_invite_link(chat.id)
            except: link = ''
    except: link = ''

    if not link:
        bot.reply_to(message, pe("⚠️ No invite link available. Add me as admin with invite permission."), parse_mode='HTML'); return

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        StyledInlineKeyboardButton("📢 Channel", callback_data=f"fj_type_ch_{chat.id}", style='primary'),
        StyledInlineKeyboardButton("👥 Group", callback_data=f"fj_type_gr_{chat.id}", style='primary')
    )
    bot.send_message(
        message.chat.id,
        pe(f"✅ Found: <b>{chat.title}</b>\n🆔 <code>{chat.id}</code>\n🔗 {link}\n\nChannel or Group?"),
        reply_markup=markup, parse_mode='HTML'
    )
    pending_force_join_type[OWNER_ID] = {
        'chat_id': str(chat.id), 'title': chat.title, 'invite_link': link
    }

def fj_type_callback(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "⚠️ Owner only.", show_alert=True); return
    data = call.data
    ftype = 'channel' if data.startswith('fj_type_ch_') else 'group'
    info = pending_force_join_type.pop(OWNER_ID, None)
    if not info:
        bot.answer_callback_query(call.id, "⚠️ Session expired.", show_alert=True); return
    ok = save_force_join_channel(info['chat_id'], info['title'], ftype, info['invite_link'], OWNER_ID)
    if ok:
        bot.answer_callback_query(call.id, "✅ Added!", show_alert=True)
        try:
            bot.edit_message_text(
                pe(f"✅ <b>{info['title']}</b> added as <b>{ftype}</b>!"),
                call.message.chat.id, call.message.message_id, parse_mode='HTML')
        except: pass
    else:
        bot.answer_callback_query(call.id, "❌ Failed.", show_alert=True)

def fj_remove_callback(call):
    bot.answer_callback_query(call.id)
    if not force_join_list:
        bot.send_message(call.message.chat.id, "ℹ️ Empty."); return
    markup = types.InlineKeyboardMarkup(row_width=1)
    for item in force_join_list:
        icon = "📢" if item.get('type') == 'channel' else "👥"
        markup.add(StyledInlineKeyboardButton(
            f"{icon} {item.get('name', 'Unknown')} ({item['id']})",
            callback_data=f"fj_del_{item['id']}", style='danger'))
    markup.add(StyledInlineKeyboardButton("🔙 Back", callback_data='force_join_panel', style='primary'))
    try:
        bot.edit_message_text(pe("➖ <b>Select entry to remove:</b>"),
                              call.message.chat.id, call.message.message_id,
                              reply_markup=markup, parse_mode='HTML')
    except Exception as e:
        logger.error(f"fj_remove: {e}")

def fj_del_callback(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "⚠️ Owner only.", show_alert=True); return
    chat_id = call.data.replace('fj_del_', '')
    if remove_force_join_channel(chat_id):
        bot.answer_callback_query(call.id, "✅ Removed!", show_alert=True)
        try: bot.delete_message(call.message.chat.id, call.message.message_id)
        except: pass
        fj_remove_callback(call)
    else:
        bot.answer_callback_query(call.id, "❌ Failed.", show_alert=True)

def fj_list_callback(call):
    bot.answer_callback_query(call.id)
    if not force_join_list:
        text = pe("📋 <b>Force Join List:</b>\n\n<i>Empty.</i>")
    else:
        lines = ["📋 <b>Force Join List:</b>\n"]
        for i, item in enumerate(force_join_list, 1):
            icon = "📢" if item.get('type') == 'channel' else "👥"
            lines.append(
                f"{i}. {icon} <b>{item.get('name', 'Unknown')}</b>\n"
                f"   🆔 <code>{item['id']}</code>\n"
                f"   🔗 {item.get('invite_link') or '—'}\n"
            )
        text = "\n".join(lines)
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id,
                              reply_markup=create_force_join_menu(), parse_mode='HTML')
    except: pass

# --- Cleanup ---
def cleanup():
    logger.warning("Shutting down...")
    for key in list(bot_scripts.keys()):
        if key in bot_scripts:
            kill_process_tree(bot_scripts[key])
    logger.warning("Cleanup done.")

atexit.register(cleanup)

# --- Main ---
if __name__ == '__main__':
    logger.info("=" * 50)
    logger.info("🤖 HOSTING BOT STARTING UP")
    logger.info(f"🐍 Python: {sys.version.split()[0]}")
    logger.info(f"🔑 Owner: {OWNER_ID}")
    logger.info(f"🛡️ Admins: {len(admin_ids)}")
    logger.info(f"🔗 Referrers: {len(referral_counts)}")
    logger.info(f"📢 Force Join: {len(force_join_list)}")
    logger.info("=" * 50)
    keep_alive()
    while True:
        try:
            bot.infinity_polling(logger_level=logging.INFO, timeout=60, long_polling_timeout=30)
        except requests.exceptions.ReadTimeout:
            time.sleep(5)
        except requests.exceptions.ConnectionError as ce:
            logger.error(f"Connection: {ce}")
            time.sleep(15)
        except Exception as e:
            logger.critical(f"💥 {e}", exc_info=True)
            time.sleep(30)
        finally:
            time.sleep(1)
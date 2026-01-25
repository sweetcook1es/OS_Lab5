import os
import telebot
import psycopg2
from telebot import types
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN").strip() if os.getenv("BOT_TOKEN") else None
DB_CONFIG = {
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT")
}

bot = telebot.TeleBot(TOKEN)


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


@bot.message_handler(commands=['start'])
def start(message):
    conn = get_connection()
    cur = conn.cursor()
    # Регистрируем пользователя
    cur.execute("INSERT INTO users (user_id, username) VALUES (%s, %s) ON CONFLICT (user_id) DO NOTHING",
                (message.from_user.id, message.from_user.username))
    conn.commit()
    cur.close()
    conn.close()

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add('📂 Список фильмов', '🎬 Добавить фильм')
    markup.add('✏️ Изменить название', '❌ Удалить фильм', '🔄 Изменить категорию')
    bot.send_message(message.chat.id, "Привет! Я твой менджер фильмов!", reply_markup=markup)


@bot.message_handler(func=lambda m: m.text == '📂 Список фильмов')
def list_movies(message):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT title, status_id FROM movies WHERE user_id = %s", (message.from_user.id,))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    if not rows:
        bot.send_message(message.chat.id, "Список пока пуст.")
        return

    text = "📋 Твой список:\n\n"
    for title, s_id in rows:
        status = "✅ Просмотрено" if s_id == 2 else "⏳ Хочу посмотреть"
        text += f"{status}: {title}\n"
    bot.send_message(message.chat.id, text)


@bot.message_handler(func=lambda m: m.text == '🎬 Добавить фильм')
def add_movie_start(message):
    msg = bot.send_message(message.chat.id, "Введите название фильма:")
    bot.register_next_step_handler(msg, save_movie)


def save_movie(message):
    conn = get_connection()
    cur = conn.cursor()
    # status_id 1 — это planned
    cur.execute("INSERT INTO movies (user_id, title, status_id) VALUES (%s, %s, 1)",
                (message.from_user.id, message.text))
    conn.commit()
    cur.close()
    conn.close()
    bot.send_message(message.chat.id, f"Фильм '{message.text}' добавлен!")


@bot.message_handler(func=lambda m: m.text in ['✏️ Изменить название', '❌ Удалить фильм', '🔄 Изменить категорию'])
def choose_movie(message):
    action = "editname" if "название" in message.text else "delete" if "Удалить" in message.text else "status"
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT movie_id, title FROM movies WHERE user_id = %s", (message.from_user.id,))
    movies = cur.fetchall()
    cur.close()
    conn.close()

    if not movies:
        bot.send_message(message.chat.id, "Список пуст.")
        return

    markup = types.InlineKeyboardMarkup()
    for mid, title in movies:
        markup.add(types.InlineKeyboardButton(title, callback_data=f"{action}_{mid}"))
    bot.send_message(message.chat.id, "Выбери фильм:", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    data = call.data.split('_')
    action = data[0]
    m_id = int(data[-1])

    conn = get_connection()
    cur = conn.cursor()

    if action == "delete":
        cur.execute("DELETE FROM movies WHERE movie_id = %s", (m_id,))
        bot.edit_message_text("Удалено!", call.message.chat.id, call.message.message_id)

    elif action == "editname":
        msg = bot.send_message(call.message.chat.id, "Введи новое название:")
        bot.register_next_step_handler(msg, rename_movie, m_id)

    elif action == "status":
        markup = types.InlineKeyboardMarkup()
        # ИСПОЛЬЗУЕМ ID 1 и 2
        markup.add(types.InlineKeyboardButton("Хочу посмотреть", callback_data=f"set_1_{m_id}"),
                   types.InlineKeyboardButton("Просмотрено", callback_data=f"set_2_{m_id}"))
        bot.edit_message_text("Выбери статус:", call.message.chat.id, call.message.message_id, reply_markup=markup)

    elif action == "set":
        new_status = int(data[1])
        cur.execute("UPDATE movies SET status_id = %s WHERE movie_id = %s", (new_status, m_id))
        bot.edit_message_text("Статус обновлен!", call.message.chat.id, call.message.message_id)

    conn.commit()
    cur.close()
    conn.close()


def rename_movie(message, m_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE movies SET title = %s WHERE movie_id = %s", (message.text, m_id))
    conn.commit()
    cur.close()
    conn.close()
    bot.send_message(message.chat.id, "Название изменено!")


if __name__ == "__main__":
    print("Бот запущен...")
    bot.infinity_polling()

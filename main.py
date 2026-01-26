import os
import sys
import time
import telebot
import psycopg2
from telebot import types
from dotenv import load_dotenv
from psycopg2 import OperationalError

# Инициализация и логирование запуска
print("=" * 60)
print("🚀 БОТ ЗАПУСКАЕТСЯ")
print("=" * 60)

# Загружаем настройки из файла .env (токен, данные БД)
load_dotenv()

# Устанавливаем адрес базы данных (берем из env или используем localhost)
DB_HOST = os.getenv('DB_HOST', 'localhost')
print(f"📡 Используем хост БД: {DB_HOST}")

# Проверка наличия всех необходимых ключей в .env
required_vars = ['BOT_TOKEN', 'DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DB_PORT']
missing_vars = [var for var in required_vars if not os.getenv(var)]

if missing_vars:
    print(f"❌ Ошибка: Отсутствуют переменные окружения: {missing_vars}")
    print("Убедитесь, что файл .env существует и заполнен")
    sys.exit(1)

print("✅ Все переменные окружения загружены")

# Формируем конфиг для подключения к PostgreSQL
TOKEN = os.getenv("BOT_TOKEN").strip()
DB_CONFIG = {
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "host": DB_HOST,
    "port": os.getenv("DB_PORT")
}

# Инициализируем бота
bot = telebot.TeleBot(TOKEN)
print("🤖 Объект бота создан")


def wait_for_postgres():
    """
    Цикл ожидания доступности базы данных.
    Полезно, если бот и БД запускаются одновременно (например, в Docker).
    """
    print(f"⏳ Ждем запуск PostgreSQL на {DB_CONFIG['host']}...")
    for i in range(30):
        try:
            conn = psycopg2.connect(**DB_CONFIG)
            conn.close()
            print("✅ PostgreSQL доступен!")
            return True
        except OperationalError as e:
            if i % 5 == 0:
                print(f"⏳ Попытка {i + 1}/30... Ошибка: {e}")
            time.sleep(2)
    return False


def check_database_connection():
    """
    Диагностика подключения: выводит версию сервера и список существующих таблиц.
    """
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()

        # Получаем техническую информацию о БД
        cur.execute("SELECT version(), current_database()")
        version, db_name = cur.fetchone()

        print(f"✅ Подключение к БД '{db_name}' успешно")
        print(f"📊 Версия: {version.split(',')[0]}")

        # Проверяем, какие таблицы видит бот (users, movies, status)
        cur.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
        """)
        tables = [t[0] for t in cur.fetchall()]
        print(f"📋 Таблицы в БД: {tables}")

        cur.close()
        conn.close()
        return True

    except Exception as e:
        print(f"❌ Ошибка подключения к БД: {e}")
        return False


def get_connection():
    """Вспомогательная функция для получения нового соединения с БД"""
    return psycopg2.connect(**DB_CONFIG)


# ОБРАБОТЧИКИ КОМАНД TELEGRAM
@bot.message_handler(commands=['start'])
def start(message):
    """Команда /start: регистрирует юзера в БД и выводит главное меню"""
    conn = get_connection()
    cur = conn.cursor()
    # Сохраняем пользователя (ON CONFLICT предотвращает ошибку при повторном нажатии start)
    cur.execute("INSERT INTO users (user_id, username) VALUES (%s, %s) ON CONFLICT (user_id) DO NOTHING",
                (message.from_user.id, message.from_user.username))
    conn.commit()
    cur.close()
    conn.close()

    # Создание кнопок главного меню
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add('📂 Список фильмов', '🎬 Добавить фильм')
    markup.add('✏️ Изменить название', '❌ Удалить фильм', '🔄 Изменить категорию')
    bot.send_message(message.chat.id, "Привет! Я твой менджер фильмов!", reply_markup=markup)


@bot.message_handler(func=lambda m: m.text == '📂 Список фильмов')
def list_movies(message):
    """Выводит список всех фильмов пользователя с их статусами"""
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
        # Логика подмены ID на красивые статусы (ID 2 — из твоего SQL скрипта)
        status = "✅ Просмотрено" if s_id == 2 else "⏳ Хочу посмотреть"
        text += f"{status}: {title}\n"
    bot.send_message(message.chat.id, text)


@bot.message_handler(func=lambda m: m.text == '🎬 Добавить фильм')
def add_movie_start(message):
    """Начало сценария добавления фильма: запрашиваем название"""
    msg = bot.send_message(message.chat.id, "Введите название фильма:")
    # Ждем следующее сообщение от пользователя и передаем его в save_movie
    bot.register_next_step_handler(msg, save_movie)


def save_movie(message):
    """Сохранение фильма в БД со статусом 'planned' (ID 1)"""
    conn = get_connection()
    cur = conn.cursor()
    # По умолчанию ставим status_id = 1 (запланировано)
    cur.execute("INSERT INTO movies (user_id, title, status_id) VALUES (%s, %s, 1)",
                (message.from_user.id, message.text))
    conn.commit()
    cur.close()
    conn.close()
    bot.send_message(message.chat.id, f"Фильм '{message.text}' добавлен!")


@bot.message_handler(func=lambda m: m.text in ['✏️ Изменить название', '❌ Удалить фильм', '🔄 Изменить категорию'])
def choose_movie(message):
    """
    Универсальный обработчик выбора фильма.
    Выводит список фильмов в виде инлайн-кнопок для дальнейших действий.
    """
    # Определяем действие на основе текста нажатой кнопки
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

    # Формируем список кнопок с названиями фильмов
    markup = types.InlineKeyboardMarkup()
    for mid, title in movies:
        # В callback_data зашиваем действие и ID фильма (например: "delete_42")
        markup.add(types.InlineKeyboardButton(title, callback_data=f"{action}_{mid}"))
    bot.send_message(message.chat.id, "Выбери фильм:", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    """Обработчик нажатий на инлайн-кнопки (под сообщениями)"""
    data = call.data.split('_')
    action = data[0]  # Какое действие (delete, editname, status, set)
    m_id = int(data[-1])  # ID фильма в базе данных

    conn = get_connection()
    cur = conn.cursor()

    if action == "delete":
        cur.execute("DELETE FROM movies WHERE movie_id = %s", (m_id,))
        bot.edit_message_text("Удалено!", call.message.chat.id, call.message.message_id)

    elif action == "editname":
        msg = bot.send_message(call.message.chat.id, "Введи новое название:")
        # Передаем m_id дальше, чтобы знать, какой именно фильм переименовать
        bot.register_next_step_handler(msg, rename_movie, m_id)

    elif action == "status":
        # Предлагаем сменить статус (planned=1, watched=2)
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("Хочу посмотреть", callback_data=f"set_1_{m_id}"),
                   types.InlineKeyboardButton("Просмотрено", callback_data=f"set_2_{m_id}"))
        bot.edit_message_text("Выбери статус:", call.message.chat.id, call.message.message_id, reply_markup=markup)

    elif action == "set":
        # Применяем выбранный статус из подменю выше
        new_status = int(data[1])
        cur.execute("UPDATE movies SET status_id = %s WHERE movie_id = %s", (new_status, m_id))
        bot.edit_message_text("Статус обновлен!", call.message.chat.id, call.message.message_id)

    conn.commit()
    cur.close()
    conn.close()


def rename_movie(message, m_id):
    """Функция обновления названия в БД"""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE movies SET title = %s WHERE movie_id = %s", (message.text, m_id))
    conn.commit()
    cur.close()
    conn.close()
    bot.send_message(message.chat.id, "Название изменено!")


# ТОЧКА ВХОДА
if __name__ == "__main__":
    print("🔍 Проверяю подключение к БД...")

    # Сначала ждем, пока БД просто "поднимется"
    if not wait_for_postgres():
        print("❌ PostgreSQL не стал доступен за 60 секунд")
        sys.exit(1)

    # Затем проверяем корректность логина/пароля и наличие таблиц
    if not check_database_connection():
        print("❌ Не удалось подключиться к БД. Бот остановлен.")
        sys.exit(1)

    print("🎯 Бот готов к работе, запускаем polling...")
    try:
        # Бесконечный цикл прослушивания сообщений от Telegram
        bot.infinity_polling()
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
        import traceback

        traceback.print_exc()

-- 1. Таблица пользователей
CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT PRIMARY KEY,       -- Telegram ID
    username VARCHAR(100)             -- Юзернейм
);

-- 2. Таблица статусов (справочник)
CREATE TABLE IF NOT EXISTS status (
    status_id SERIAL PRIMARY KEY,        -- Автоинкрементный ID
    status_name VARCHAR(20) UNIQUE NOT NULL   -- Название статуса
);

-- 3. Таблица фильмов (основная)
CREATE TABLE IF NOT EXISTS movies (
    movie_id SERIAL PRIMARY KEY,         -- Автоинкрементный ID фильма
    user_id BIGINT NOT NULL,             -- Владелец фильма (FK)
    title VARCHAR(200) NOT NULL,         -- Название фильма
    status_id INTEGER NOT NULL,          -- Статус просмотра (FK)
    -- Внешние ключи
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (status_id) REFERENCES status(status_id)
);

-- Заполняем статусы (если таблица пуста)
INSERT INTO status (status_name) VALUES
     ('planned'),   -- Запланирован
    ('watching'),  -- Смотрю
    ('watched'),   -- Просмотрен
    ('postponed')  -- Отложен
ON CONFLICT (status_name) DO NOTHING;
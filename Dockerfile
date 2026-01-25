FROM python:3.11-slim

WORKDIR /app

# устанавливаем зависимости для psycopg2
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# копируем зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# копируем код
COPY src/ ./src/

# запускаем
CMD ["python", "-u", "src/main.py"]
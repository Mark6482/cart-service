FROM python:3.11-slim

WORKDIR /app

# Копируем зависимости
COPY requirements/prod.txt .

# Устанавливаем зависимости
RUN pip install --no-cache-dir -r prod.txt

# Копируем исходный код
COPY src/ ./src/

# Создаем пользователя для безопасности
RUN useradd --create-home --shell /bin/bash app
USER app

EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080

CMD ["gunicorn", "-b", ":8080", "--worker-class", "gthread", "--threads", "4", "--timeout", "120", "app.main:create_app()"]

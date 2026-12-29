FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FINDIT_DEBUG=0 \
    PORT=5000

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p database static/uploads \
    && adduser --disabled-password --gecos "" appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 5000

# Single worker ensures the custom in-memory Hash Table & Singly Linked List stay synchronized.
CMD ["sh", "-c", "gunicorn app:app --workers 1 --threads 4 --bind 0.0.0.0:${PORT:-5000} --timeout 120"]

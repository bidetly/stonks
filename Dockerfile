FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml ./
COPY stonks ./stonks
RUN pip install --no-cache-dir . && useradd --system --uid 10001 stonks

USER stonks
CMD ["python", "-m", "stonks"]

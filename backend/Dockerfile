FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY kintsugi ./kintsugi
RUN pip install --no-cache-dir .
ENV KINTSUGI_DATABASE_PATH=/data/kintsugi.db
EXPOSE 8000
CMD ["uvicorn", "kintsugi.main:app", "--host", "0.0.0.0", "--port", "8000"]

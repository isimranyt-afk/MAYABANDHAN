FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN python -m py_compile app/main.py
RUN mkdir -p /srv/data /srv/seed
ENV PORT=8080
ENV DATA_DIR=/srv/data
RUN DATA_DIR=/srv/seed python -c "from app.main import init_db; init_db()"
EXPOSE 8080
CMD ["sh","-c","uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]

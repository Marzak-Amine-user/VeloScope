FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home velo && mkdir local && chown velo local
COPY app app
COPY web web
COPY data/boost.json data/tree.json data/snapshot.json data/results.json data/
USER velo
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]

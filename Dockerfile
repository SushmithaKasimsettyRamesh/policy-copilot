FROM python:3.11-slim
WORKDIR /srv
COPY requirements.txt requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# in production builds add: RUN pip install --no-cache-dir -r requirements-prod.txt
COPY app ./app
COPY agent ./agent
COPY data ./data
EXPOSE 8000
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY models ./models
COPY data ./data
COPY research ./research
COPY ui/dist ./ui/dist
RUN useradd --create-home aiops
USER aiops
EXPOSE 5001
CMD ["python", "-m", "uvicorn", "service:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "5001"]

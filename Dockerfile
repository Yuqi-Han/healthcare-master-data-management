FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt duckdb==1.4.3 splink==4.0.11 pandas==2.2.3 numpy==2.3.5 fastapi uvicorn networkx httpx "psycopg[binary]"
COPY *.py performance.csv template.html ./
COPY sql ./sql
CMD ["sh","-ec","python pipeline.py && python verify.py && python advanced.py"]

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN SUPPLYIQ_PROFILE=demo python -m supplyiq --init-demo
ENV SUPPLYIQ_PROFILE=public
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]

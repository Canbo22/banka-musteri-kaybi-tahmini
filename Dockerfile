FROM python:3.12-slim
WORKDIR /uygulama
COPY gerekenler.txt .
RUN pip install --no-cache-dir -r gerekenler.txt
COPY . .
EXPOSE 5000
CMD ["python", "uygulama.py"]

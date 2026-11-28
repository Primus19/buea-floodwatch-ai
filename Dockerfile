FROM python:3.12-slim
WORKDIR /app
COPY app.py live_sources.py /app/
COPY static /app/static
ENV PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "app.py"]

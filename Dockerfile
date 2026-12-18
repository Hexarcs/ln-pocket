FROM python:3.13-slim
WORKDIR /app
COPY app.py .
ENV PORT=5000 BACKEND=fake
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python3 -c "import urllib.request,os; urllib.request.urlopen(f\"http://127.0.0.1:{os.environ.get('PORT','5000')}/health\")"
CMD ["python3", "app.py"]

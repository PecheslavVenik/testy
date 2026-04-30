FROM python:3.12-slim

WORKDIR /app

COPY server.py .

RUN useradd --create-home --shell /usr/sbin/nologin appuser

USER appuser

ENV PORT=8080
ENV PYTHONUNBUFFERED=1

EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz').read()"

CMD ["python", "server.py"]

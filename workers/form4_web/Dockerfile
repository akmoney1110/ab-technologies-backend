FROM python:3.12-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright
ENV HOME=/tmp

WORKDIR /worker

RUN pip install --no-cache-dir playwright==1.51.0 \
    && python -m playwright install --with-deps chromium \
    && chmod -R a+rX /opt/playwright \
    && rm -rf /var/lib/apt/lists/*

COPY worker.py /worker/worker.py

RUN chmod 755 /worker/worker.py

USER 1000:1000

ENTRYPOINT ["python", "-I", "-B", "/worker/worker.py"]

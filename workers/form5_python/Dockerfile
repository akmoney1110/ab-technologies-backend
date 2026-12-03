FROM python:3.12-slim
COPY worker.py /opt/worker.py
USER 65534:65534
ENTRYPOINT ["python", "-I", "-B", "/opt/worker.py"]

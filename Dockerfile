FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY achilleshub ./achilleshub

RUN pip install --no-cache-dir --no-deps .

ENV ACHILLESHUB_DATA=/data
VOLUME ["/data"]
EXPOSE 3000

CMD ["achilleshub", "serve", "--host", "0.0.0.0", "--port", "3000", "--data", "/data"]

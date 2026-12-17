FROM python:3.13.7-slim-trixie@sha256:5f55cdf0c5d9dc1a415637a5ccc4a9e18663ad203673173b8cda8f8dcacef689

RUN apt-get update && apt-get install -y --no-install-recommends \
    libtk8.6 fonts-liberation fontconfig xvfb openbox xdotool x11-utils xauth \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt && python -m pip check

RUN apt-get update && apt-get install -y --no-install-recommends tint2 \
    && rm -rf /var/lib/apt/lists/*

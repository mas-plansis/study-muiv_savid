FROM python:3.13.7-slim-trixie@sha256:2be5d3cb08aa616c6e38d922bd7072975166b2de772004f79ee1bae59fe983dc

RUN test "$(dpkg --print-architecture)" = amd64 && apt-get update && apt-get install -y --no-install-recommends \
    wine64 msitools xvfb openbox xauth x11-utils fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/python
RUN for package in core exe lib tcltk; do \
    python -c "from urllib.request import urlretrieve; urlretrieve('https://www.python.org/ftp/python/3.13.7/amd64/$package.msi', '/tmp/python.msi')" \
    && msiextract /tmp/python.msi > /dev/null || exit 1; done \
    && test -f python.exe && test -f DLLs/_tkinter.pyd

COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir --platform win_amd64 --python-version 3.13 \
    --only-binary=:all: --target /opt/python/Lib/site-packages -r /tmp/requirements.txt
ENV WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml=" WINEPREFIX=/tmp/wine

# Извлекаем 64-разрядную библиотеку UCRT для числовых операций NumPy под Wine.
ARG UCRT_SHA256=52b196bbe9016488c735e7b41805b651261ffa5d7aa86eb6a1d0095be83687b2
RUN apt-get update && apt-get install -y --no-install-recommends cabextract \
    && rm -rf /var/lib/apt/lists/* \
    && python -c "from urllib.request import urlretrieve; urlretrieve('https://download.visualstudio.microsoft.com/download/pr/85d47aa9-69ae-4162-8300-e6b7e4bf3cf3/52B196BBE9016488C735E7B41805B651261FFA5D7AA86EB6A1D0095BE83687B2/VC_redist.x64.exe', '/tmp/vc.exe')" \
    && echo "$UCRT_SHA256  /tmp/vc.exe" | sha256sum -c - \
    && cabextract -q -d /tmp -F a10 /tmp/vc.exe \
    && cabextract -q -d /opt/python -F ucrtbase.dll /tmp/a10 \
    && rm /tmp/a10 /tmp/vc.exe

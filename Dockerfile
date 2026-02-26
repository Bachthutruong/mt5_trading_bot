# ╔══════════════════════════════════════════════════════════════╗
# ║   DOCKERFILE v3: MT5 Bot cho macOS Apple Silicon           ║
# ║                                                            ║
# ║   Sử dụng Rosetta 2 (KHÔNG dùng QEMU) để chạy Wine        ║
# ║                                                            ║
# ║   YÊU CẦU TRƯỚC KHI BUILD:                                ║
# ║   Docker Desktop → Settings → General                     ║
# ║   ✅ "Use Rosetta for x86_64/amd64 emulation on           ║
# ║      Apple Silicon"                                         ║
# ╚══════════════════════════════════════════════════════════════╝
#
# Build:  docker compose build
# Run:    docker compose up -d

FROM --platform=linux/amd64 ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:99
ENV WINEDEBUG=-all
ENV WINEPREFIX=/root/.wine

# ─── 1. PACKAGES CƠ BẢN ──────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget curl ca-certificates software-properties-common gnupg2 \
    xvfb cabextract unzip p7zip-full \
    && rm -rf /var/lib/apt/lists/*

# ─── 2. THÊM i386 ARCHITECTURE ────────────────────────────────────────────────
RUN dpkg --add-architecture i386 && apt-get update && rm -rf /var/lib/apt/lists/*

# ─── 3. THÊM WINE REPO + CÀI WINE ────────────────────────────────────────────
RUN mkdir -pm755 /etc/apt/keyrings \
    && wget -q -O /etc/apt/keyrings/winehq-archive.key https://dl.winehq.org/wine-builds/winehq.key \
    && wget -q -NP /etc/apt/sources.list.d/ https://dl.winehq.org/wine-builds/ubuntu/dists/jammy/winehq-jammy.sources \
    && apt-get update \
    && apt-get install -y --install-recommends winehq-stable \
    && rm -rf /var/lib/apt/lists/*

# ─── 4. WINETRICKS ────────────────────────────────────────────────────────────
RUN wget -q -O /usr/local/bin/winetricks \
    https://raw.githubusercontent.com/Winetricks/winetricks/master/src/winetricks \
    && chmod +x /usr/local/bin/winetricks

# ─── 5. KHỞI TẠO WINE (dùng win32 + workaround cho Rosetta) ──────────────────
# Wine 11 trên Rosetta cần WINEARCH=win32 và WINE_LARGE_ADDRESS_AWARE=0
ENV WINE_LARGE_ADDRESS_AWARE=0
RUN Xvfb :99 -screen 0 1024x768x16 & \
    sleep 2 && \
    WINEARCH=win32 wineboot --init 2>/dev/null || true && \
    sleep 5 && \
    wineserver --wait 2>/dev/null || true

# ─── 6. PYTHON 3.11 CHO WINDOWS (32-bit cho tương thích) ──────────────────────
RUN wget -q -O /tmp/python-installer.exe \
    "https://www.python.org/ftp/python/3.11.9/python-3.11.9.exe" && \
    Xvfb :99 -screen 0 1024x768x16 & \
    sleep 2 && \
    wine /tmp/python-installer.exe /quiet /passive \
        InstallAllUsers=1 \
        PrependPath=1 \
        Include_pip=1 \
        Include_test=0 \
        TargetDir=C:\\Python311 2>/dev/null || true && \
    sleep 10 && \
    wineserver --wait 2>/dev/null || true && \
    rm -f /tmp/python-installer.exe

# Tạo alias
RUN echo '#!/bin/bash\nwine C:\\Python311\\python.exe "$@"' > /usr/local/bin/winpy && \
    chmod +x /usr/local/bin/winpy && \
    echo '#!/bin/bash\nwine C:\\Python311\\Scripts\\pip.exe "$@"' > /usr/local/bin/winpip && \
    chmod +x /usr/local/bin/winpip

# ─── 7. CÀI THƯ VIỆN PYTHON ──────────────────────────────────────────────────
RUN Xvfb :99 -screen 0 1024x768x16 & \
    sleep 2 && \
    winpip install --no-cache-dir \
        MetaTrader5 \
        pandas \
        numpy \
        requests \
        python-dateutil \
        pytz 2>/dev/null || true && \
    wineserver --wait 2>/dev/null || true

# ─── 8. TẢI MT5 ───────────────────────────────────────────────────────────────
RUN wget -q -O /tmp/mt5setup.exe \
    "https://download.mql5.com/cdn/web/metaquotes.software.corp/mt5/mt5setup.exe" && \
    Xvfb :99 -screen 0 1024x768x16 & \
    sleep 2 && \
    wine /tmp/mt5setup.exe /auto 2>/dev/null || true && \
    sleep 30 && \
    wineserver --wait 2>/dev/null || true && \
    rm -f /tmp/mt5setup.exe

# ─── 9. SETUP ─────────────────────────────────────────────────────────────────
WORKDIR /app
RUN mkdir -p /app/logs

COPY docker-entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

COPY *.py /app/
COPY requirements.txt /app/

ENTRYPOINT ["/entrypoint.sh"]
CMD ["winpy", "/app/main.py"]

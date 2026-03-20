# Multi-stage build for production
FROM python:3.13-slim AS builder

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy and build Python dependencies
COPY requirements.txt /app/

RUN pip install --upgrade pip setuptools wheel
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /app/wheels -r requirements.txt

# Final stage
FROM python:3.13-slim

# Create non-root user
RUN groupadd -r fursa && useradd -r -s /bin/bash -g fursa fursa

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive \
    PATH="/home/fursa/.local/bin:$PATH"

# Set work directory
WORKDIR /app

# Install system dependencies and wkhtmltopdf in one layer
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    wget \
    curl \
    fontconfig \
    libfreetype6 \
    libpng16-16 \
    libx11-6 \
    libxcb1 \
    libxext6 \
    libxrender1 \
    xfonts-75dpi \
    xfonts-base \
    libjpeg62-turbo \
    libssl3 \
    xvfb \
    chromium \
    chromium-driver \
    libproxy1-plugin-networkmanager \
    supervisor \
    netcat-openbsd \
    gosu \
    && wget -q https://github.com/wkhtmltopdf/packaging/releases/download/0.12.6.1-3/wkhtmltox_0.12.6.1-3.bookworm_amd64.deb \
    && apt-get install -y ./wkhtmltox_0.12.6.1-3.bookworm_amd64.deb \
    && rm wkhtmltox_0.12.6.1-3.bookworm_amd64.deb \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Install Google Chrome Stable
RUN wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | apt-key add - \
    && sh -c 'echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google-chrome.list' \
    && apt-get update \
    && apt-get install -y google-chrome-stable \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Copy Python dependencies from builder
COPY --from=builder /app/wheels /wheels

# Install dependencies and setup tools
RUN pip install --no-cache-dir --upgrade pip wheel \
    && pip install --no-cache-dir /wheels/* \
    && pip install --no-cache-dir "setuptools<75" \
    && rm -rf /wheels

# Create necessary directories with proper permissions before copying code
RUN mkdir -p /app/staticfiles /app/media /app/logs /var/log/supervisor /var/run/supervisor \
    && chown -R fursa:fursa /app /var/log/supervisor /var/run/supervisor

# Copy configuration files (rarely change)
COPY --chown=fursa:fursa supervisor.conf /etc/supervisor/supervisord.conf
COPY --chown=fursa:fursa --chmod=755 entrypoint.sh /app/entrypoint.sh

# Copy application files (changes frequently)
COPY --chown=fursa:fursa . /app/

# Ensure entrypoint is executable even if overwritten by COPY .
RUN chmod +x /app/entrypoint.sh

# Expose port (8008 is a high port)
EXPOSE 8008

# Set entrypoint
ENTRYPOINT ["/app/entrypoint.sh"]

# Default command starts the web service via supervisor
CMD []
# Multi-stage build for production
FROM python:3.12-slim AS builder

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
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /app/wheels -r requirements.txt

# Final stage
FROM python:3.12-slim

# Create non-root user
RUN groupadd -r fursa && useradd -r -g fursa fursa

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive \
    PATH="/home/fursa/.local/bin:$PATH"

# Set work directory
WORKDIR /app

# Install system dependencies including wkhtmltopdf requirements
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
    && rm -rf /var/lib/apt/lists/*

# Install wkhtmltopdf - using Debian bookworm build which is compatible
RUN wget https://github.com/wkhtmltopdf/packaging/releases/download/0.12.6.1-3/wkhtmltox_0.12.6.1-3.bookworm_amd64.deb \
    && apt-get update \
    && apt-get install -y ./wkhtmltox_0.12.6.1-3.bookworm_amd64.deb \
    && rm wkhtmltox_0.12.6.1-3.bookworm_amd64.deb \
    && rm -rf /var/lib/apt/lists/*

# Verify wkhtmltopdf installation
RUN wkhtmltopdf --version

# Install supervisor and netcat for health checks
RUN apt-get update && apt-get install -y supervisor netcat-openbsd && rm -rf /var/lib/apt/lists/*

# Copy Python dependencies from builder
COPY --from=builder /app/wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

# Copy application files
COPY --chown=fursa:fursa . /app/

# Create necessary directories with proper permissions
RUN mkdir -p /app/staticfiles /app/media /app/logs /var/log/supervisor /var/run/supervisor \
    && chown -R fursa:fursa /app /var/log/supervisor /var/run/supervisor

# Copy configuration files
COPY --chown=fursa:fursa supervisor.conf /etc/supervisor/supervisord.conf
COPY --chown=fursa:fursa --chmod=755 entrypoint.sh /app/entrypoint.sh

# Note: Running as root for now to avoid port binding issues
# In production, use a reverse proxy (nginx) and run app on high port as non-root user

# Expose port
EXPOSE 8008

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8008/ || exit 1

# Set entrypoint
ENTRYPOINT ["/app/entrypoint.sh"]

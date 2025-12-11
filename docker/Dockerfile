# Multi-stage build for production deployment with optimized caching

# Stage 1: Dependencies layer (cached separately)
FROM python:3.11-slim as dependencies

# Set working directory
WORKDIR /app

# Install system dependencies (این layer cache می‌شه)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    make \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Copy ONLY requirements first (برای cache کردن بهتر)
COPY requirements.txt .

# Install Python dependencies (این layer فقط وقتی requirements عوض شه rebuild می‌شه)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Stage 2: Runtime base (cached separately)
FROM python:3.11-slim as runtime-base

# Install ONLY runtime dependencies (این هم cache می‌شه)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Stage 3: Final production image
FROM runtime-base

# Set working directory
WORKDIR /app

# Copy Python packages from dependencies stage (از cache استفاده می‌شه)
COPY --from=dependencies /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=dependencies /usr/local/bin /usr/local/bin

# Copy application code (فقط این قسمت هر بار rebuild می‌شه)
COPY novax/ ./novax/
COPY config/ ./config/
COPY scripts/ ./scripts/

# Create non-root user
RUN useradd -m -u 1000 novax && \
    chown -R novax:novax /app

# Switch to non-root user
USER novax

# Environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8000/health')" || exit 1

# Default command
CMD ["python", "-m", "novax"]

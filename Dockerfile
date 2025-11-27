FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p logs data models

# Set permissions (only make .sh files executable if they exist)
RUN if [ -d scripts ]; then \
            for f in scripts/*; do \
                case "$f" in \
                    *.sh) chmod +x "$f" ;; \
                esac; \
            done; \
        fi

# Expose port if needed (for health checks)
EXPOSE 8000

# Default command
CMD ["python", "-m", "app.main"]
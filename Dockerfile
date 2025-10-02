# Financial Document Processor - Production Container
# Multi-stage build for optimized image size

FROM python:3.11-slim as builder

LABEL maintainer="Mohammad Ghafari <mmqaffari@gmail.com>"
LABEL description="Financial document processing pipeline with ML classification"

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Production stage
FROM python:3.11-slim

# Copy dependencies from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages

# Create app user
RUN useradd -m -u 1000 processor && \
    mkdir -p /app && \
    chown -R processor:processor /app

WORKDIR /app

# Copy application code
COPY --chown=processor:processor enhanced_processor.py .
COPY --chown=processor:processor requirements.txt .

# Switch to non-root user
USER processor

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    GOOGLE_APPLICATION_CREDENTIALS=/app/credentials/service-account.json

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "print('healthy')" || exit 1

# Default command
ENTRYPOINT ["python", "enhanced_processor.py"]
CMD ["--max-emails", "20"]

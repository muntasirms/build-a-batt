FROM python:3.12-slim-bookworm

# Prevent interactive prompts during apt package installation
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000

# Install system dependencies required by OpenCASCADE / cadquery-ocp / build123d:
# - libgl1 & libglx-mesa0: OpenGL dynamic libraries required by OpenCASCADE
# - libgomp1: GNU OpenMP for multi-threaded geometric calculations
# - libglib2.0-0, libfontconfig1, libfreetype6: font and system utility libraries
# - libxrender1, libsm6, libxext6: X11/GL runtime dependencies checked during export
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglx-mesa0 \
    libgomp1 \
    libglib2.0-0 \
    libfontconfig1 \
    libfreetype6 \
    libxrender1 \
    libsm6 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Upgrade pip and install Python dependencies from requirements.txt
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . .

# Build MkDocs static documentation if mkdocs.yml is present (mounted at /docs by FastAPI)
RUN if [ -f "mkdocs.yml" ]; then mkdocs build; fi

# Create a non-root user (UID 1000) for security and Hugging Face Spaces compatibility
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app
USER appuser

# Expose default HTTP ports (8000 for standard/local/Render, 7860 for Hugging Face Spaces)
EXPOSE 8000 7860

# Launch FastAPI using Uvicorn, binding dynamically to $PORT provided by the host environment
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

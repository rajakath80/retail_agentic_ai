# Use official Python 3.13 slim as a base
FROM python:3.13-slim

# Install system dependencies for building Python packages
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       build-essential gcc \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user
RUN useradd --create-home appuser
WORKDIR /home/appuser

# Copy requirements and install them
COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Pre-download the all-MiniLM-L6-v2 model into the HF hub cache at build time (online)
# We temporarily allow online mode here; offline enforced at runtime.
RUN mkdir -p /home/appuser/.cache/huggingface/hub && \
    python -c "from huggingface_hub import snapshot_download; snapshot_download('sentence-transformers/all-MiniLM-L6-v2', cache_dir='/home/appuser/.cache/huggingface/hub')"

# Configure Hugging Face cache locations and enforce offline mode at runtime
ENV HF_HOME=/home/appuser/.cache/huggingface \
    HF_HUB_CACHE=/home/appuser/.cache/huggingface/hub \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    HF_DATASETS_OFFLINE=1 \
    TRANSFORMERS_CACHE=/home/appuser/.cache/huggingface/hub

# Copy the rest of the application code
COPY . .

# Change ownership so our non-root user can run
RUN chown -R appuser:appuser /home/appuser
USER appuser

# Expose the port FastAPI will run on
EXPOSE 8080

# Command to run your FastAPI/uvicorn server
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
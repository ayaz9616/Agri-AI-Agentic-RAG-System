# Use an official Python runtime as a parent image
FROM python:3.10-slim

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
	portaudio19-dev \
 && rm -rf /var/lib/apt/lists/*

# Set the working directory
WORKDIR /app

# Copy the current directory contents into the container at /app
COPY . /app

# Install Python dependencies
ENV PIP_NO_CACHE_DIR=1 \
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONUNBUFFERED=1

RUN pip install --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

# Expose the port your app runs on (change if needed)
EXPOSE 8000

# Command to run your backend (change to your main file if needed)
CMD ["python", "backend.py"]

FROM ubuntu:20.04

# Avoid interactive prompts during apt installs
ENV DEBIAN_FRONTEND=noninteractive

# System dependencies — same toolchain we use on bare metal
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 \
        python3-pip \
        python3-venv \
        v4l-utils \
        fswebcam \
        gstreamer1.0-tools \
        gstreamer1.0-plugins-base \
        gstreamer1.0-plugins-good \
        gstreamer1.0-plugins-bad \
        gstreamer1.0-libav \
        ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy the project files
COPY pyproject.toml /app/
COPY src /app/src
COPY config /app/config
COPY tests /app/tests

# Install our project + Python deps
RUN pip3 install --no-cache-dir .

# Default to non-interactive mode in containers (no operator at the keyboard)
ENV ATE_NON_INTERACTIVE=1

# Default command: run the test suite
CMD ["pytest", "-v"]

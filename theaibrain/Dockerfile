# THEaiBrain as a Home Assistant app. brain/ is a copy of THEaiBrain from the
# main THEsmartHome repository (scripts/sync-brain.sh).
FROM python:3.12-slim-bookworm

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/data/huggingface

COPY brain /usr/src/theaibrain

# The voice model runs on the processor: PyTorch without the graphics card parts.
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.2" "torchaudio>=2.2" \
    && pip install "/usr/src/theaibrain[voice]"

# The voice model is downloaded here the first time it is needed, and kept.
WORKDIR /data

HEALTHCHECK --interval=60s --timeout=10s --start-period=120s \
    CMD python -c "import socket; socket.create_connection(('127.0.0.1', 8765), 5)"

CMD ["python", "-m", "theaibrain.addon"]

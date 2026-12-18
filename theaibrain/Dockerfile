# THEaiBrain as a Home Assistant app. The brain's code is in the THEsmartHome
# repository (THEaiBrain/); this installs it from there.
FROM python:3.12-slim-bookworm

ARG THEAIBRAIN_REPO=https://github.com/Hemportalen/THEsmartHome
ARG THEAIBRAIN_REF=main

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/data/huggingface

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    # The voice model runs on the processor: PyTorch without the graphics card parts.
    && pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.2" "torchaudio>=2.2" \
    && pip install "theaibrain[voice] @ git+${THEAIBRAIN_REPO}@${THEAIBRAIN_REF}#subdirectory=THEaiBrain" \
    && apt-get purge -y git && apt-get autoremove -y

# The voice model is downloaded here the first time it is needed, and kept.
WORKDIR /data

CMD ["python", "-m", "theaibrain.addon"]

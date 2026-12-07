# The same base as the evaluation image (CUDA 13.0.2 devel: vLLM compiles a kernel at start and needs nvcc).
FROM nvidia/cuda:13.0.2-devel-ubuntu24.04
ENV DEBIAN_FRONTEND=noninteractive PIP_NO_CACHE_DIR=1 HF_HOME=/data/hf PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip python3-venv && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
RUN pip install --upgrade pip && pip install "vllm==0.32.0" "gradio==5.49.1"
RUN useradd -m -u 1000 user && mkdir -p /data/hf && chown -R user /data
USER user
WORKDIR /home/user/app
COPY --chown=user app.py ./
COPY --chown=user examples ./examples
ENV GRADIO_SERVER_NAME=0.0.0.0 GRADIO_SERVER_PORT=7860
EXPOSE 7860
CMD ["python3", "app.py"]

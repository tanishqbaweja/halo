# The same base as the evaluation image (CUDA 13.0.2 devel: vLLM compiles a kernel at start and needs nvcc).
FROM nvidia/cuda:13.0.2-devel-ubuntu24.04
ENV DEBIAN_FRONTEND=noninteractive PIP_NO_CACHE_DIR=1 HF_HOME=/data/hf PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip python3-venv && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
RUN pip install --upgrade pip && pip install "vllm==0.32.0" gradio && pip list 2>/dev/null | grep -i -E "^(vllm|gradio|pillow) "
# the base image's own user 'ubuntu' already has UID 1000, the user a Space runs as
RUN mkdir -p /data/hf /home/ubuntu/app && chown -R 1000:1000 /data /home/ubuntu
USER 1000
ENV HOME=/home/ubuntu
WORKDIR /home/ubuntu/app
COPY --chown=1000:1000 app.py ./
COPY --chown=1000:1000 examples ./examples
ENV GRADIO_SERVER_NAME=0.0.0.0 GRADIO_SERVER_PORT=7860
EXPOSE 7860
CMD ["python3", "app.py"]

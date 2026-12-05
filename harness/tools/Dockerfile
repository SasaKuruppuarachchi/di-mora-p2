FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends graphviz librsvg2-bin fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir wireviz==0.4.1 matplotlib pyyaml

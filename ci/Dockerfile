FROM ubuntu:24.04@sha256:b7521181b30c566b297c6b60a0a59124213353c05552c67c76285ffef2866486
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       7zip=23.01+dfsg-11 binutils ca-certificates curl gcc-13 python3 \
    && ln -s /usr/bin/gcc-13 /usr/local/bin/gcc \
    && rm -rf /var/lib/apt/lists/*
ENV LANG=C.UTF-8 TZ=UTC PYTHONDONTWRITEBYTECODE=1
WORKDIR /src
USER 65534:65534
ENTRYPOINT ["python3", "ci/installer.py"]

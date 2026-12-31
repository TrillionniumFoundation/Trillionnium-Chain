FROM docker.io/library/ubuntu@sha256:90aa95dc2dc1c90f4757324b71c82f19bcafc69e46b22ac44fa3aeef7541a563
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3 git build-essential binutils ca-certificates xz-utils util-linux && rm -rf /var/lib/apt/lists/*
COPY host.py guest.py route-config.json fixtures-v1.json.gz original-arm9-driver.py original-extractor.py /opt/trnm-hosted-tools/
ENV PYTHONDONTWRITEBYTECODE=1 LC_ALL=C PYTHONPATH=/opt/trnm/hepta-62649
RUN python3 -B /opt/trnm-hosted-tools/guest.py tools
CMD ["/bin/sleep", "infinity"]

FROM docker.io/library/ubuntu@sha256:90aa95dc2dc1c90f4757324b71c82f19bcafc69e46b22ac44fa3aeef7541a563
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3 git build-essential binutils ca-certificates xz-utils util-linux && rm -rf /var/lib/apt/lists/*
COPY host.py guest.py bundle.py driver.py prepare_source.py legacy_host.py original-flat-helper.py original-git-helper.py route-config.json fixtures-v1.json.gz /opt/trnm-hosted-tools/
ENV PYTHONDONTWRITEBYTECODE=1 LC_ALL=C
RUN PYTHONPATH=/opt/trnm/hepta-62649 python3 -B /opt/trnm-hosted-tools/guest.py tools
CMD ["/bin/sleep", "infinity"]

FROM --platform=linux/arm64 docker.io/library/rust@sha256:e14e87345b4d5964ddcc3491d27ee046a0f23820f340c3c1e24da6880141f7c0
RUN apt-get update && apt-get install -y --no-install-recommends python3 git && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1

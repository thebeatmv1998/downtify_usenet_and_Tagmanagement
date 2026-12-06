FROM mwader/static-ffmpeg:latest AS ffmpeg-bin
FROM denoland/deno:alpine AS deno-bin

FROM python:3.15-alpine AS builder

WORKDIR /build

COPY requirements.txt .
# Vendored wheels (the release archive ships them) let this step build with
# no network at all - useful when files.pythonhosted.org cannot be resolved.
# A plain git checkout has only .gitkeep here and falls back to PyPI.
COPY wheels/ ./wheels/

# Retry transient DNS/network failures while resolving packages. If the
# build host cannot reach files.pythonhosted.org (Pi-hole, broken container
# DNS, IPv6-only resolution), point this at a reachable PyPI mirror:
#   docker build --build-arg PIP_INDEX_URL=https://<mirror>/simple .
ARG PIP_INDEX_URL=https://pypi.org/simple
ENV PIP_INDEX_URL=${PIP_INDEX_URL} \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN if [ "$(uname -m)" = "x86_64" ] && ls ./wheels/*.whl >/dev/null 2>&1 && \
        pip install --dry-run --no-cache-dir --root-user-action ignore \
            --no-index --find-links=./wheels -r requirements.txt >/dev/null; then \
        echo "Installing Python dependencies from vendored wheels"; \
        pip install --no-cache-dir --root-user-action ignore \
            --no-index --find-links=./wheels -r requirements.txt; \
    else \
        echo "No complete wheelhouse; installing from ${PIP_INDEX_URL}"; \
        pip install --no-cache-dir --root-user-action ignore \
            --retries 10 --timeout 60 -r requirements.txt; \
    fi && \
    pip uninstall --root-user-action ignore -y pip

# Build the Vue frontend so the image is self-contained and never ships a
# stale dist. `npm ci` installs exactly what package-lock.json pins; the
# source is copied afterwards so dependency layers stay cached across
# source-only changes.
# Pinned to the Node.js release that fixes CVE-2026-111497 (Brotli
# decoder). Node is only used to build the SPA in this stage; the final
# runtime image below contains no Node.js at all.
FROM node:26.12.1-alpine AS frontend-builder

WORKDIR /frontend

# Refuse to build with an older 26.x: a cached/floating tag must never
# silently reintroduce the vulnerable runtime.
RUN node -e "const v=process.versions.node.split('.').map(Number); if (v[0] < 26 || (v[0] === 26 && (v[1] < 12 || (v[1] === 12 && v[2] < 1)))) { console.error('Node.js ' + process.versions.node + ' is below the CVE-2026-111497 fixed baseline (26.12.1)'); process.exit(1); }"

COPY frontend/package.json frontend/package-lock.json ./
RUN npm install -g npm@latest && npm ci

COPY frontend/ ./
RUN npm run build

# Final minimal runtime image
FROM python:3.15-alpine

LABEL maintainer="Henrique Sebastião <contato@henriquesebastiao.com>"
LABEL version="3.15.0-usenet.1"
LABEL description="Self-hosted Spotify/YouTube Music downloader with Usenet (Newznab + SABnzbd) and Soulseek support"

# Unraid/usenet fork of henriquesebastiao/downtify: adds the Usenet audio
# source (Newznab indexers + SABnzbd), the YouTube bot-check helpers
# (cookies-keeper, PO-Token provider), album folder cover repair, merge
# split albums, playlist .m3u rebuild, a tag editor and a duplicate finder.
LABEL org.opencontainers.image.title="Downtify (usenet)" \
    org.opencontainers.image.description="Download your Spotify, YouTube Music and Deezer playlists and songs along with album art and metadata, with optional Usenet (Newznab + SABnzbd) and Soulseek audio sources." \
    org.opencontainers.image.version="3.15.0-usenet.1" \
    org.opencontainers.image.authors="Henrique Sebastião <contato@henriquesebastiao.com>" \
    org.opencontainers.image.url="https://github.com/henriquesebastiao/downtify" \
    org.opencontainers.image.source="https://github.com/henriquesebastiao/downtify" \
    org.opencontainers.image.licenses="AGPL-3.0" \
    org.opencontainers.image.documentation="https://github.com/henriquesebastiao/downtify#readme" \
    org.opencontainers.image.vendor="Henrique Sebastião" \
    org.opencontainers.image.base.name="python:3.15-alpine"

# Runtime configuration
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHON_COLORS=0 \
    DOWNTIFY_LOG_LEVEL=info \
    DOWNTIFY_HEALTHCHECK=1 \
    UID=1000 \
    GID=1000 \
    UMASK=022

WORKDIR /downtify

# Small set of runtime utilities:
# user management, privilege dropping, init process, and timezone data.
RUN apk update && apk upgrade --no-cache && \
    apk add --no-cache \
    shadow \
    su-exec \
    tini \
    tzdata 

# Add Deno and its glibc runtime to the Alpine image.
COPY --from=deno-bin /bin/deno /usr/local/bin/deno
COPY --from=deno-bin /usr/local/lib/glibc /usr/local/lib/glibc
COPY --from=deno-bin /lib/ld-linux-* /lib/
RUN mkdir -p /lib64 && ln -sf /usr/local/lib/glibc/ld-linux-* /lib64/

# Remove the Python packages that come with the base image before
# copying in the exact environment built above.
RUN rm -rf /usr/local/lib/python3.15/site-packages/*

# Add FFmpeg/ffprobe binaries
COPY --from=ffmpeg-bin /ffmpeg /usr/local/bin/ffmpeg
COPY --from=ffmpeg-bin /ffprobe /usr/local/bin/ffprobe

# Copy Python dependencies and their installed CLI entry points
COPY --from=builder /usr/local/lib/python3.15/site-packages /usr/local/lib/python3.15/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Application files
COPY --chmod=755 main.py entrypoint.sh healthcheck.sh ./
COPY downtify ./downtify

COPY --from=frontend-builder /frontend/dist ./frontend/dist

# Normalize scripts to Unix line endings
RUN sed -i 's/\r$//g' entrypoint.sh healthcheck.sh

ENV PATH="/home/downtify/.local/bin:${PATH}"

VOLUME /downloads
VOLUME /data

# 8000 unless DOWNTIFY_PORT or Settings > Apps choose another.
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ./healthcheck.sh

ENTRYPOINT ["/sbin/tini", "-g", "--", "./entrypoint.sh"]

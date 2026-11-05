# Image de Jarvis pour le VPS (stack jarvps, derrière Traefik).
#
# L'image ne contient que ce qui sert à faire tourner Jarvis : Python et ses
# bibliothèques, Node et Claude Code. Le code n'y est PAS : le dépôt entier est
# monté sur /app par le docker-compose du VPS. Un `git pull` sur le VPS suffit
# donc pour le code, et les fichiers de travail (workspace/, data/agence/,
# memory/, .jarvis-state.json) restent sur le disque du VPS. L'image ne se
# reconstruit vraiment que si requirements.txt ou les versions ci-dessous
# changent.
#
# Construite depuis jarvis/ : docker build -t jarvis .

FROM python:3.12-slim-bookworm AS deps

# pycairo (svglib, skill mandat) se compile : il lui faut gcc et cairo.
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential pkg-config libcairo2-dev \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install --no-cache-dir --disable-pip-version-check -r /tmp/requirements.txt


FROM node:22-bookworm-slim AS node


FROM python:3.12-slim-bookworm

# Même uid/gid que le compte qui possède le dépôt sur le VPS : le code est
# monté en écriture (workspace/, data/agence/).
ARG JARVIS_UID=1000
ARG JARVIS_GID=1000
# Version épinglée : une mise à jour de Claude Code se fait ici, pas toute seule.
ARG CLAUDE_CODE_VERSION=2.1.311

RUN apt-get update \
 && apt-get install -y --no-install-recommends libcairo2 ca-certificates \
 && rm -rf /var/lib/apt/lists/*

COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && npm install -g --no-fund --no-audit "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" \
 && npm cache clean --force

COPY --from=deps /opt/venv /opt/venv

RUN groupadd -g "${JARVIS_GID}" jarvis \
 && useradd -u "${JARVIS_UID}" -g "${JARVIS_GID}" -m -d /home/jarvis -s /usr/sbin/nologin jarvis

# HOME garde la connexion et les conversations de Claude Code : volume sur le VPS.
# Pas de JARVIS_HOST ici : l'image écoute sur 127.0.0.1 par défaut. Seul le
# compose du VPS, derrière Traefik et sa basicAuth, pose JARVIS_HOST=0.0.0.0.
ENV PATH=/opt/venv/bin:$PATH \
    HOME=/home/jarvis \
    PYTHONUNBUFFERED=1 \
    DISABLE_AUTOUPDATER=1 \
    JARVIS_OPEN_BROWSER=false

USER jarvis
WORKDIR /app/jarvis
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/info', timeout=4)"]

CMD ["python", "main.py"]

# API de OpenForge. Cursor + Gemini (cuentas propias) + Codex opcional + Chromium.
FROM python:3.12-slim
ENV DEBIAN_FRONTEND=noninteractive PLAYWRIGHT_BROWSERS_PATH=/opt/pw
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates gnupg git libatomic1 \
 && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
 && apt-get install -y --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*

# Gemini + Claude por npm. Codex: intento best-effort (no tumba el build).
RUN npm install -g @google/gemini-cli @anthropic-ai/claude-code \
 && npm cache clean --force \
 && ( \
      npm install -g @openai/codex@latest \
      && ROOT="$(npm root -g)" \
      && JS="$ROOT/@openai/codex/bin/codex.js" \
      && test -f "$JS" \
      && V="$(node -p "require('$ROOT/@openai/codex/package.json').version")" \
      && npm install -g "@openai/codex@${V}-linux-x64" \
      && printf '#!/bin/sh\nexec node "%s" "$@"\n' "$JS" > /usr/local/bin/codex \
      && chmod +x /usr/local/bin/codex \
      && /usr/local/bin/codex --version \
      || echo "AVISO: Codex no quedó instalado; Cursor/Gemini siguen disponibles" \
    )

RUN useradd -m -u 1000 user
WORKDIR /app
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && python -m playwright install --with-deps chromium && chmod -R a+rX /opt/pw
COPY --chown=user . .
RUN mkdir -p /app/data /tmp/openforge-sesiones /tmp/openforge-data \
 && chown -R user:user /app /tmp/openforge-sesiones /tmp/openforge-data /usr/local/lib/node_modules /usr/local/bin || true
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:/usr/local/bin:$PATH
# Cursor CLI — prioridad para cuentas propias del jurado
RUN curl -fsS https://cursor.com/install | bash \
 && (command -v agent || command -v cursor-agent)
ENV OPENFORGE_SANDBOX=local PORT=7860 \
    OPENFORGE_SESIONES=/tmp/openforge-sesiones \
    OPENFORGE_DATA=/tmp/openforge-data/db.json \
    OPENFORGE_CLI_CONCURRENCIA=1
EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips=*"]

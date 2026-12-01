# SPDX-License-Identifier: MIT
# Multi-stage, non-root production container for B.U.T.L.E.R. Vanilla Edition

FROM node:22-alpine AS builder
WORKDIR /app

COPY package.json package-lock.json* bun.lock* ./
RUN npm ci

COPY tsconfig.json vite.config.ts index.html metadata.json ./
COPY public ./public
COPY src ./src
COPY server ./server
COPY server.ts ./

RUN npm run build && npm prune --omit=dev

FROM node:22-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production \
    PORT=3000 \
    HOST=0.0.0.0

RUN addgroup -g 1001 -S butler && \
    adduser -S -u 1001 -G butler butler

COPY --from=builder --chown=butler:butler /app/package.json ./
COPY --from=builder --chown=butler:butler /app/node_modules ./node_modules
COPY --from=builder --chown=butler:butler /app/dist ./dist
COPY --from=builder --chown=butler:butler /app/public ./public
COPY --from=builder --chown=butler:butler /app/server ./server
COPY --from=builder --chown=butler:butler /app/server.ts ./
COPY --from=builder --chown=butler:butler /app/tsconfig.json ./

USER butler
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:3000/api/meta').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"

CMD ["npm", "start"]

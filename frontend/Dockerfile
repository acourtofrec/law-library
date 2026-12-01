# Next.js frontend, standalone output (Brief Part 2, B)
FROM node:22-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-bookworm-slim AS builder
WORKDIR /app
# Baked in at build time (Next.js): church link on the home page, and where /api/v1 is forwarded
ARG NEXT_PUBLIC_CHURCH_URL=""
ARG INTERNAL_API_URL="http://backend:8000"
ENV NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_CHURCH_URL=$NEXT_PUBLIC_CHURCH_URL INTERNAL_API_URL=$INTERNAL_API_URL
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:22-bookworm-slim AS runner
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
# Standalone output does not include static files or public/ — copy both.
COPY --from=builder --chown=1000:1000 /app/.next/standalone ./
COPY --from=builder --chown=1000:1000 /app/.next/static ./.next/static
COPY --from=builder --chown=1000:1000 /app/public ./public
USER 1000:1000
EXPOSE 3000
CMD ["node", "server.js"]

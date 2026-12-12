FROM node:22-alpine AS builder

# Set working directory
WORKDIR /app

# Production mode
ENV NODE_ENV=production

# -----------------------------
# Build Arguments
# -----------------------------
ARG VITE_API_BASE_URL

# Convert ARG -> ENV for Vite build
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

# Install pnpm
RUN corepack enable && corepack prepare pnpm@10.13.1 --activate

# Copy dependency files
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./

# Install dependencies
RUN pnpm install --frozen-lockfile

# Copy application files
COPY . .

# Build application
RUN echo "API URL: '${VITE_API_BASE_URL}' (empty = same origin)" \
    && pnpm run build

# ===================================
# Production Stage
# ===================================
FROM nginx:alpine

ARG ALPINE_MIRROR=dl-cdn.alpinelinux.org
ARG APK_CACHE_BUST=1

# Pick up OS security fixes released after the base image was published
# Keep dl-cdn as fallback so zero-day patches not yet synced to mirror are still installed
# hadolint ignore=DL3017
RUN echo "apk-refresh=${APK_CACHE_BUST}" >/dev/null \
    && if [ "$ALPINE_MIRROR" != "dl-cdn.alpinelinux.org" ]; then \
         cp /etc/apk/repositories /tmp/repos.orig \
         && sed "s#dl-cdn.alpinelinux.org#$ALPINE_MIRROR#g" /tmp/repos.orig > /etc/apk/repositories \
         && cat /tmp/repos.orig >> /etc/apk/repositories \
         && rm -f /tmp/repos.orig; \
       fi \
    && apk upgrade --no-cache

# Copy frontend build
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy nginx template
COPY nginx.conf /etc/nginx/templates/default.conf.template

# Expose nginx port
EXPOSE 80

# Start nginx
CMD ["nginx", "-g", "daemon off;"]
FROM node:24-alpine@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS build
WORKDIR /app
ARG VITE_SECURITY_ENFORCED=false
ENV VITE_SECURITY_ENFORCED=$VITE_SECURITY_ENFORCED
COPY frontend/package*.json ./
RUN npm ci
COPY frontend ./
ARG VITE_API_BASE_URL=/api/v1
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

FROM nginx:1.29-alpine@sha256:5616878291a2eed594aee8db4dade5878cf7edcb475e59193904b198d9b830de
RUN apk upgrade --no-cache
RUN addgroup -S serviceops && adduser -S serviceops -G serviceops && mkdir -p /var/cache/nginx /var/run /var/log/nginx && chown -R serviceops:serviceops /var/cache/nginx /var/run /var/log/nginx /usr/share/nginx/html
COPY infra/nginx.conf /etc/nginx/nginx.conf
COPY --from=build /app/dist /usr/share/nginx/html
USER serviceops
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=5s --retries=6 CMD wget -q -O /dev/null http://127.0.0.1:8080/

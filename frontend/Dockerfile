# Frontend image. Build from the repository root:
#   docker build -f frontend/Dockerfile -t coretas-frontend .

# 1. Build the app (type check + Vite production build). Slim (glibc) rather than alpine:
#    Vite, Rolldown and oxlint ship native binaries and the lock file was resolved on glibc.
FROM node:26.14.0-slim AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2. Serve the static files with nginx; no Node in the final image.
FROM nginx:1.30.8-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80

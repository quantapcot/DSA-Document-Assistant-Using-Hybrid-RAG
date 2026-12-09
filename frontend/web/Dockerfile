FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN VITE_API_BASE_URL=/ VITE_USE_MOCK_API=false npm run build \
    && rm -f dist/mockServiceWorker.js

FROM nginx:1.30-alpine
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
COPY nginx/backend-proxy.conf /etc/nginx/backend-proxy.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/

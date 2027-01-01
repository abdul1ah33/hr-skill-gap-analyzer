# The proxy image: Caddy serving the built frontend (docs/deployment.md).
# The app calls the API at the relative path /api, and Caddy sends /api
# to the backend (deploy/Caddyfile), so one build works on any domain.
FROM node:22-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
ARG VITE_API_URL=/api
ENV VITE_API_URL=$VITE_API_URL
# Only for the demo website (deploy/demo)
ARG VITE_DEMO_MODE=false
ENV VITE_DEMO_MODE=$VITE_DEMO_MODE
# For a copy in a folder of a shared domain: /demo/
ARG VITE_BASE=/
ENV VITE_BASE=$VITE_BASE
RUN npm run build


FROM caddy:2

COPY --from=build /app/dist /srv/frontend

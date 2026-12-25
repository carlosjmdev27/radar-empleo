# Etapa 1: compila TypeScript con todas las dependencias.
FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json tsconfig.build.json ./
COPY src ./src
# Tras compilar se quitan las dependencias de desarrollo: no viajan a la imagen final.
RUN npm run build && npm prune --omit=dev

# Etapa 2: solo lo necesario para ejecutar.
FROM node:22-slim
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist

# La imagen de Node trae el usuario sin privilegios "node"; /app/data es el volumen de la BD.
RUN mkdir -p /app/data && chown node /app/data
USER node

EXPOSE 8001
CMD ["node", "dist/server.js"]

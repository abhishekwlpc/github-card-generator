FROM nginx:alpine

# Copy the frontend file
COPY index.html /usr/share/nginx/html/index.html

# We use an entrypoint script to inject the BACKEND_URL into the HTML
# This allows the frontend to point to the correct backend in different environments
RUN echo '#!/bin/sh' > /docker-entrypoint.d/40-inject-backend-url.sh && \
    echo 'sed -i "s|http://localhost:8080|$BACKEND_URL|g" /usr/share/nginx/html/index.html' >> /docker-entrypoint.d/40-inject-backend-url.sh && \
    chmod +x /docker-entrypoint.d/40-inject-backend-url.sh

EXPOSE 80

# Nginx alpine image has its own entrypoint that runs scripts in /docker-entrypoint.d/

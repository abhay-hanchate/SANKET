# Goldline backend for Render: routing engine (GraphHopper jar) and API in one container.
FROM eclipse-temurin:21-jre AS java

FROM python:3.13-slim
COPY --from=java /opt/java/openjdk /opt/java
ENV PATH="/opt/java/bin:$PATH" PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt

# Routing jar (Maven Central) and the Mumbai road data (this repo's release), both checked by hash
ADD https://repo1.maven.org/maven2/com/graphhopper/graphhopper-web/11.1/graphhopper-web-11.1.jar routing/graphhopper-web-11.1.jar
ADD https://github.com/abhay-hanchate/SANKET/releases/download/routing-data-v1/mmr.osm.pbf routing/mmr.osm.pbf
RUN echo "6e6c173c2b46cb0a3c1df124b2144d557931597e  routing/graphhopper-web-11.1.jar" | sha1sum -c -
RUN echo "ff80d3a9322e6c0c83e88fac7ad954b62c206afa  routing/mmr.osm.pbf" | sha1sum -c -

# Build the road graph now, so the small runtime instance only has to load it
COPY routing/config.yml routing/
RUN cd routing && java -Xmx1g -jar graphhopper-web-11.1.jar import config.yml

COPY backend/ backend/
COPY data/ data/
RUN cd backend && python db.py

COPY deploy/start.sh deploy/
CMD ["sh", "deploy/start.sh"]

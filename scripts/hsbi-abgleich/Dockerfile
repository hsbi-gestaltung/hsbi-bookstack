# HSBI-Abgleich: Änderungsüberwachung für verlinkte hsbi.de-Seiten
FROM alpine:3.20

RUN apk add --no-cache python3 tzdata \
    && adduser -D -u 1000 abgleich \
    && mkdir -p /data && chown abgleich:abgleich /data

COPY abgleich.py bsclient.py fetcher.py /app/

USER abgleich
WORKDIR /app
ENV TZ=Europe/Berlin PYTHONUNBUFFERED=1 STATE_PATH=/data/abgleich-state.json
VOLUME ["/data"]
CMD ["python3", "/app/abgleich.py"]

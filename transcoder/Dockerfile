# HSBI Bookstack video transcoder (replaces the QuickHelp cron job + ffmpeg scripts)
FROM alpine:3.20

RUN apk add --no-cache ffmpeg python3 py3-pymysql curl tzdata \
    && adduser -D -u 1000 transcoder \
    && mkdir -p /work && chown transcoder:transcoder /work

COPY transcode.py /usr/local/bin/transcode.py

USER transcoder
ENV TZ=Europe/Berlin PYTHONUNBUFFERED=1
VOLUME ["/work"]
CMD ["python3", "/usr/local/bin/transcode.py"]

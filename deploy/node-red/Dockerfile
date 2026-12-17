FROM nodered/node-red:4.1.7

USER root

RUN apk add --no-cache su-exec

COPY --chown=1000:1000 deploy/node-red/flows.json /opt/telco/flows.json
COPY --chown=1000:1000 deploy/node-red/settings-cloud.js /opt/telco/settings.js

COPY deploy/node-red/start-cloud.sh /opt/telco/start-cloud.sh

RUN chmod 755 /opt/telco/start-cloud.sh

ENV PORT=1880
ENV FLOWS=""

EXPOSE 1880

ENTRYPOINT ["/opt/telco/start-cloud.sh"]

CMD ["--userDir", "/data", "--settings", "/opt/telco/settings.js"]

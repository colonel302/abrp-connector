ARG BUILD_FROM=python:3.12-alpine
FROM ${BUILD_FROM}

# Keine externen Python-Abhaengigkeiten: main.py nutzt nur die Standardbibliothek.
COPY main.py /app/main.py
COPY run.sh /run.sh
RUN chmod a+x /run.sh

CMD [ "/run.sh" ]
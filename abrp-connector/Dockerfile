ARG BUILD_FROM=python:3.12-alpine
FROM ${BUILD_FROM}

# Keine externen Python-Abhaengigkeiten: main.py nutzt nur die Standardbibliothek.
COPY main.py /app/main.py
COPY run.sh /run.sh
RUN chmod a+x /run.sh

# .config-Ordner + Vorlage fuer secrets.json anlegen (beim Image-Build).
# Der Nutzer kopiert secrets.example.json zu secrets.json und traegt
# seine Token ein. Die echte secrets.json liegt NIE im Repo.
RUN mkdir -p /data/.config \
    && printf '{\n  "abrp_api_key": "DEIN_ABRP_API_KEY_HIER",\n  "abrp_tlm_token": "DEIN_ABRP_USER_TOKEN_HIER"\n}\n' > /data/.config/secrets.example.json

CMD [ "/run.sh" ]
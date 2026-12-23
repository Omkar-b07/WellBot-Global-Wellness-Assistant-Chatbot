FROM rasa/rasa-sdk:3.6.2@sha256:9ebc0abc5b36d9420343a197bdfd9c478155ca86871dc08f8e823c76f484c948 AS actions
USER root
RUN pip install --no-cache-dir --disable-pip-version-check SQLAlchemy==1.4.54 greenlet==3.1.1 && pip check
WORKDIR /app
COPY actions/ actions/
COPY container.py .
# Empty by default. A prepared local encoder is optional and never downloaded.
COPY models*/concepts-v1.jso[n] container.py /opt/optional/
USER 1001:1001
ENTRYPOINT ["python", "container.py", "actions"]

FROM rasa/rasa:3.6.2-full@sha256:c4712126a48ded67a12d6ab0af8e118377876c04d9deb76cf92ab2803baebbb7 AS nlp
WORKDIR /app
COPY private_tracker.py credentials.yml endpoints.docker.yml container.py ./
COPY actions/__init__.py actions/language.py actions/followup.py actions/aliases.json ./actions/
USER 1001:1001
ENTRYPOINT ["python", "container.py", "rasa"]

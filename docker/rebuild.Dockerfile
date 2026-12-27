# The rebuild runs in this image. It has no simulator and no original world.
FROM python:3.12-slim
COPY pyproject.toml README.md /reprise/
COPY src /reprise/src
RUN pip install --no-cache-dir /reprise
ENTRYPOINT ["reprise"]

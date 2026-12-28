FROM docker.io/library/python:3.12-slim-bookworm@sha256:0f086103b026048cc50cb5da25ec435c023c5241a83fc44daea593377abc61c4
WORKDIR /studio
COPY --chown=65534:65534 PULL.md SWG738.md ACTION_TESTS.md DISPOSABLE.md fresh.py ./
COPY --chown=65534:65534 disposable/ disposable/
COPY --chown=65534:65534 docs/ docs/
COPY --chown=65534:65534 README.md pyproject.toml swg-tests.py swg-tests.ps1 build_release.py Dockerfile .dockerignore ./
COPY --chown=65534:65534 swg_test_studio/ swg_test_studio/
COPY --chown=65534:65534 tests/ tests/
COPY --chown=65534:65534 devtools/ devtools/
RUN python -B build_release.py --output /build/swg-test-studio.zip
USER 65534:65534
CMD ["python", "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]

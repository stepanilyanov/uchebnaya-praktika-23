FROM python:3.12-slim
WORKDIR /app
COPY resource_planner resource_planner
COPY data data
COPY sql sql
COPY tests tests
RUN useradd --uid 10001 --create-home planner && mkdir results && chown planner:planner results
USER 10001
CMD ["python", "-m", "resource_planner"]

FROM python:3.11-slim
WORKDIR /app
COPY simulation_scorer.py /app/
COPY . /app/scenarios
CMD ["python","/app/simulation_scorer.py","/app/scenarios/2024_crowdstrike.yaml","/app/examples/crowdstrike_2024_actual_log.csv"]

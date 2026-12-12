FROM docker.io/library/python:3.13-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY elevator_control_fsm/ ./elevator_control_fsm/

EXPOSE 8761 8762 8763 8764 8765

CMD ["python3", "-m", "elevator_control_fsm.server", "--host", "0.0.0.0", "--base-port", "8761"]

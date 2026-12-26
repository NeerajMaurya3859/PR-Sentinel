from celery import Celery

from app.config import get_settings

celery = Celery("sentinel", broker=get_settings().redis_url, include=["app.worker.tasks"])
celery.conf.update(
    task_ignore_result=True,          # status lives in PostgreSQL
    task_acks_late=True,              # redeliver if a worker dies mid-task
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    accept_content=["json"],          # never accept pickle
    broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 5},
    task_publish_retry_policy={"max_retries": 2, "interval_start": 0.2},
    broker_connection_retry_on_startup=True,
)

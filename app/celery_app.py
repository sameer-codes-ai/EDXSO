import os
from celery import Celery

celery = Celery(
    "video_worker",
    broker=os.environ["REDIS_URL"],
    include=["app.tasks"]
)

celery.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    task_serializer="json",
    accept_content=["json"],
    broker_connection_retry_on_startup=True,
    broker_transport_options={"visibility_timeout": 180, "socket_connect_timeout": 2, "socket_timeout": 3},
    task_default_queue="generation",
    worker_hijack_root_logger=False,
    task_soft_time_limit=110,
    task_time_limit=120
)

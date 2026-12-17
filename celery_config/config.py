from kombu import Queue

CELERY_CONFIG = {
    "accept_content": ["json"],
    "task_serializer": "json",
    "result_serializer": "json",
    "timezone": "UTC",
    "enable_utc": True,
    "task_default_queue": "default",
    "task_queues": (Queue("default", routing_key="default"),),
    "worker_prefetch_multiplier": 1,
    "task_time_limit": 30 * 60,
    "task_soft_time_limit": 25 * 60,
}

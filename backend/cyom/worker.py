from celery import Celery

from .config import REDIS_URL

app = Celery("cyom", broker=REDIS_URL)
app.conf.update(task_ignore_result=True, accept_content=["json"])


@app.task(name="cyom.ping", ignore_result=False)
def ping():
    return "pong"

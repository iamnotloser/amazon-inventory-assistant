"""Run separately from web workers; after restart, a missed reminder is attempted once that day."""
import logging
import time
from . import db
from .feishu import ReminderError

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
db.initialize()
while True:
    try:
        # The legacy single-recipient sender is intentionally disabled until
        # reminders are generated and deduplicated per authenticated recipient.
        logging.info('多人权限模式：真实提醒暂停，等待逐人发送功能')
    except ReminderError as exc:
        logging.warning('%s',exc)
    except Exception:
        logging.exception('提醒任务异常')
    time.sleep(30)

"""Run separately from web workers for enabled employee reminders."""
import logging
import time
from datetime import datetime, timezone
from . import db
from .main import all_rows
from .personal_reminders import process_due

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
def main():
    db.initialize()
    logging.warning('企业空间隔离改造期间，原定时提醒已暂停')

if __name__ == '__main__':
    main()

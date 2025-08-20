import os
from datetime import datetime
from loguru import logger
from price_range_app.algo_models import read_state_config

def auto_terminate_decorator(func):
    def inner(*args):
        try:
            # return func(*args)
            state_config_df = read_state_config()
            state_config_data = state_config_df.iloc[0].to_dict()
            trading_end_time = state_config_data["trading_end_time"]
            trading_end_time = datetime.strptime(trading_end_time, "%H:%M:%S").time()
            curr_time = datetime.now().time()
            # state_json = get_state_json()
            if curr_time > trading_end_time:
                # if not state_json.get("auto_square_off"):
                #     state_json["auto_square_off"] = True
                #     save_state_json(state_json)
                    # exit_from_all_trades()
                logger.info("Auto termination of the script because trading hours are closed")
                os._exit(1)
            # elif state_json.get("auto_terminate"):
            #     logger.info("Auto termination of the script because of force termination")
            #     os._exit(1)
            return func(*args)
        except Exception as e:
            logger.error(e)
            return inner
    return inner


def try_except_decorator(func):
    def inner(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(f"Exception occurred in {func.__name__}: {e}")
            logger.exception(e)
    return inner


def try_except_decorator_for_class_no_params(func):
    def inner(self):
        try:
            return func(self)
        except Exception as e:
            logger.error(f"Exception occurred in {func.__name__}: {e}")
            logger.exception(e)
    return inner
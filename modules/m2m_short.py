import time
import pandas as pd
from loguru import logger
# from modules.conditions_short import check_for_holding_any_trade 
# from modules.square_off_short import exit_from_all_trades
from rf_app.utils import config, get_quantity, get_broker_api_obj , config
from rf_app.algo_models import Holdings, fetch_model_df, get_db, get_complete_db , fetch_all_tables, read_state_config, read_config, get_current_config

global api_obj



def create_mtm_api_obj(emlun = True):
    global api_obj , emln
    config_data = get_current_config()
    emln = config_data.is_emulated
    api_obj, error_msg = get_broker_api_obj(emuln=emln)

def get_broker_mtm():
    global api_obj 
    data = {}
    api_obj, error_msg = get_broker_api_obj(emuln=False)
    r_pnl, ur_pnl, marginused, available_funds = 0, 0, 0, -1
    config_data = get_current_config()
    trading_broker = config_data.trading_broker
    try:
        if trading_broker == "zerodha":

            
            ze_res = api_obj.positions()
            pnl_res = 0
            pnl_unres = 0
            if ze_res:
                for pos in ze_res["net"]:
                    quantity = pos["quantity"]
                    if not quantity:
                        pnl_res+=pos["pnl"]
                        continue
                    tradingsymbol = pos["tradingsymbol"]
                    exchange = pos["exchange"]
                    multiplier = pos["multiplier"]
                    sell_value = pos["sell_value"]
                    buy_value = pos["buy_value"]
                    ltp_data = api_obj.ltp(f"{exchange}:{tradingsymbol}")
                    ltp = ltp_data[f"{exchange}:{tradingsymbol}"]["last_price"]
                    pnl_unres+=(sell_value-buy_value) + (quantity*ltp*multiplier)

                r_pnl = pnl_res
                ur_pnl = pnl_unres
                available_funds = 0

        elif trading_broker == "shoonya" or trading_broker == "flattrade":
            
            res = api_obj.get_positions()
            if res:
                for r in res:
                    ur_pnl += float(r['urmtom'])
                    r_pnl += float(r['rpnl'])
            try:
                margins_limits = api_obj.get_limits()
                marginused = float(margins_limits.get("marginused",0))
                available_funds = float(margins_limits["cash"])-marginused
            except Exception as e:
                logger.error(e)
                available_funds = 0
    except Exception as e:
        logger.error(f"Broker MTM Error : {e}")
    
    day_m2m = r_pnl + ur_pnl
    data["marginused"] = marginused
    data["realised_pnl"] = r_pnl
    data["unrealised_pnl"] = ur_pnl
    data["day_m2m"] = day_m2m
    data["available_funds"] = available_funds
    return data


# def cal_local_rpnl(index):
#     rpnl = 0
#     trade_order_list = fetch_model_df(Holdings)
#     index = index.upper()
#     if not trade_order_list.empty:
#         # trade_order_list = trade_order_list[(trade_order_list['index'] == index) & (trade_order_list['status']=='CLOSED')]
#         trade_order_list = trade_order_list[(trade_order_list['status']=="CLOSED")]
        
#         if not trade_order_list.empty:
#             for _,row in trade_order_list.iterrows():
#                 # if not row['equity'] in saved_equity:
#                 #     continue
#                 pnl=0
                
#                 pnl = (row['entry_price']-row['exit_price'])*row['quantity']
#                 # print('rpnl', row['equity'],pnl,rpnl)
#                 rpnl+=pnl
#     return rpnl

def cal_local_rpnl(index):
    rpnl = 0
    trade_order_list = fetch_model_df(Holdings)
    if not trade_order_list.empty:
        trade_order_list = trade_order_list[trade_order_list['status'] == "CLOSED"]
        for _, row in trade_order_list.iterrows():
            pnl = (row['entry_price'] - row['exit_price']) * row['quantity']
            rpnl += pnl
    return rpnl

def cal_local_urpnl(index):
    urpnl_cl = 0
    trade_order_list = fetch_model_df(Holdings)
    if not trade_order_list.empty:
        trade_order_list = trade_order_list[trade_order_list['status'] == "OPEN"]
        for _, row in trade_order_list.iterrows():
            instrument = row['tradingsymbol']
            last_tick_data = get_db(instrument, type="data")
            if last_tick_data is not None:
                # is_latest_data = -10 <= last_tick_data[3] <= 20
                
                # if is_latest_data:
                    # urpnl = float(row['entry_price']) - last_tick_data[-1]
                urpnl = float(row['entry_price']) - last_tick_data[5]
                    
                urpnl_cl += round(urpnl * row['quantity'], 2)
    return urpnl_cl


# def cal_local_urpnl(index):
#     urpnl_cl = 0
#     index = index.upper()
#     trade_order_list = fetch_model_df(Holdings)
#     if not trade_order_list.empty:
#         # trade_order_list = trade_order_list[(trade_order_list['index'] == index) & (trade_order_list['status']=="OPEN")]
#         trade_order_list = trade_order_list[(trade_order_list['status']=="OPEN")]
#         logger.info(f"{trade_order_list=}")


#     if not trade_order_list.empty:
#         for _,row in trade_order_list.iterrows():
            
#             instrument = row['tradingsymbol']
#             # last_tick_data = get_db(instrument,type="tick")
#             last_tick_data = get_db(instrument,type="data")
            
#             # lot_size= saved_equity[row['equity']]['lot_size']
#             # logger.info(f"last_tick_data {instrument}_tick : {last_tick_data}")
#             if last_tick_data is not None:
#                 is_latest_data = -10 <= last_tick_data[3] <= 20
#                 if is_latest_data: #test
#                     urpnl = float(row['entry_price']) - last_tick_data[-1]
#                     # print('urpnl' ,instrument,urpnl,round(urpnl*row['quantity'], 2))
#                     urpnl_cl += round(urpnl*row['quantity'], 2)
#     return urpnl_cl


def get_local_mtm(index):
    data = {}
    r_pnl, ur_pnl = 0, 0
    trading_orders_df = []
    tables_name = []
    config_data = config.read()
    try:
        ur_pnl = cal_local_urpnl(index)
        r_pnl = cal_local_rpnl(index)
    except Exception as e:
        logger.error(f"Local MTM Error : {e}")

    day_m2m = float(r_pnl) + float(ur_pnl)
    data["realised_pnl"] = r_pnl
    data["unrealised_pnl"] = ur_pnl
    data["day_m2m"] = day_m2m
    data["available_funds"] = 1000000
    return data



def get_mtm(local=False,index="NIFTY"):
    if local:
        mtm_data = get_local_mtm(index)
        # emulation
    else:
        mtm_data = get_broker_mtm(index)
        # broker mtm
    if mtm_data is None:
        return None
    mtm_data = {k: round(v, 2) for k, v in mtm_data.items()}
    return mtm_data

from .buy_sell_instrument import  sell_instrument, buy_instrument
import time
from loguru import logger
from datetime import datetime
from rf_app.utils import get_broker_api_obj, timestamp_format, round_to_nearest, config
from rf_app.algo_models import db,get_complete_db, update_order_status, fetch_model_df, Holdings, insert_order_data
import pandas as pd



def get_index_info(index):
  if index == "NIFTY":
    info = {
      "exchange": "NFO",
      "name": "NIFTY",
      "segment": "NFO-OPT",
      "token": 26000,
      "step": 50
      }
  elif index == "SENSEX":
    info = {
      "exchange": "BFO",
      "name" : "BSXOPT",
      "segment" :"BFO-OPT",
      "token" : 1,
      "step" : 100
    }
  elif index == "BANKNIFTY":
      info = {
          "exchange": "NFO",
          "name": "BANKNIFTY",
          "segment": "NFO-OPT",
          "token": 26009,
          "step": 100
        }

  return info

# to update the holdings table fields like status: open to close, remarks: auto_square_off,update exit order id using entry_order_id
def update_track_table(index, entry_order_id, exit_time, exit_price,status='CLOSED',exit_color=None,exit_order_id=None):
        with db.atomic():
            # Holdings.update(status=status).where((Holdings.entry_order_id == entry_order_id) & (Holdings.index == index)).execute()
            Holdings.update(status=status).where((Holdings.entry_order_id == entry_order_id)).execute()
            
            if exit_order_id is None:
                # Holdings.update(status=status).where((Holdings.entry_order_id == entry_order_id) & (Holdings.index == index)).execute()
                Holdings.update(status=status).where((Holdings.entry_order_id == entry_order_id)).execute()
                
            else:
                # Holdings.update(status=status, exit_time=exit_time, exit_order_id = exit_order_id, exit_price = exit_price).where((Holdings.entry_order_id == entry_order_id) & (Holdings.index == index)).execute()
                Holdings.update(status=status, exit_time=exit_time, exit_order_id = exit_order_id, exit_price = exit_price,exit_color=exit_color).where((Holdings.entry_order_id == entry_order_id)).execute()
                

# to update the new exit order details in the instrument_order table 
def update_insert_order_status(equity,check_order,price,status):
    data = {
            "order_id": check_order["order_id"],
            "order_timestamp": pd.to_datetime(datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            "exchange_timestamp": pd.to_datetime(datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            "tradingsymbol": check_order["tradingsymbol"],
            "order_type": check_order["order_type"],
            "transaction_type": check_order["transaction_type"],
            "quantity": check_order["quantity"],
            "sl": check_order["sl"],
            "price": price,
            "t1": check_order["t1"],
            "pnl": check_order["pnl"],
            "status": status,
            "remark": "auto_square_off"
        }
    insert_order_data(equity,data)
    logger.info(f'insert : {data}')


def exit_from_all_trades(index, is_emulated, signal_name="auto_square_off", init=True):
    try:
        emulation = is_emulated
        logger.info("Exiting all trades")
        api_obj, error_msg = get_broker_api_obj()
        # config_data = config.read()
        # config_data_df = read_state_config()
        # config_data_df = get_current_config_df(index_name=index)
        # print(config_data_df)
        # logger.debug(f"{index=} config df => {config_data_df}")
        # if config_data_df is None or config_data_df.empty:
            # logger.error("Config DataFrame is empty or None.")
            # return  # or handle gracefully
        
        # config_data = config_data_df.iloc[0]
        # index = config_data['index']
        info = get_index_info(index)
        exchange = info['exchange']
        # config_data = config_data_df.iloc[0].to_dict()
        holding_df = fetch_model_df(Holdings)
        # holding_df['candle_timestamp'] = pd.to_datetime(holding_df['candle_timestamp'])
        if holding_df.empty:
            logger.info("Not in any trade")
            time.sleep(1)
            return 
        
        trade = holding_df[(holding_df['status'] == "OPEN")]
        # flag-> true:open, false:closed
        # saved_equity = get_saved_equity()
        
        # saved_equity_df = set([row.tradingsymbol for row in AlgoSymbols.select(AlgoSymbols.tradingsymbol)])
        # saved_equity_df = TradeConfig.select().order_by(TradeConfig.created_at.desc()).first()
        # saved_equity = {row['tradingsymbol']: row.to_dict() for _, row in saved_equity_df.iterrows()}
        for _, row in trade.iterrows():
            # if row['equity'] not in saved_equity or not saved_equity[row['equity']]['trade_enable']:
            #     continue
            # exchange = saved_equity[row['equity']]['exchange']
            # exchange = "NFO"
            logger.info(f"Auto_square :{row['tradingsymbol']=}, {row['entry_order_id']=}")
            tradingsymbol = row['tradingsymbol']
            try:
                # orders_df = get_complete_db(row['equity'], type="order", return_df=True)
                orders_df = get_complete_db(instrument=tradingsymbol,type="order",return_df=True)
                print("hi",orders_df)
            except:
                logger.info(f"No order_df")
                continue
            if orders_df.empty:
                logger.warning(f"Order file has less than 1 rows for {tradingsymbol}")
                continue

            last_valid_buy_order = True
            renko_triggered_timestamp = datetime.strftime(datetime.now(), timestamp_format) 
            if 'OPEN' in row['status']:
                # real trade
                # if not config_data['is_emulated']:
                #     order_book = api_obj.get_orders_book()
                #     if not order_book[-1]:
                #         continue
                #     order_book = order_book[0][0]
                #     order_book_df = pd.DataFrame(order_book)
                #     order_book_df = order_book_df[order_book_df['order_id']==row['order_id']]
                #     if not order_book_df.empty:
                #         if not config_data['is_emulated']:
                #             # api_obj.cancel_bo_order(row['order_id'])
                #             api_obj.cancel_order(row['order_id'])
                #         current_order = orders_df[orders_df['order_id']==row['entry_order_id']].iloc[-1]
                #         update_insert_order_status(row['tradingsymbol'],current_order,status="CANCELLED")
                # update_track_table(row['order_id'],"CLOSED")
            # elif 'Entry Completed' in row['status']: 
            # elif 'CLOSED' in row['status']:
                o_df = orders_df[orders_df['order_id']==row['entry_order_id']]
                print("hello",o_df)
                # ltp_db = get_complete_db(row['tradingsymbol'],type='tick',return_df=True)  # to get recent ltp
                ltp_db = get_complete_db(row['tradingsymbol'],type='data',return_df=True)  # to get recent ltp
                print("hey", ltp_db)
                if not o_df.empty:
                    quantity = row['quantity']
                    print("quantity",quantity)
                    try:
                        ltp_symbol_min = round_to_nearest(ltp_db['close'].iloc[-1],nearest=0.05)
                        print("ltp_symbol_min",ltp_symbol_min)
                    except Exception as e:
                        logger.debug(f"check the {e}")
                        ltp_symbol_min = 0.0
                        
                    price = ltp_symbol_min
                    print("price",price)
                    token = row['token']
                    print("token",token)
                    # if config_data['is_emulated']:
                    print("emulation",emulation)
                    if emulation:
                        if row['status']=='OPEN':
                            print("hi hi")
                            print("tradingsymbol",tradingsymbol)
                            print("token",token)
                            
                            auto_order, _ = buy_instrument(
                                    api_obj=api_obj,
                                    kite_inst=[tradingsymbol, token],
                                    data_inst=tradingsymbol,
                                    signal_name="Auto Square Off",
                                    status="CLOSED",
                                    order_type="MKT",
                                    quantity=quantity,
                                    price=ltp_symbol_min,
                                    t1=0,
                                    sl=0,
                                    exchange=exchange,
                                    emul=emulation
                                )
                            print("auto order",auto_order)
                            # auto_order, ts = sell_instrument(api_obj, [tradingsymbol, token], row['tradingsymbol'],signal_name="Auto Square Off",price=ltp_symbol_min,quantity=quantity,position='long',exchange=exchange)
                        # else:
                            # auto_order, ts = buy_instrument(api_obj, [tradingsymbol, token], row['equity'],signal_name="Auto Square Off",price=ltp_symbol_min,quantity=quantity,position='short',exchange=exchange)
                        current_order = orders_df[orders_df['order_id']==row['exit_order_id']].iloc[-1]
                        print("current order",current_order)
                        # print("current order ----------",current_order)
                        logger.info("current order ----------",current_order)
                        
                        # quit()
                        update_insert_order_status(row['tradingsymbol'],current_order,price,status="CANCELLED")
                        # trading symbol table updates
                        # current_order = orders_df[orders_df['order_id']==row['exit_order_id']].iloc[-1]
                        # update_insert_order_status(row['tradingsymbol'],current_order,status="CANCELLED")
                        exit_color = ltp_db['color'].iloc[-1]
                        exit_color = exit_color.upper()
                        update_track_table(index, row['entry_order_id'],exit_time = auto_order['order_timestamp'],status="CLOSED",exit_order_id=auto_order['order_id'],exit_color=exit_color,exit_price=ltp_symbol_min)
                        # holdings table updates
                    # real time -> cancel limit order, place market order
                    elif not emulation:
                        api_obj.cancel_order(row['exit_order_id'])
                        current_order = orders_df[orders_df['order_id']==row['exit_order_id']].iloc[-1]
                        update_insert_order_status(row['tradingsymbol'],current_order,current_order['price'],status="CANCELLED")
                        ltp_symbol_min = round_to_nearest(ltp_db['close'].iloc[-1],nearest=0.05)
                        price = ltp_symbol_min
                        orders_df2, _ = buy_instrument(
                            api_obj=api_obj,
                            kite_inst=[row['tradingsymbol'], row["token"]],
                            data_inst=row["tradingsymbol"],
                            signal_name="auto_square_off",
                            order_type="MKT",
                            quantity=quantity,
                            price=0,
                            t1=0, #target
                            emul=emulation,
                            sl=0,
                            exchange=exchange
                        )
                        
                        
                        # current_order = orders_df[orders_df2['order_id']==row['exit_order_id']].iloc[-1]
                        update_insert_order_status(row['tradingsymbol'],current_order,price,status="COMPLETED")
                        update_track_table(index, entry_order_id=row['order_id'],exit_time=orders_df2['order_timestamp'],status="auto_square_off",exit_order_id=orders_df2['order_id'],exit_price=ltp_symbol_min)
                    
            time.sleep(0.5)
    except Exception as e:
        logger.exception(e)
        time.sleep(5)
        
# when trading time completed, if any open orders, if real time modify the order, save it
# table: orders_df -> tradingsymbol_order, row -> holdings | update_insert_order_status -> to update in tradingsymbol_order
# trade time completed
# if open orders
# emulation => cancel
# real-time => modify
# limit order to modify
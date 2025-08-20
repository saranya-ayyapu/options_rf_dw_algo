from rf_app.algo_models import *
from modules.buy_sell_instrument import buy_instrument, sell_instrument
from candledata import *
from rf_app.utils import *
from loguru import logger
import time
from datetime import datetime
from modules.square_off_short import *

import warnings
warnings.filterwarnings("ignore")

api, _ = get_broker_api_obj(broker="flattrade",emuln=False)

def get_latest_candle(instrument: str):
  model = create_dynamic_single_data_model(f"{instrument}_data")
  row = model.select().order_by(model.date.desc()).limit(1).dicts()
  row = list(row)
  return row[0] if row else None # results recent candle data in dict
  
# k = get_all_algo_symbols_df()
# tradingsymbol = k['tradingsymbol'][0]
# print(get_latest_candle(tradingsymbol))

def check_rf_in_range(row: dict):
  rf = row.get("range_filter")
  low = row.get("low")
  high = row.get("high")
  if rf is None or low is None or high is None:
    return False
  try:
    return float(low) <= float(rf) <= float(high)
  except Exception:
    return False
    
def check_pattern(idx_color: str, ce_color: str, pe_color: str):
  if (idx_color, ce_color, pe_color) == ("blue", "blue", "purple"):
    return "PE SELL"
  if (idx_color, ce_color, pe_color) == ("purple", "purple", "blue"):
    return "CE SELL"
  return None

def get_ce_pe_symbols_tokens():
    symbols = get_all_algo_symbols_df()

    ce_symbol, ce_token, pe_symbol, pe_token = None, None, None, None

    for _, row in symbols.iterrows():
        tradingsymbol = row["tradingsymbol"]
        token = row["token"]

        if "C" in tradingsymbol:  # CE option
            ce_symbol = tradingsymbol
            ce_token = token
        elif "P" in tradingsymbol:  # PE option
            pe_symbol = tradingsymbol
            pe_token = token

    return ce_symbol, ce_token, pe_symbol, pe_token


def run_strategy(index_symbol: str):
  logger.info(f"Entering main loop")
  ce_symbol, ce_token, pe_symbol, pe_token = get_ce_pe_symbols_tokens()
  config = get_current_config()
  
  initial_order_status = config.initial_order_status # default has set to false
  
  idx = get_latest_candle(index_symbol)
  ce  = get_latest_candle(ce_symbol)
  pe  = get_latest_candle(pe_symbol)

  lot_size = config.lot_size
  
  index = config.index

  emulation = config.emulation # true = paper trade, false = real trade
  
  end_time = config.end_time
  
  # Need all three
  if not (idx and ce and pe):
      logger.info("Missing latest candles; skipping.")
      return

  # Ensure same timestamp (use exact or tolerate a few seconds if your DB writes differ)
  t_idx, t_ce, t_pe = idx["date"], ce["date"], pe["date"]
  
  if not (t_idx == t_ce == t_pe):
      logger.info(f"Timestamps not aligned: idx={t_idx}, ce={t_ce}, pe={t_pe}")
      return

  # # Avoid duplicate actions on same candle
  # if position_state["last_candle_time"] == t_idx:
  #     return
  # position_state["last_candle_time"] = t_idx
  
  logger.info(f'{initial_order_status = }')
  
  if not initial_order_status:

    # Colors
    idx_color, ce_color, pe_color = idx["color"], ce["color"], pe["color"]
    

    # RF in range (check if any one of the index, strikes rf value are in high-low range)
    rf_check = check_rf_in_range(idx) or check_rf_in_range(ce) or check_rf_in_range(pe)
    logger.info(f"{rf_check = }")

    
    if rf_check:
      signal = check_pattern(idx_color, ce_color, pe_color)
      logger.info(f"{signal = }")
      if signal == "CE SELL":
        quantity = get_quantity(ce_symbol,lot_size)
        orders_df, trade_sym = sell_instrument(api_obj = api,
                                               kite_inst = [ce_symbol, ce_token],
                                               data_inst = ce_symbol,
                                               signal_name = "initial ce sell",
                                               order_type = "MKT",
                                               quantity = quantity,
                                               price = ce['close'],
                                               emul=emulation,
                                               exchange="NFO",
                                               status="COMPLETE"
                                               )
        
        entry_order_id = orders_df['order_id']
        entry_time = orders_df['order_timestamp']
        entry_price = orders_df['price']
        tradingsymbol = orders_df['tradingsymbol']
        remark = f"CE SELL entry placed {rf_check=} and {idx_color=}, {ce_color=}, {pe_color=}"
        insert_holding(entry_order_id, entry_price,entry_time, tradingsymbol,ce_token,option_type="CE",entry_color="PURPLE",remark=remark,quantity=quantity,status="OPEN")
        logger.info(f"initial entry sell MARKET order placed for ce {ce_symbol=} | {ce_token =} at {ce['close']=} | {quantity=} | {rf_check=} and {idx_color=}, {ce_color=}, {pe_color=}")
        
        if emulation:
          orders_df, trade_sym = buy_instrument(api_obj = api,
                                      kite_inst = [tradingsymbol, ce_token],
                                      data_inst = tradingsymbol,
                                      signal_name = f"open ce buy {tradingsymbol}",
                                      order_type = "MKT",
                                      quantity = quantity,
                                      status="OPEN",
                                      price = 0,
                                      emul=emulation,
                                      t1=0,
                                      sl=0,
                                      exchange="NFO"
                                  )
          
          update_holding_exit(entry_order_id=entry_order_id,
                              exit_order_id=orders_df['order_id'],
                              exit_time = orders_df['order_timestamp'],
                              exit_price=orders_df['price'],
                              exit_color="",
                              status="OPEN")
          if orders_df:      
            update_initial_order_status(True)
        
      elif signal == 'PE SELL':
        quantity = get_quantity(pe_symbol,lot_size)
        orders_df, trade_sym = sell_instrument(api_obj = api,
                                               kite_inst = [pe_symbol, pe_token],
                                               data_inst = pe_symbol,
                                               signal_name = "initial pe sell",
                                               order_type = "MKT",
                                               quantity = quantity,
                                               price = pe['close'],
                                               emul=emulation,
                                               exchange="NFO",
                                               status="COMPLETE"
                                               )
        
        entry_order_id = orders_df['order_id']
        entry_time = orders_df['order_timestamp']
        entry_price = orders_df['price']
        tradingsymbol = orders_df['tradingsymbol']
        remark = f"PE SELL entry placed {rf_check=} and {idx_color=}, {ce_color=}, {pe_color=}"
        insert_holding(entry_order_id,entry_price, entry_time, tradingsymbol,pe_token,option_type="PE",entry_color="PURPLE",remark=remark,quantity=quantity,status="OPEN")
        logger.info(f"initial entry sell MARKET order placed for pe {pe_symbol=} | {pe_token =} at {pe['close']=} | {quantity=} | {rf_check=} and {idx_color=}, {ce_color=}, {pe_color=}")
        
        if emulation:
          orders_df, trade_sym = buy_instrument(api_obj = api,
                                      kite_inst = [tradingsymbol, pe_token],
                                      data_inst = tradingsymbol,
                                      signal_name = f"open pe buy {tradingsymbol}",
                                      order_type = "MKT",
                                      quantity = quantity,
                                      status="OPEN",
                                      price = 0,
                                      emul=emulation,
                                      t1=0,
                                      sl=0,
                                      exchange="NFO"
                                  )
          
          update_holding_exit(entry_order_id=entry_order_id,
                              exit_order_id=orders_df['order_id'],
                              exit_time = orders_df['order_timestamp'],
                              exit_price=orders_df['price'],
                              exit_color="",
                              status="OPEN")
          if orders_df:      
            update_initial_order_status(True)
          
  logger.info(f"Entering main tracking loop until end time: {end_time}")
  if datetime.now().time() <= end_time:
    # closed_orders = list(Holdings.select().where((Holdings.status == "CLOSED") & ....))
    # once we close a order we have to start checking rf in range and color pattern match in holdings we store it as re-entry(order entry id) if same tradingsymbol
    
    # closed_orders = list(
    #     Holdings.select().where((Holdings.status == "CLOSED"))
    # )
  
    
    # if not closed_orders:
    #     return

    # latest_closed = closed_orders[-1]  # most recent closed trade
    latest_closed = (Holdings
                 .select()
                 .where(Holdings.status == "CLOSED")
                 .order_by(Holdings.exit_time.desc())
                 .first())

    if latest_closed:    
      entry_order_id = latest_closed.entry_order_id    
      
      existing_reentry = (Holdings
        .select()
        .where(
            (Holdings.status == "OPEN")
          ).first()
        )

      if existing_reentry:
        logger.info(f"Re-entry already active for {existing_reentry.tradingsymbol}, skipping.")
        # return

      else:
      
        # logger.info(f"Checking re-entry after closed order {latest_closed.tradingsymbol}")

        # Colors
        idx_color, ce_color, pe_color = idx["color"], ce["color"], pe["color"]

        # RF in range?
        # rf_check = check_rf_in_range(idx) or check_rf_in_range(ce) or check_rf_in_range(pe)
        # logger.info(f"{rf_check =}")
        # if not rf_check:
            # return

        # Pattern check
        signal = check_pattern(idx_color, ce_color, pe_color)
        logger.info(f"{signal =}")
        if not signal:
            return
        
        # ✅ Now trigger re-entry
        if signal == "CE SELL":
          quantity = get_quantity(ce_symbol, lot_size)
          orders_df, trade_sym = sell_instrument(
              api_obj=api,
              kite_inst=[ce_symbol, ce_token],
              data_inst=ce_symbol,
              signal_name="re-entry ce sell",
              order_type="MKT",
              quantity=quantity,
              price=ce['close'],
              emul=emulation,
              exchange="NFO",
              status="COMPLETE"
          )
          
          remark = f"Re-entry CE sell placed {idx_color=}, {ce_color=}, {pe_color=}"
          insert_holding(
              entry_order_id=orders_df['order_id'],
              entry_time=orders_df['order_timestamp'],
              entry_price=orders_df['price'],
              tradingsymbol=orders_df['tradingsymbol'],
              token=ce_token,
              option_type="CE",
              entry_color=ce['color'],
              remark=remark,
              quantity=quantity,
              status="OPEN"
          )
          
          re_entry_order_id = orders_df['order_id']
          update_holdings_reentry_order_id(entry_order_id, re_entry_order_id,remark)
          
          logger.info(f"Re-entry sell MARKET order placed for ce {ce_symbol=} | {ce_token =} at {ce['close']=} | {quantity=} | {idx_color=}, {ce_color=}, {pe_color=}")
          
          if emulation:
            orders_df, trade_sym = buy_instrument(api_obj = api,
                                        kite_inst = [ce_symbol, ce_token],
                                        data_inst = ce_symbol,
                                        signal_name = f"re-entry open ce buy {ce_symbol}",
                                        order_type = "MKT",
                                        quantity = quantity,
                                        status="OPEN",
                                        price = 0,
                                        emul=emulation,
                                        t1=0,
                                        sl=0,
                                        exchange="NFO"
                                    )
            
            update_holding_exit(entry_order_id=re_entry_order_id,
                                exit_order_id=orders_df['order_id'],
                                exit_time = orders_df['order_timestamp'],
                                exit_price=orders_df['price'],
                                exit_color="",
                                status="OPEN")
            


            logger.info(f"Re-entry BUY MARKET order placed for ce {ce_symbol=} | status = OPEN | {ce_token =} at {ce['close']=} | {quantity=} | {idx_color=}, {ce_color=}, {pe_color=}")
                          
                          
          
        elif signal == "PE SELL":
            quantity = get_quantity(pe_symbol, lot_size)
            orders_df, trade_sym = sell_instrument(
                api_obj=api,
                kite_inst=[pe_symbol, pe_token],
                data_inst=pe_symbol,
                signal_name="re-entry pe sell",
                order_type="MKT",
                quantity=quantity,
                price=pe['close'],
                emul=emulation,
                exchange="NFO",
                status="COMPLETE"
            )
            
            remark = f"Re-entry PE sell placed {idx_color=}, {ce_color=}, {pe_color=}"
            
            insert_holding(
                entry_order_id=orders_df['order_id'],
                entry_time=orders_df['order_timestamp'],
                entry_price=orders_df['price'],
                tradingsymbol=orders_df['tradingsymbol'],
                token=pe_token,
                option_type="PE",
                entry_color=pe['color'],
                remark=remark,
                quantity=quantity,
                status="OPEN"
            )

            re_entry_order_id = orders_df['order_id']
            update_holdings_reentry_order_id(entry_order_id, re_entry_order_id,remark)
            
            logger.info(f"Re-entry sell MARKET order placed for pe {pe_symbol=} | {pe_token =} at {pe['close']=} | {quantity=} | {idx_color=}, {ce_color=}, {pe_color=}")
            
            if emulation:
              orders_df, trade_sym = buy_instrument(api_obj = api,
                                          kite_inst = [pe_symbol, pe_token],
                                          data_inst =pe_symbol,
                                          signal_name = f"re-entry open pe buy {pe_symbol}",
                                          order_type = "MKT",
                                          quantity = quantity,
                                          status="OPEN",
                                          price = 0,
                                          emul=emulation,
                                          t1=0,
                                          sl=0,
                                          exchange="NFO"
                                      )
              
              update_holding_exit(entry_order_id=re_entry_order_id,
                                  exit_order_id=orders_df['order_id'],
                                  exit_time = orders_df['order_timestamp'],
                                  exit_price=orders_df['price'],
                                  exit_color="",
                                  status="OPEN")
              

              logger.info(f"Re-entry BUY MARKET order placed for pe {pe_symbol=} | status = OPEN | {pe_token =} at {pe['close']=} | {quantity=} | {idx_color=}, {ce_color=}, {pe_color=}")
       
  # if open orders, track and color change buy to exit
  # if initial_order_status:
  logger.info("tracking open orders....")
  if datetime.now().time() <= end_time:
    open_orders = list(Holdings.select().where(
            Holdings.status == "OPEN"
            )
    )
    if not open_orders:
      return

    
    logger.info(f"{open_orders=}")
    
    for order in open_orders:
        logger.info(f"tracking open order {order.tradingsymbol =} | {order.entry_price =} | {order.entry_time =}")
        candle_data = get_latest_candle(order.tradingsymbol)
        
        if not candle_data:
          logger.info("no new candle data returned")
          continue
        
        logger.info(f"{candle_data['color']=}")
        
        logger.info(f"{order.entry_color =}")
        
        if candle_data['color'].upper() != order.entry_color.upper():
          logger.info(f"Color changed for {order.tradingsymbol}, exiting position...")
          quantity = order.quantity
          
          entry_order_id = order.entry_order_id
          
          update_order_status(order.tradingsymbol, order.exit_order_id, "COMPLETE")
          update_holding_exit(
                              entry_order_id=order.entry_order_id,
                              exit_order_id=order.exit_order_id,
                              exit_time = datetime.now(),
                              exit_color=candle_data['color'].upper(),
                              exit_price=candle_data['close'],
                              status="CLOSED")
          
          status="CLOSED"
          logger.info(f"{order.tradingsymbol=} BUY ORDER CLOSED {candle_data['color']=} | {status=} | {order.token =} at {candle_data['close']=} | {quantity=}")
          
                 
          
                   
              
    
    logger.info("Sleeping for 1 second before next tick...")
    time.sleep(1)
        
  if datetime.now().time() > end_time:
    
    config = get_current_config()
    is_emulated = config.emulation
    index = "NIFTY"
    exit_from_all_trades(index, is_emulated, signal_name="auto_square_off", init=True)

def run_all_instruments():
    symbols = get_all_algo_symbols_df()
    
    for _, row in symbols.iterrows():
        tradingsymbol = row["tradingsymbol"]
        exchange = row["exchange"]
        token = row["token"]

        try:
            result = fetch_data_with_rf_dw(tradingsymbol, exchange, token)
            get_index_past_data(index="NIFTY")
            # print(result)
        except Exception as e:
            import traceback
            print(f"❌ Error updating {tradingsymbol}: {e}")
            traceback.print_exc()


def run_task():
    run_date = None
    try:
        run_date_dict = store_run_date(purpose='read')['run_date']
        run_date = datetime.strptime(run_date_dict, "%Y-%m-%d").date()    
    except Exception as e:
        logger.error(f"Invalid date format in run_date_dict! : {e}")

    if run_date == None or run_date != datetime.now().date():
        logger.info("Date is not today!, Drop all table")
        drop_all_tables()
        store_run_date(purpose='write')
        
    get_index_past_data(index="NIFTY")
        
    validate_trading_start_time()
    
    atm_strikes = get_atm_strikes_and_past_data()
    
    while True:
        try:
          if atm_strikes:
            run_all_instruments()  # <---- this will fetch new candles for index, CE, PE
            
            run_strategy("NIFTY")
            
            time.sleep(2)         # wait for next minute
        except (KeyboardInterrupt, SystemExit):
            logger.error("Loop Interrupted : Exiting")
            break

if __name__ == "__main__":
    logger.add(get_log_filename(__file__))
    run_task()
from loguru import logger
from rf_app.utils import get_quantity,update_orders_df, config , get_ltp


def round_to_nearest(num, nearest = 0.05):
    return round(round(num / nearest) * nearest, 2)


def buy_instrument(api_obj, kite_inst,  data_inst, signal_name, order_type="MARKET", quantity=0, status="COMPLETE", position="short",price=0,trigger_price=None,sl=0,t1=0,emul=False,exchange='NFO'):
    config_data = config.read()
    trading_broker = config_data["trading_broker"]
    trading_symbol = kite_inst[0]
    trading_token = kite_inst[1]
    logger.info("Placing buy order for {} ({})".format(trading_symbol, trading_broker))
    if trading_symbol == "":
        return
    price_=price
    if order_type=="MARKET":
        price=0.0
        trigger_price = None
    order_id, is_ok = api_obj.place_order(trading_symbol, "BUY", order_type, quantity, exchange=exchange,price=price,trigger_price=trigger_price,emul=emul)
    if "hedging" in signal_name:
        return "" , ""
    emulation_context = {"transaction_type" : "BUY", "order_type" : order_type, "quantity":quantity, "status" : status , "trigger_price":trigger_price , "price":price_, "sl":sl, "t1":t1}
    orders_df = update_orders_df(api_obj, order_id, trigger_price, data_inst, emulation_context=emulation_context, remark=signal_name, position=position, instrument=trading_symbol,emul=emul)
    logger.debug("Buy order placed successfully.")
    return orders_df, trading_symbol


def sell_instrument(api_obj, kite_inst,  data_inst, signal_name, order_type="MARKET", quantity=0, status="COMPLETE", position="short",price=0,trigger_price=None,sl=0,t1=0,emul=False,exchange='NFO'):
    config_data = config.read()
    trading_broker = config_data["trading_broker"]

    trading_symbol = kite_inst[0]
    trading_token = kite_inst[1]
    logger.info("Placing sell order for {} ({})".format(trading_symbol, trading_broker))
    price_ = price
    if order_type=="MARKET":
        price=0.0
        trigger_price = None
    order_id, is_ok = api_obj.place_order(trading_symbol, "SELL", order_type, quantity, exchange=exchange,price=price,trigger_price=trigger_price,emul=emul)
    emulation_context = {"transaction_type" : "SELL", "order_type" : order_type, "quantity":quantity, "status" : status , "trigger_price":trigger_price , "price":price_, "sl":sl, "t1":t1}
    orders_df = update_orders_df(api_obj, order_id, trigger_price, data_inst, emulation_context=emulation_context, remark=signal_name, position=position, instrument=trading_symbol,emul=emul)
    logger.debug("Sell order placed successfully.")
    return orders_df, trading_symbol

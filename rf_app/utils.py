import json,os,pyotp,requests,time
from datetime import datetime , date , timedelta
import math
from urllib.parse import urlparse, parse_qs
from loguru import logger

from lib.config_json import ConfigJSON  
from utilities.constants import  DEFAULT_CONFIG, LOT_SIZE_DICT
from .algo_models import *

# from brokers.shoonya.api import ShoonyaApiPy
# from brokers.zerodha.api import KiteApi
from flattrade.api import FlatTradeApiPy , get_past_candle_for_instrument as get_past_candle_for_instrument_flattrade
# from brokers.shoonya.api import get_past_candle_for_instrument as get_past_candle_for_instrument_shoonya
# from brokers.zerodha.api import get_past_candle_for_instrument as get_past_candle_for_instrument_zerodha

# import exchange_calendars as xcals
# from kiteconnect import KiteConnect
config = ConfigJSON(default_values=DEFAULT_CONFIG)

todays_date = date.today()
timestamp_format = "%Y-%m-%d %H:%M:%S"
log_directory_path = f"_data/rf_dw_algo/_logs/{todays_date}"

def get_log_filename(file):
    filename = os.path.basename(file)
    base, ext = os.path.splitext(filename)
    return os.path.join(log_directory_path, base+"_{time}.log")

def get_user_id():
    return "Ab1234"


def get_totp(hash):
    totp = pyotp.TOTP(hash)
    otp_code = totp.now()
    return otp_code


# def getAccessToken():
#     try:
#         creds = json.load(open(os.path.join("_data","cred_zerodha.json")))
#         user_id = creds["userid"]
#         password = creds["password"]
#         totp_key = creds["twoFAKey"]
#         api_key = creds["api_key"]
#         api_secret = creds["api_secret"]
#     except Exception as e:
#         print('Problem in credentials : ', e)
#         print('Please correct zerodhaCred.json and try again !!')
#         return "False"

#     data1 = {
#         "user_id":user_id,
#         "password":password
#     }

#     s = requests.Session()

#     r1 = s.post('https://kite.zerodha.com/api/login', data = data1)
#     assert r1.status_code == 200, f"Error in login:\n {r1.json()}"

#     data2 = {
#         "user_id":user_id,
#         "request_id":r1.json()["data"]["request_id"],
#         "twofa_value":get_totp(totp_key)
#     }
#     r2 = s.post('https://kite.zerodha.com/api/twofa', data = data2)
#     assert r2.status_code == 200, f"Error in login:\n {r2.json()}"

#     kite = KiteConnect(api_key=api_key)
#     login_url = kite.login_url()
#     r3 = s.get(login_url)

#     parsed_url = urlparse(r3.url)
#     request_token = parse_qs(parsed_url.query)['request_token'][0]
#     data = kite.generate_session(request_token, api_secret=api_secret)

#     return f"{data['api_key']}:{data['access_token']}"


def fetch_latest_token():
    response = requests.get("http://68.183.136.247/tokenAPI/zerodha/")

    if response.status_code == 200:
        return response.json()["enc_token"]
    else:
        print(response.json()["message"])
         


# def generateToken():
#     try:
#         api_cred = json.load(open(os.path.join("_data","cred_zerodha.json")))

#         user_id = api_cred["userid"]
#         password = api_cred["password"]
#         totp_key = api_cred["twoFAKey"]
#     except Exception as e:
#         print('Problem in credentials : ', e)
#         print('Please correct zerodhaCred.json and try again !!')    
#         return "False"
#     if user_id == "":
#         return "False"
#     if api_cred.get("api_key") and api_cred.get("api_secret"):
#         return getAccessToken()

#     data1 = {
#         "user_id":user_id,
#         "password":password
#     }
#     r1 = requests.post('https://kite.zerodha.com/api/login', data = data1)
#     assert r1.status_code == 200, f"Error in login:\n {r1.json()}"

#     data2 = {
#         "user_id":user_id,
#         "request_id":r1.json()["data"]["request_id"],
#         "twofa_value":get_totp(totp_key)
#     }
#     r2 = requests.post('https://kite.zerodha.com/api/twofa', data = data2)
#     assert r2.status_code == 200, f"Error in login:\n {r2.json()}"

#     return r2.cookies["enctoken"]


# def get_enc_token(generate_token=True):
#     try:
#         tokenFile = open('_data/token_zerodha.json')
#         tokens = json.load(tokenFile)
#         enc_token = tokens["enc_token"]
#         if not generate_token:
#             return enc_token
#     except Exception as e:
#         print('Problem in token_zerodha.json : ', e)
#         print('Generating new token ................... \n\n')
#         new_token = generateToken()
#         if new_token == "False" or ":" not in new_token:
#             return "False"
#         data = {
#             'generated_at': str(datetime.now()),
#             'enc_token':new_token
#         }

#         data = json.dumps(data, indent=2)
#         with open('_data/token_zerodha.json', 'w') as file:
#             file.write(data)
#         return new_token
    

    # if(KiteApi(enc_token).profile()):
    #     return enc_token
    # else:
    #     print('Token expired, Generating new token.............')
    #     new_token = generateToken()
    #     if new_token == "False" or ":" not in new_token:
    #         return "False"
    #     data = {
    #         'generated_at': str(datetime.now()),
    #         'enc_token':new_token
    #     }

    #     data = json.dumps(data, indent=2)
    #     with open('_data/token_zerodha.json', 'w') as file:
    #         file.write(data)
    #     return new_token
    
def get_broker_api_obj(broker = None ,emuln = None ):
    error_msg = ""
    config_data = get_current_config()
    # config_data = config_data_df.iloc[0].to_dict()
    emln = config_data.emulation
    trading_broker = config_data.trading_broker
    # if broker is None:
    #     broker=config_data["trading_broker"]
    # if emuln is None:
    #     emuln=config_data["paper_trade"]
    broker_lw = trading_broker.lower()    
    broker_lw = "flattrade"
    reentry = 0
    while reentry <5 :
        try:
            # if broker_lw == "zerodha":
            #     api_obj = KiteApi(get_enc_token(), emulation=emuln)
            # elif broker_lw == "shoonya":
            #     api_obj = ShoonyaApiPy(emulation=emuln)
            # elif broker_lw == "flattrade":
            if broker_lw == "flattrade":
                api_obj = FlatTradeApiPy(emulation=emuln)
            else:
                api_obj = None
                error_msg = f"Invalid trading broker : "
            # elif trading_broker_lw == "5paisa":
            #     api_obj = paisa5api(emulation=emulation)
            break
        except Exception as e:
            api_obj = None
            error_msg = f"Error : {trading_broker} api : {str(e)}"
            logger.error(f"Error in {trading_broker} get_broker_api_obj {e}, retrying..{reentry} ")
            reentry +=1
    return api_obj, error_msg

def get_exchange_dict_token(data_broker):
    
    if data_broker.lower() == "zerodha":
        exchange_dict_tokens = {
            "BANKNIFTY":260105,
            "NIFTY":256265,
            "FINNIFTY":257801,
            "MIDCPNIFTY":288009,
            "SENSEX":265
        }
    elif data_broker.lower() == "shoonya" or data_broker.lower() == "flattrade" :
        exchange_dict_tokens = {
            "BANKNIFTY":26009,
            "NIFTY":26000,
            "FINNIFTY":26037,
            "MIDCPNIFTY":26074,
            "SENSEX":1
        }

    return exchange_dict_tokens

def get_ltp(token_or_symbol, broker=None ):
    if broker is None:
        broker = config.read()["trading_broker"]
    broker_lw = broker.lower()
    api_obj, error_msg = get_broker_api_obj(broker=broker_lw, emuln=False)

    try:
        token = int(token_or_symbol)
        is_token = True
    except Exception as e:
        symbol = token_or_symbol
        exchange = "BFO" if "SENSEX" in symbol else "NFO"
        is_token = False
    
    if broker_lw == "zerodha":
        token = token if is_token else f"{exchange}:{symbol}"
        res = api_obj.ltp(token)
        ltp = res[str(token)]["last_price"]
    elif broker_lw == "shoonya" or broker_lw == "flattrade":
        args = [token] if is_token else [symbol, exchange]
        res, is_ok = api_obj.ltp(*args)
        ltp = res["last_price"]
    else:
        ltp = 0
    return ltp

global hedge_bool
hedge_bool = False 
def hedge_status():
    return hedge_bool

def adjust_hedge(bl):
    global hedge_bool
    hedge_bool = bl


def write_json_file_with_retry(filename, data, max_attempts=5, delay_seconds=1):
    attempts = 0
    while attempts < max_attempts:
        try:
            with open(filename, 'w') as file:
                json.dump(data, file, indent=2)
            return
        except Exception as e:
            print(f"Error writing to file: {e}")
            attempts += 1
            if attempts < max_attempts:
                print(f"Retrying in {delay_seconds} seconds...")
                time.sleep(delay_seconds)

def read_json_file_with_retry(filename, max_attempts=10, delay_seconds=1):
    attempts = 0
    while attempts < max_attempts:
        try:
            with open(filename, 'r') as file:
                signal_data = json.load(file)
            return signal_data
        except Exception as e:
            logger.info(f"Error reading file  {filename}: {e}")
            attempts += 1
            if attempts < max_attempts:
                logger.error(f"Retrying in {delay_seconds} seconds...")
                time.sleep(delay_seconds)
    return {}

def get_quantity(ticker, lot_size, hedging = False):
    # config_data = config.read()
    # lot_multiplier = config_data["lot_size"]
    # lot_multiplier_hedging = config_data["lot_size_hedg"]
    lot_multiplier = lot_size
    for i in LOT_SIZE_DICT:
        if ticker.startswith(i):
            # if hedging:
                # return LOT_SIZE_DICT[i] * lot_multiplier_hedging
            return LOT_SIZE_DICT[i] * lot_multiplier
        


def update_last_order_status(api_obj, data_inst, emulation_context={}, position="short",remark="",emul=False):
    logger.info("Running update_last_order_status")
    orders_df = get_complete_db(data_inst , type="order", return_df=True)
    last_order = orders_df.iloc[-1].copy()
    order_details, is_ok = api_obj.get_order_details(last_order["order_id"], emulation_context=emulation_context,emul=emul)

    # order book update 1
    keys_to_be_update = ["exchange_timestamp", "price", "status"]
    values_to_be_update = [order_details["exchange_timestamp"], order_details["price"] or last_order["rt_price"], order_details["status"]]
    last_order[keys_to_be_update] = list(values_to_be_update)
    # order book update 2
    if emulation_context.get("order_type"):
        last_order["order_type"] = emulation_context["order_type"]
    if order_details.get("trigger_price"):
        last_order["trigger_price"] = order_details["trigger_price"]
    # qnty , avg_price = calculating_holding_trade_average_price(orders_df[:-1])
    # pnl calculation
    update_last_order_db(data_inst,last_order["id"],last_order)
    return last_order


def update_orders_df(api_obj, order_id, renko_triggered_price_close, data_inst, emulation_context={}, remark="", position="short" , instrument=None,emul=False):
    print("fetching order details")
    order_details, is_ok = api_obj.get_order_details(order_id, emulation_context=emulation_context,emul=emul)
    # recursive function for updating orders sheet again, if we are not getting response from kite api.
    if not is_ok:
        time.sleep(1)
        logger.error("Not getting orders details from kite API, order_details is empty")
        return update_orders_df(api_obj, order_id, renko_triggered_price_close, data_inst, instrument=instrument,emul=emul)
    order_details["price"] = order_details["price"]
    order_details["pnl"] = 0
    order_details["sl"] = 0
    order_details["t1"] = 0
    order_details["t2"] = 0
    order_details["t3"] = 0
    order_details["remark"] = remark
    if len(emulation_context)!=0:
        order_details["sl"] = emulation_context['sl']
        order_details["t1"] = emulation_context['t1']
    

    if remark == "Exited":
        last_order = get_db(data_inst , "order")
        if order_details["transaction_type"] == "BUY":
            # last price - current price
            order_details["pnl"] = last_order[9] - renko_triggered_price_close
        else:
            order_details["pnl"] =  renko_triggered_price_close - last_order[9]
            
    data_to_keep = [
        "order_id",
        "order_timestamp",
        "exchange_timestamp",
        "tradingsymbol",
        "order_type",
        "transaction_type",
        "quantity",
        "sl",
        "price",
        "trigger_price",
        "t1",
        "pnl",
        "status",
        "remark",
    ]

    order_details = {k:order_details[k] for k in data_to_keep}
    config_data = config.read()
    if config_data["trading_broker"] == "zerodha" and not config_data["emulation"]:
        order_details["order_timestamp"] = datetime.strptime(order_details["order_timestamp"] , "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S")
    else:
        order_details["order_timestamp"] = order_details["order_timestamp"].strftime("%Y-%m-%d %H:%M:%S")
    order_details["tradingsymbol"] = instrument
    insert_order_data(data_inst, order_details)
    last_order = order_details
    # last_order = update_last_order_status(api_obj, data_inst, emulation_context=emulation_context, position=position,remark=remark)
    logger.debug("Order Book After Update : ", (last_order))
    return last_order

def round_to_nearest(num, nearest = 0.05):
    return round(round(num / nearest) * nearest, 2)

def adjust_to_nearest(num, nearest=0.05, mode='round'):
    """
    Adjust a number to the nearest multiple of 'nearest' using the specified mode.
    
    Parameters:
        num (float): The number to adjust.
        nearest (float): The nearest multiple to adjust to.
        mode (str): One of 'round', 'ceil', or 'floor'.
        
    Returns:
        float: Adjusted number.
    """
    if nearest == 0:
        print("Parameter 'nearest' must not be zero.")
        return round(num, 2)
        
    if mode == 'round':
        adjusted = round(num / nearest) * nearest
    elif mode == 'ceil':
        adjusted = math.ceil(num / nearest) * nearest
    elif mode == 'floor':
        adjusted = math.floor(num / nearest) * nearest
    else:
        print("Mode must be one of 'round', 'ceil', or 'floor'.")
        adjusted = num
    
    return round(adjusted, 2)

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

def store_run_date(json_file="_data/run_data.json",purpose='read'):
    if purpose=='write':
        today_date = date.today().isoformat()
        data = {"run_date": today_date}
        write_json_file_with_retry(json_file,data)
        print(f"Updated existing file with new run_date: {today_date}")
        return {}
    else:
        run_date_dict = read_json_file_with_retry(json_file)
        return run_date_dict

def validate_trading_start_time():
    trading_start_time = "09:27:35"
    trading_start_time = datetime.strptime(trading_start_time, "%H:%M:%S").time()
    curr_time = datetime.now()
    trading_start_datetime = datetime.combine(date.today(), trading_start_time)

    while curr_time < trading_start_datetime:
        time_difference =  trading_start_datetime - curr_time
        minutes, seconds = divmod(time_difference.seconds, 60) 
        logger.info(f"Script will auto start in {minutes} minutes and {seconds} seconds")
        time.sleep(1)
        curr_time = datetime.now()
inst_json = {} 
trade_insts = {}
rules_insts = {}

def get_insts_json(init=False):
    global inst_json
    if not os.path.exists("_data/rf_dw_algo/insts.json") or init:
        data = {"last_date":""}
        with open("_data/rf_dw_algo/insts.json", "w") as f:
            json.dump(data, f, indent=4)
    global inst_json
    data = json.load(open("_data/rf_dw_algo/insts.json"))
    inst_json = data
    return data

def get_trade_insts_info_json(init=False):
    if not os.path.exists("_data/rf_dw_algo/trade_insts_info.json") or init:
        data = {"holdings":[]}
        with open("_data/rf_dw_algo/trade_insts_info.json", "w") as f:
            json.dump(data, f, indent=4)
    global trade_insts
    data = json.load(open("_data/rf_dw_algo/trade_insts_info.json"))
    trade_insts = data
    return data

def get_rules_json(init=False):
    if not os.path.exists("_data/rf_dw_algo/rules.json") or init:
        data = {}
        with open("_data/rf_dw_algo/rules.json", "w") as f:
            json.dump(data, f, indent=4)
    global rules_insts
    data = json.load(open("_data/rf_dw_algo/rules.json"))
    rules_insts = data
    return data

def get_displayed_insts():
    # inst_json = read_json_file_with_retry("_data/rf_dw_algo/insts.json")
    global inst_json
    if inst_json == {}:
        inst_json = get_insts_json()
#     displayed_instruments = {
#     values[0]: values[1] for values in inst_json["displayed_insts"].values()
# }   
    displayed_instruments = {}
    for values in inst_json["displayed_insts"].values():
        if isinstance(values ,dict):
            for val in values.values():
                if "_" in val[0]:
                    inst1 , inst2 = val[0].split("_")
                    token1 , token2 = val[1].split("_")
                    displayed_instruments[inst1] = token1
                    displayed_instruments[inst2] = token2
                else:
                    displayed_instruments[val[0]] = val[1]
            continue
        if "_" in values[0]:
            inst1 , inst2 = values[0].split("_")
            token1 , token2 = values[1].split("_")
            displayed_instruments[inst1] = token1
            displayed_instruments[inst2] = token2
        else:
            displayed_instruments[values[0]] = values[1]
    # returning first param for tick data having symbol:token format 
    # second param complete inst_json for updating inst after selling or buying 
    # Third param for displaying values in ui based on symbols 
    return displayed_instruments , inst_json , inst_json["displayed_insts"]

def save_diaplayed_insts(data):
    global inst_json
    inst_json = data
    write_json_file_with_retry("_data/rf_dw_algo/insts.json" , data)

def save_rules_insts(data):
    global rules_insts
    rules_insts = data
    write_json_file_with_retry("_data/rf_dw_algo/rules.json" , data)

def get_rules_insts():
    # inst_json = read_json_file_with_retry("_data/rf_dw_algo/insts.json")
    global rules_insts
    if rules_insts == {}:
        rules_insts = get_rules_json()
    return rules_insts

def get_trade_info_insts():
    # inst_json = read_json_file_with_retry("_data/rf_dw_algo/insts.json")
    global trade_insts
    if trade_insts == {}:
        trade_insts = get_trade_insts_info_json()
    return trade_insts

def save_trade_insts_info(data):
    global trade_insts
    trade_insts = data
    write_json_file_with_retry("_data/rf_dw_algo/trade_insts_info.json" , data)

def insert_combined_order(results , inst_name , qnty , trans_type , remarks = "nnan"):
    cur_time = datetime.now().replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
    order_details = {
        "order_id":"0000007",
        "order_timestamp":cur_time,
        "exchange_timestamp":cur_time,
        "tradingsymbol":inst_name,
        "order_type":"MARKET",
        "transaction_type":trans_type,
        "quantity":qnty,
        "sl":0,
        "price":results[0][0]+results[1][0],
        "t1":0,
        "pnl":0,
        "status":"COMPLETE",
        "remark":remarks,
    }

    insert_order_data(inst_name, order_details)

def get_last_order(inst):
    combined_order = get_complete_db(inst , type="order" , return_df=True)
    if len(combined_order)==0:
        return None
    return combined_order.iloc[-1]
    
def get_past_candle_for_instrument(api_obj, token, interval="minute", no_of_days=0,exchange='NFO'):
    data_broker_lw = config.read()["trading_broker"].lower()
    # if data_broker_lw == "zerodha":
    #     data = get_past_candle_for_instrument_zerodha(api_obj, token, interval=interval, no_of_days=no_of_days)
    # elif data_broker_lw == "shoonya":
    #     data = get_past_candle_for_instrument_shoonya(api_obj, token, interval=interval, no_of_days=no_of_days,exchange=exchange)
    # elif  data_broker_lw == "flattrade":
    if data_broker_lw == "flattrade":
        data = get_past_candle_for_instrument_flattrade(api_obj, token, interval=interval, no_of_days=no_of_days,exchange=exchange)
    else:
        data = []
    return data

global inst_df
def update_inst_df(df):
    global inst_df
    inst_df = df

def get_inst_token():
    global inst_df
    if inst_df == "":
        df = pd.read_csv("_data/rf_dw_algo/main_df.csv")
        inst_df = df
    return inst_df 

# def get_last_ltp():
#     ltp = get_db(eq_symbol , "tick")[-1]
#     return ltp


global adjust_strike_bool
adjust_strike_bool = False 
def adjust_strike_status():
    return adjust_strike_bool

def strike_adjusted(bl):
    global adjust_strike_bool
    adjust_strike_bool = bl
    logger.info("Adjusted Strike Completed")

def get_state_json(init=False):
    if not os.path.exists("_data/rf_dw_algo/state.json") or init:
        data = {"reentry":True , "sold":False , "bought":False , "last_date":""}
        write_json_file_with_retry("_data/rf_dw_algo/state.json",data)
    return json.load(open("_data/rf_dw_algo/state.json"))

saved_equity = {}
def get_saved_equity_details(init=False):
    if not os.path.exists("_data/rf_dw_algo/saved_equity.json") or init:
        data = {}
        write_json_file_with_retry("_data/rf_dw_algo/saved_equity.json",data)
    return json.load(open("_data/rf_dw_algo/saved_equity.json"))

def get_saved_equity():
    global saved_equity
    if saved_equity == {}:
        saved_equity = get_saved_equity_details()
    return saved_equity 

def save_equity_details(data):
    global saved_equity
    saved_equity = data
    write_json_file_with_retry("_data/rf_dw_algo/saved_equity.json" , data)

import re
def get_instruments_name_from_symbol(symbol):
    broker_lw = "flattrade"
    if broker_lw == "zerodha":
        res = re.match(r'([A-Z]+)(\d{2}).{3}(\d+)([A-Z]{2})', symbol)
    elif broker_lw == "shoonya" or broker_lw == "flattrade":
        res = re.match(r'([A-Z]+)(\d{2})([A-Z]{3})(\d{2})F', symbol)
    else:
        res = None
    if res:
        res = " ".join(res.groups())
    print(res , "ressss")
    return res

def check_new_day():
    todays_date = date.today()
    inst_json = get_state_json()
    if inst_json["last_date"] == "" or  datetime.fromisoformat(inst_json["last_date"]).date() != todays_date:
            # get_trade_insts_info_json(True)
            # inst_json = get_insts_json(init = True)
            inst_json = get_state_json(True)
            inst_json["last_date"] = str(todays_date)
            write_json_file_with_retry("_data/rf_dw_algo/state.json" , inst_json)
            get_saved_equity_details(True)
            file_path = "_data/rf_dw_algo/main_df.csv"
            main_df = pd.DataFrame()
            main_df.to_csv(file_path)
            # save_diaplayed_insts(inst_json)
            # write_json_file_with_retry("_data/rf_dw_algo/insts.json" , inst_json)
            return True 
    return False



def fetch_and_save_insts(equity,equity_option=False):
    try:
        broker = "flattrade"
        k_obj, error_msg = get_broker_api_obj(broker=broker, emuln=False)
        if equity_option:
            eq_dict = {
                'NIFTY': 'Nifty 50',
                "BANKNIFTY": 'Nifty Bank',
                "FINNIFTY": 'Nifty Fin Services',
                'MIDCPNIFTY': 'NIFTY MID SELECT'
            }
            if equity in eq_dict:
                equity = eq_dict[equity]
            main_df = pd.DataFrame(k_obj.instruments(exchange="NSE"))
            main_df = main_df[main_df['segment'].isin(['INDEX', 'EQ'])]
            file_path = "_data/rf_dw_algo/main_df_NSE.csv"
            main_df.to_csv(file_path, index=False)
            if main_df.empty:
                raise ValueError(f"No data found for equity: {equity}")
            main_df = main_df[main_df["name"] == equity].reset_index(drop=True)
            main_df = main_df.iloc[0].to_dict()
            symbol =  main_df['tradingsymbol']
            exchange_token = main_df["instrument_token"]
            tick_size = main_df["tick_size"]
            current_datetime = datetime.now()
            next_day_datetime = current_datetime + timedelta(days=1)
            expiry = next_day_datetime.replace(hour=0, minute=0, second=0, microsecond=0)
            lot_size = main_df['lot_size']
        else:
            main_df = pd.DataFrame(k_obj.instruments(exchange="NFO"))
            # Define the file path
            file_path = "_data/rf_dw_algo/main_df_NFO.csv"
            main_df.to_csv(file_path, index=False)
            print(equity)
            main_df = main_df[main_df['name'] == equity].reset_index(drop=True)
            if main_df.empty:
                raise ValueError(f"No data found for equity: {equity}")

            main_df = main_df.sort_values('expiry')
            main_df['expiry'] = main_df['expiry'].dt.date
            main_df = main_df[main_df['expiry']>=datetime.now().date()]
            main_df = main_df.iloc[0].to_dict()
            # Update instrument token
            exchange_token = main_df["instrument_token"]
            tick_size = main_df["tick_size"]
            symbol =  main_df['tradingsymbol']
            expiry = main_df['expiry']
            lot_size = main_df['lot_size']
        # update_inst_df(main_df)

        return exchange_token ,symbol, tick_size, expiry, lot_size
    except Exception as e:
        print(f"Error: {e}")
        return None , None, None, None, None
    

def valid_user_details():
    try:
        api_cred = json.load(open(os.path.join("_data","cred_flattrade.json")))
        user_id = api_cred["userid"]
        password = api_cred["password"]
        totp_key = api_cred["twoFAKey"]
        api_obj , err_msg = get_broker_api_obj()
        if api_obj and err_msg == "":
            return True, "Valid Creds"
        else:
            return False, "Invalid Creds"
    except Exception as e:
        logger.error(f"Error Cred: {e}")
        return False, e

def save_cred_json(data):
    data_file_path = os.path.join("_data", "cred_flattrade.json")
    data_directory = os.path.dirname(data_file_path)

    os.makedirs(data_directory, exist_ok=True)
    write_json_file_with_retry(data_file_path,data)

# def get_previous_nse_session_date(reference_date=None):
#     # calendar = xcals.get_calendar("XBSE")

#     # Use today's date if none provided
#     if reference_date is None:
#         reference_date = pd.Timestamp.today().normalize()
#     else:
#         reference_date = pd.to_datetime(reference_date).normalize()

#     # Ensure the timestamp is timezone-naive
#     reference_date = reference_date.tz_localize(None) if reference_date.tzinfo else reference_date

#     # Get previous session
#     # previous_session = calendar.previous_session(reference_date)

#     return previous_session.date()

def add_futures(symbol_,lot_multiplier=1, target_points=0, sl_points=25, trade_enable=False, reentry=True,equity_option_type='FUTURE'):
    """
    Add a new future instrument to the configuration.
    """
    try:
        if equity_option_type != 'FUTURE':
            equity_option = True
            exchange = 'NSE'
        else:
            equity_option = False
            exchange = 'NFO'
        token ,symbol, tick_size, expiry, lot_size = fetch_and_save_insts(symbol_,equity_option=equity_option)
        if token is None:
            logger.error("Token None")
            return False
        values = {
            'lot_multiplier': lot_multiplier,
            'target_points': target_points,
            'sl_points': sl_points,
            'trade_enable': trade_enable,
            'reentry': reentry,
            'token': token,
            'tick_size': tick_size,
            'symbol': symbol,
            'expiry':expiry,
            'lot_size': lot_size,
            'exchange': exchange
        }
        update_equity_config(symbol , **values)
        update_state_config(equity_changed=True)
        return True
    except Exception as e:
        logger.error(f"Error adding futures: {e}")
        return False

def add_default_futures():
    try:
        add_futures("BOSCHLTD", lot_multiplier=1, target_points=0, sl_points=25, trade_enable=False, reentry=True)
        add_futures("BANKNIFTY", lot_multiplier=1, target_points=0, sl_points=25, trade_enable=False, reentry=True)
        # add_futures("BAJAJ-AUTO", lot_multiplier=1, target_points=0, sl_points=10, trade_enable=False, reentry=True)
        # add_futures("HEROMOTOCO", lot_multiplier=1, target_points=0, sl_points=4, trade_enable=False, reentry=True)
        # add_futures("MARUTI", lot_multiplier=1, target_points=0, sl_points=12, trade_enable=False, reentry=True)
        # add_futures("PAGEIND", lot_multiplier=1, target_points=0, sl_points=40, trade_enable=False, reentry=True)
        # add_futures("SHREECEM", lot_multiplier=1, target_points=0, sl_points=25, trade_enable=False, reentry=True)
        # add_futures("TCS", lot_multiplier=1, target_points=0, sl_points=4, trade_enable=False, reentry=True)
        # add_futures("ULTRACEMCO", lot_multiplier=1, target_points=0, sl_points=12, trade_enable=False, reentry=True)
    except Exception as e:
        logger.error(e)
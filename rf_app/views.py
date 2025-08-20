from django.shortcuts import render, redirect
from rf_app.algo_models import *
from rf_app.utils import *
from django.http import JsonResponse
from modules.m2m_short import get_mtm

# Create your views here.
# nifty, atm strikes ce,pe data

# 1st box - upper left - display data this is constant(only index, atm strikes) each minute - can be retrieved from db
# one table - ohlc, second table rf value, rf color of index, atm ce, atm pe
# 2nd box - upper right - display mtm, realised & unrealised pnl, open atm strike live updates like - type symbol entry color current color qty
# 3rd box - bottom left - configuration - emulation mode, start time, end time, interval
# 4th box - bottom right - order history - order count - order history table to display - time, symbol, entry price, color, qty, order, status

def configuration_view(request):
  # get configurations from frontend emulation mode, start time, end time, interval and store in db only one row
  config = get_current_config()
  
  if request.method == 'POST':
    post = request.POST
    time_frame = int(post.get('time_frame', 1))
    start_time = post.get("start_time", "09:15")
    end_time = post.get("end_time", "15:30")
    emulation = 'emulation' in post
    
  
    Configurations.update(
      time_frame = time_frame,
      start_time = start_time,
      end_time = end_time,
      emulation = emulation
    ).where(Configurations.id == 1).execute()
    
    request.session['strategy_message'] = "✅ Strategy started successfully!"
    return redirect('/')
    
    
  if config is None:
    config = Configurations.create()
  
  message = request.session.pop('strategy_message', None)

  return render(request, 'dashboard.html', {
      'config': config,
      'message': message
    })


def extract_ohlc_rf(row):
    return {
        "date": row[1],
        "open": row[2],
        "high": row[3],
        "low": row[4],
        "close": row[5],
        "rf": row[6],
        "color":row[7]
    }

def normalize_data(data):
    # Case 1: empty
    if not data:
        return []
    # Case 2: single tuple
    if isinstance(data, tuple):
        return [data]
    # Case 3: list of tuples
    return data


def recent_changed_color_time(sym):
    # ce_symbol, ce_token, pe_symbol, pe_token = get_ce_pe_symbols_tokens()
    # last_updated_time = {}
    # symbols = ['NIFTY',ce_symbol, pe_symbol]
    # for sym in symbols:
    k = get_complete_db(sym, type="data", return_df=True)
    
    last_color = None
    last_changed = None
    last_row_time = None
    for row in k.itertuples():
        color1 = row.color
        time1 = row.date
        last_row_time = time1
        # as first is none we have to give value
        if last_color is None:
            last_color = color1
            continue
        
        if color1 != last_color:
            last_changed = time1
        
            last_color = color1
        
    # last_updated_time[sym] = last_changed
    
    # return last_changed
    return last_changed if last_changed else last_row_time


def ohlc_data_view(request):
    config = get_current_config()
    index = config.index
    ce_symbol, ce_token, pe_symbol, pe_token = get_ce_pe_symbols_tokens()

    nifty_data = normalize_data(get_db(index, type="data"))
    ce_data = normalize_data(get_db(ce_symbol, type="data"))
    pe_data = normalize_data(get_db(pe_symbol, type="data"))

    nifty_ohlc = [extract_ohlc_rf(row) for row in nifty_data] if nifty_data else '--'
    ce_ohlc = [extract_ohlc_rf(row) for row in ce_data] if ce_data else '--'
    pe_ohlc = [extract_ohlc_rf(row) for row in pe_data] if pe_data else '--'
    
    nifty_last_updated = recent_changed_color_time(index)
    ce_last_changed = recent_changed_color_time(ce_symbol)
    pe_last_changed = recent_changed_color_time(pe_symbol)

    return JsonResponse({
        'nifty_ohlc': nifty_ohlc,
        'ce_ohlc': ce_ohlc,
        'pe_ohlc': pe_ohlc,
        'nifty_last_updated': nifty_last_updated,
        'ce_last_updated': ce_last_changed,
        'pe_last_updated': pe_last_changed
    })


# def ohlc_data_view(request):
#   # to get from data db for nifty, atm ce, atm pe - just ohlc
#   config = get_current_config()
#   index = config.index
#   ce_symbol, ce_token, pe_symbol, pe_token = get_ce_pe_symbols_tokens()

#   # Fetch data for index, atm ce, atm pe
#   nifty_data = get_db(index, type="data")
#   atm_ce_data = get_db(ce_symbol, type="data")
#   atm_pe_data = get_db(pe_symbol, type="data")

#   # Helper to extract required fields
#   def extract_ohlc_rf(row):
#     # row: (id, date, open, high, low, close, range_filter, color)
#     if row:
#       return {
#         "date": row[1],
#         "open": row[2],
#         "high": row[3],
#         "low": row[4],
#         "close": row[5],
#         "rf": row[6]
#       }

#   # If no data, return '--'
#   if not nifty_data:
#     nifty_ohlc = '--'
#   else:
#     nifty_ohlc = [extract_ohlc_rf(row) for row in nifty_data]

#   if not atm_ce_data:
#     ce_ohlc = '--'
#   else:
#     ce_ohlc = [extract_ohlc_rf(row) for row in atm_ce_data]

#   if not atm_pe_data:
#     pe_ohlc = '--'
#   else:
#     pe_ohlc = [extract_ohlc_rf(row) for row in atm_pe_data]

#   return JsonResponse({
#     'nifty_ohlc': nifty_ohlc,
#     'ce_ohlc': ce_ohlc,
#     'pe_ohlc': pe_ohlc
#   })

def mtm_and_rf_view(request):
    config = get_current_config()
    if not config:
        return JsonResponse({"error": "No config found"})

    index = config.index.upper()
    mtm = get_mtm(local=config.emulation, index=index)
    ce_symbol, ce_token, pe_symbol, pe_token = get_ce_pe_symbols_tokens()

    nifty_data = normalize_data(get_db(index, type="data"))
    ce_data = normalize_data(get_db(ce_symbol, type="data"))
    pe_data = normalize_data(get_db(pe_symbol, type="data"))

    def rf_value_color(row):
        return {
            "range_filter": row[6],
            "rf_color": row[7]
        }

    nifty_rf = [rf_value_color(row) for row in nifty_data] if nifty_data else '--'
    atm_ce_rf = [rf_value_color(row) for row in ce_data] if ce_data else '--'
    atm_pe_rf = [rf_value_color(row) for row in pe_data] if pe_data else '--'

    positions = []
    open_orders = list(Holdings.select().where((Holdings.status == "OPEN")))
    for order in open_orders:
        row = get_db(order.tradingsymbol, type="data")
        row = row if isinstance(row, tuple) else row[-1] if row else None
        if row:
            positions.append({
                "symbol": order.tradingsymbol,
                "entry_price": order.entry_price if order.entry_price is not None else order.price,
                "qty": order.quantity,
                "current_price": row[5],
                "entry_color": order.entry_color.upper(),
                "current_color": row[7].upper(),
            })

    return JsonResponse({
        'mtm': round(mtm['day_m2m'], 2),
        'realized_pnl': round(mtm['realised_pnl'], 2),
        'unrealized_pnl': round(mtm['unrealised_pnl'], 2),
        'nifty_rf': nifty_rf,
        "atm_ce_rf": atm_ce_rf,
        "atm_pe_rf": atm_pe_rf,
        "position": positions
    })


# def mtm_and_rf_view(request):
#   # calculate mtm, get rf value, color of nifty, atm ce, pe and return them
#   # get open holdings and return them 
#   # config = Configurations.select().order_by(Configurations.id.desc()).first()
#   config = get_current_config()
#   if not config:
#       return JsonResponse({"error": "No config found"})

#   index = config.index.upper()
#   mtm = get_mtm(local=config.emulation, index=index)
  
#   ce_symbol, ce_token, pe_symbol, pe_token = get_ce_pe_symbols_tokens()

#   # Fetch data for index, atm ce, atm pe
#   nifty_data = get_db(index, type="data")
#   atm_ce_data = get_db(ce_symbol, type="data")
#   atm_pe_data = get_db(pe_symbol, type="data")
  
#   def rf_value_color(row):
#     return {
#       "range_filter": row[6],
#       "rf_color": row[7]
#     }
    
#   if not nifty_data:
#     nifty_rf = '--'
#   else:
#     nifty_rf = [rf_value_color(row) for row in nifty_data]
    
#   if not atm_ce_data:
#     atm_ce_rf = '--'
#   else:
#     atm_ce_rf = [rf_value_color(row) for row in atm_ce_data]
  
#   if not atm_pe_data:
#     atm_pe_rf = '--'
#   else:
#     atm_pe_rf = [rf_value_color(row) for row in atm_pe_data]
  
#   positions = []
#   open_orders = list(Holdings.select().where((Holdings.status == "OPEN")))
#   for order in open_orders:
#     # to return symbol entry_price qty current_price entry_color current_color 
#       # ltp = get_db(order.tradingsymbol, type='tick')[-1]
#       ltp = get_db(order.tradingsymbol,type="data")[-2]
#       current_color = get_db(order.tradingsymbol,type="data")[-1]
#       current_price = get_db(order.tradingsymbol,type="data")[5]
#       positions.append({
#           "symbol": order.tradingsymbol,
#           "entry_price": order.entry_price if order.entry_price is not None else order.price,
#           "qty": order.quantity,
#           "current_price": current_price if current_price is not None else "--",
#           "entry_color": order.entry_color if order.entry_color is not None else order.entry_color,
#           "current_color": current_color if current_color is not None else "--",
          
#       })

    
#   return JsonResponse({
#     'mtm': round(mtm['day_m2m'], 2),
#     'realized_pnl': round(mtm['realised_pnl'], 2),
#     'unrealized_pnl': round(mtm['unrealised_pnl'], 2),
#     'nifty_rf': nifty_rf,
#     "atm_ce_rf": atm_ce_rf,
#     "atm_pe_rf": atm_pe_rf,
#     "position": positions
#   })

def safe_float(val):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None   # or 0 if you prefer
    return val

def order_history_view(request):
  # get order data from db and return order count - order history table to display - time, symbol, entry price, color, qty, order, status
  
    # index = index.upper()
    orders = fetch_model_df(Holdings)
    if orders is None or len(orders) == 0:
        return JsonResponse({
            'orders': [],
            'total_count': 0,
        })

    # Sort orders by entry_time descending to get newest first
    orders = orders.sort_values(by='entry_time', ascending=False)

    result = []
    for order in orders.itertuples():
        result.append({
            "time": order.entry_time,
            "symbol": order.tradingsymbol,
            "price": safe_float(order.entry_price),
            "color": order.entry_color,
            "qty": order.quantity,
            "status": "COMPLETE"
        })
        result.append({
            "time": order.exit_time,
            "symbol": order.tradingsymbol,
            "price": safe_float(order.exit_price),
            "color": "--" if order.exit_color=="" else order.exit_color,
            "qty": order.quantity,

            "status": "OPEN" if order.status == "OPEN" else "COMPLETE"
        })

    return JsonResponse({
        'orders': result,
        'total_count': len(result)
    })


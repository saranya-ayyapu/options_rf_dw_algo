from rf_app.algo_models import *
from rf_app.utils import *
import pandas as pd
import numpy as np
from datetime import datetime
from loguru import logger

api, _ = get_broker_api_obj(broker="flattrade",emuln=False)


# Auto-detect & insert single record
def insert_instrument_data(instrument, data, order=False):
    """
    Prevents duplicate insertion based on `date`.
    """
    try:
        if order:
            model_class = create_dynamic_order_model(f"{instrument}_order")
        else:
            model_class = create_dynamic_single_data_model(f"{instrument}_data")

        # Check if record already exists
        exists = model_class.select().where(model_class.date == data["date"]).exists()
        if exists:
            # logger.info(f"⚠ Duplicate skipped for {instrument} at {data['date']}")
            return None

        record = model_class.create(**data)
        # logger.info(f"✅ Inserted new row for {instrument} at {data['date']}")
        return record

    except Exception as e:
        # logger.debug(f"❌ Error inserting into {instrument}: {e}")
        return None



def insert_instrument_bulk(instrument, data_list):
    """
    instrument: str -> name of the instrument (e.g., "NIFTY")
    data_list: list of dicts -> [{}, {}, ...]
    """
    try:
        model_class = create_dynamic_single_data_model(f"{instrument}_data")

        # If table is empty, insert all
        if model_class.select().count() == 0:
            with db.atomic():
                model_class.insert_many(data_list).execute()
            # logger.info(f"✅ Inserted {len(data_list)} rows into the {instrument}_data table for {instrument}")
            return True

        # Otherwise, insert only non-existing ones
        existing_times = set(model_class.select(model_class.date).tuples())
        filtered_data = [row for row in data_list if (row['date'],) not in existing_times]

        if filtered_data:
            with db.atomic():
                model_class.insert_many(filtered_data).execute()
            # logger.info(f"✅ Inserted {len(filtered_data)} new rows for {instrument}")
        else:
            logger.info(f"⚠ No new rows to insert for {instrument}")

        return True

    except Exception as e:
        logger.debug(f"❌ Error inserting multiple rows into {instrument}: {e}")
        return False


def range_filter(raw_data_list):
    """
    Range Filter [DW] - Python version (modified to accept API raw candle list)
    Input:
        raw_data_list: list of dicts from API
    Output:
        list of dicts with added 'range_filter' and 'color'
    """
    if not raw_data_list:
        return []

    # Convert list of dicts to DataFrame
    df = pd.DataFrame(raw_data_list)

    # Ensure numeric conversion
    df["inth"] = df["inth"].astype(float)
    df["intl"] = df["intl"].astype(float)
    df["intc"] = df["intc"].astype(float)

    h = df["inth"]
    l = df["intl"]
    c = df["intc"]

    # --- ATR calculation ---
    tr = pd.concat([
        h - l,
        (h - c.shift(1)).abs(),
        (l - c.shift(1)).abs()
    ], axis=1).max(axis=1)
    atr = tr.ewm(span=300, adjust=False).mean()

    # --- Smooth ATR ---
    r = atr.ewm(span=32, adjust=False).mean() * 2.618

    # --- Filter (Type 1, Movement Source = Wicks) ---
    filt = [(h.iloc[0] + l.iloc[0]) / 2]  # start at midpoint
    for i in range(1, len(df)):
        prev_f = filt[-1]
        if h.iloc[i] - r.iloc[i] > prev_f:
            new_f = h.iloc[i] - r.iloc[i]
        elif l.iloc[i] + r.iloc[i] < prev_f:
            new_f = l.iloc[i] + r.iloc[i]
        else:
            new_f = prev_f
        filt.append(new_f)
    filt = pd.Series(filt, index=df.index)

    # --- Conditional EMA for Average Filter Changes ---
    def cond_ema(series, cond, length):
        ema = []
        prev_ema = np.nan
        for i in range(len(series)):
            if cond.iloc[i]:
                if np.isnan(prev_ema):
                    prev_ema = series.iloc[i]
                else:
                    prev_ema = prev_ema + (series.iloc[i] - prev_ema) * (2 / (length + 1))
            ema.append(prev_ema)
        return pd.Series(ema, index=series.index)

    cond = filt != filt.shift(1)
    avg_filt = cond_ema(filt, cond, 13)

    # --- Bands (not stored, just for calc) ---
    upper_band = avg_filt + r
    lower_band = avg_filt - r

    # --- Trend detection ---
    trend = np.where(avg_filt > avg_filt.shift(1), 1,
                     np.where(avg_filt < avg_filt.shift(1), -1, np.nan))
    trend = pd.Series(trend).fillna(method="ffill").fillna(0)

    # --- Colors ---
    colors = np.where(trend == 1, "blue",
                      np.where(trend == -1, "purple", "gray"))

    # --- Store in DataFrame ---
    df["range_filter"] = round(avg_filt, 2)
    df["color"] = colors

    # --- Convert back to list of dicts ---
    return df.to_dict(orient="records")
  
def get_index_past_data(index="NIFTY"):
    date_str = datetime.now().strftime("%d-%m-%Y")   # eg: date_str = "14-08-2025"
    
    start_time = time.mktime((datetime.strptime(date_str, "%d-%m-%Y") - timedelta(days=7)).replace(hour=9, minute=15).timetuple())
    end_time   = time.mktime(datetime.strptime(date_str, "%d-%m-%Y").replace(hour=15, minute=30).timetuple())

    # exchange = NSE for index, NFO for strikes ce, pe
    a = api.get_time_price_series(
            exchange='NSE',       # or BSE, MCX, etc.
            token='26000',        # the instrument token
            starttime=start_time, 
            endtime=end_time,     
            interval=1            # 1-minute candles
        )

    # a = pd.DataFrame(a)
    # print(a.tail())
    
    a = a[::-1]
    # print(a)
    
    b = range_filter(a)

    mapped_data_list = []
    for d in b:
        mapped_data_list.append({
            'date': datetime.strptime(d['time'], '%d-%m-%Y %H:%M:%S'),
            'open': float(d['into']),
            'high': float(d['inth']),
            'low': float(d['intl']),
            'close': float(d['intc']),
            'range_filter': float(d['range_filter']),
            'color': d['color']
        })

    create_tables("NIFTY",index)
    insert_instrument_bulk(index,mapped_data_list)
    return b


def get_atm_strikes_and_past_data():
    date_str = datetime.now().strftime("%d-%m-%Y") # eg: date_str = "14-08-2025"

    # Start and end datetime objects
    start_dt = datetime.strptime(date_str + " 09:15:00", "%d-%m-%Y %H:%M:%S")
    end_dt = datetime.strptime(date_str + " 09:16:00", "%d-%m-%Y %H:%M:%S")

    # Convert to epoch timestamps
    start_time = time.mktime(start_dt.timetuple())
    end_time = time.mktime(end_dt.timetuple())

    a = api.get_time_price_series(
                exchange='NSE',       # or NFO - nifty options, BSE, MCX, etc.
                token='26000',        # the instrument token
                starttime=start_time, 
                endtime=end_time,     
                interval=1            
            )

    step = 50
    atm_strike = [int(round(float(a[0]['intc']) / step) * step)]
    exchange = "NFO"
    opt = api.instruments(exchange)
    opt = opt[(opt["name"] == "NIFTY") & (opt["segment"] == "NFO-OPT")]
    opt = opt[opt["expiry"] == sorted(list(opt["expiry"].unique()))[0]]
    opt = opt[opt["strike"].isin(atm_strike)]
    
    atm_strikes = opt.to_dict(orient="records")
    
    # logger.info("atm strikes are:",atm_strikes)

    for row in opt.itertuples(index=True):
        tradingsymbol = row.tradingsymbol
        token = row.instrument_token
        insert_algo_symbol(tradingsymbol, exchange, token)
        create_tables(tradingsymbol)

        start_time = time.mktime((datetime.strptime(date_str, "%d-%m-%Y") - timedelta(days=7)).replace(hour=9, minute=15).timetuple())
        end_time   = time.mktime(datetime.strptime(date_str, "%d-%m-%Y").replace(hour=15, minute=30).timetuple())
        
        a = api.get_time_price_series(
                exchange='NFO',       # or NFO - nifty options, BSE, MCX, etc.
                token = str(token),        # the instrument token
                starttime=start_time, 
                endtime=end_time,     
                interval=1            
            )
        
        a = a[::-1]
        # print(a)
        
        b = range_filter(a)
        # print(b)

        data_list = []
        for d in b:
            data_list.append({
                'date': datetime.strptime(d['time'], '%d-%m-%Y %H:%M:%S'),
                'open': float(d['into']),
                'high': float(d['inth']),
                'low': float(d['intl']),
                'close': float(d['intc']),
                'range_filter': float(d['range_filter']),
                'color': d['color']
            })

        # print("data list",data_list[0])

        insert_instrument_bulk(tradingsymbol, data_list)
    return atm_strikes

def fetch_data_with_rf_dw(instrument, exchange, token):
    now = datetime.now()
    start_time = time.mktime(now.replace(second=0, microsecond=0).timetuple())
    end_time = time.mktime(now.replace(second=59, microsecond=0).timetuple())

    # 1. Fetch new candle
    a = api.get_time_price_series(
        exchange=exchange,
        token=str(token),
        starttime=start_time,
        endtime=end_time,
        interval=1
    )
    if not a:
        return None

    new_candle = a[::-1][0]

    # 2. Prepare candle for RF calc
    mapped = {
        'time': new_candle['time'],
        'into': float(new_candle['into']),
        'inth': float(new_candle['inth']),
        'intl': float(new_candle['intl']),
        'intc': float(new_candle['intc']),
    }

    # 3. Fetch last 799 candles from DB
    model_class = create_dynamic_single_data_model(f"{instrument}_data")
    past_candles = list(model_class
                        .select()
                        .order_by(model_class.date.desc())
                        .limit(799)
                        .dicts())
    past_candles = past_candles[::-1]

    # Convert DB candles back to RF format
    history = []
    for c in past_candles:
        history.append({
            "time": c["date"].strftime("%d-%m-%Y %H:%M:%S"),
            "into": c["open"],
            "inth": c["high"],
            "intl": c["low"],
            "intc": c["close"],
        })

    # 4. Append the new candle & run RF
    history.append(mapped)
    rf_data = range_filter(history)

    # 5. Take the last row (with RF+color)
    d = rf_data[-1]
    new_row = {
        'date': datetime.strptime(d['time'], '%d-%m-%Y %H:%M:%S'),
        'open': float(d['into']),
        'high': float(d['inth']),
        'low': float(d['intl']),
        'close': float(d['intc']),
        'range_filter': float(d['range_filter']),
        'color': d['color']
    }

    # 6. Insert only once (with RF+color)
    insert_instrument_data(instrument, new_row)

    # logger.info(f"✅ Inserted {instrument} @ {new_row['date']} RF={new_row['range_filter']} color={new_row['color']}")
    return new_row


# fetches data for index, option strikes
# def fetch_data_with_rf_dw(instrument, exchange, token):
#     now = datetime.now()
#     start_time = time.mktime(now.replace(second=0, microsecond=0).timetuple())
#     end_time = time.mktime(now.replace(second=59, microsecond=0).timetuple())

#     # 1. Fetch new candle
#     a = api.get_time_price_series(
#         exchange=exchange,
#         token=str(token),
#         starttime=start_time,
#         endtime=end_time,
#         interval=1
#     )
#     if not a:
#         return None
#     # print(a)
#     new_candle = a[::-1][0]
#     # print("new candle", new_candle)
#     # quit()

#     # 2. Map to DB format (without RF yet)
#     mapped = {
#         'date': datetime.strptime(new_candle['time'], '%d-%m-%Y %H:%M:%S'),
#         'open': float(new_candle['into']),
#         'high': float(new_candle['inth']),
#         'low': float(new_candle['intl']),
#         'close': float(new_candle['intc']),
#     }
#     # print(mapped)
#     # 3. Insert raw candle (so DB has it)
#     insert_instrument_data(instrument, mapped)
#     # print("hi",insert_instrument_data(instrument, mapped))

#     # 4. Fetch last 799 candles from DB (excluding the new one)
#     model_class = create_dynamic_single_data_model(f"{instrument}_data")
#     past_candles = list(model_class
#                         .select()
#                         .order_by(model_class.date.desc())
#                         .limit(800)
#                         .dicts())
#     past_candles = past_candles[::-1]

#     # 5. Add the new candle to the list for RF calculation
#     past_candles.append(mapped)

#     # 6. Run RF
#     rf_data = range_filter(past_candles)

#     # 6. Get the latest with RF+color
#     d = rf_data[-1]
      
#     update_row = {
#         'date': datetime.strptime(d['time'], '%d-%m-%Y %H:%M:%S'),
#         'range_filter': float(d['range_filter']),
#         'color': d['color']
#     }
    
#     print("updated row",update_row)
    
#     # 7. Update DB row with RF+color
#     (model_class
#      .update(range_filter=update_row['range_filter'], color=update_row['color'])
#      .where(model_class.date == update_row['date'])
#      .execute())

#     print(f"✅ Updated {instrument} @ {update_row['date']} RF={update_row['range_filter']} color={update_row['color']}")
#     return update_row
  
# before trading time run get_index_past_data(index="NIFTY"), after 9:15 run get_atm_strikes_and_past_data() for once, then continously fetch_data_rf_dw(instrument, exchange, token), stops when trade time ends



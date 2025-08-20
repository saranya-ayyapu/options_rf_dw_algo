# we want nifty index, atm strike ce, and pe 
# store nifty past 5days data before trade start 
# and upon day start calculate atm and fetch past 5days data of atm strike ce, pe and store at once
# after that fetch current day, store new data each minute

from rf_app.algo_models import *
from rf_app.utils import *
import numpy as np
import pandas as pd

api, _ = get_broker_api_obj(broker="flattrade",emuln=False)

import pandas as pd
import numpy as np
from datetime import datetime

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

# Auto-detect & insert single record
def insert_instrument_data(instrument, data, order=False):
    """
    instrument: str -> name of the instrument (e.g., "NIFTY")
    data: dict -> {"field1": value1, "field2": value2, ...}
    order: bool -> False for single_data table, True for order table
    """
    try:
        if order:
            model_class = create_dynamic_order_model(f"{instrument}_order")
        else:
            model_class = create_dynamic_single_data_model(f"{instrument}_data")
        
        record = model_class.create(**data)
        return record
    except Exception as e:
        print(f"❌ Error inserting into {instrument}: {e}")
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
            print(f"✅ Inserted {len(data_list)} rows into empty table for {instrument}")
            return True

        # Otherwise, insert only non-existing ones
        existing_times = set(model_class.select(model_class.date).tuples())
        filtered_data = [row for row in data_list if (row['date'],) not in existing_times]

        if filtered_data:
            with db.atomic():
                model_class.insert_many(filtered_data).execute()
            print(f"✅ Inserted {len(filtered_data)} new rows for {instrument}")
        else:
            print(f"⚠ No new rows to insert for {instrument}")

        return True

    except Exception as e:
        print(f"❌ Error inserting multiple rows into {instrument}: {e}")
        return False


def get_index_past_data(index="NIFTY"):
    date_str = datetime.now().strftime("%d-%m-%Y")
    # date_str = "14-08-2025"

    start_time = time.mktime((datetime.strptime(date_str, "%d-%m-%Y") - timedelta(days=9)).replace(hour=9, minute=15).timetuple())
    end_time   = time.mktime(datetime.strptime(date_str, "%d-%m-%Y").replace(hour=15, minute=30).timetuple())

    print("Start time (epoch):", start_time)
    print("End time (epoch):", end_time)

    # start_time = time.mktime(time.strptime('06-08-2025 09:15:00', '%d-%m-%Y %H:%M:%S'))
    # end_time   = time.mktime(time.strptime('14-08-2025 15:30:00', '%d-%m-%Y %H:%M:%S'))
    # exchange = NSE for index, NFO for strikes ce, pe
    a = api.get_time_price_series(
            exchange='NSE',       # or BSE, MCX, etc.
            token='26000',        # the instrument token
            starttime=start_time, 
            endtime=end_time,     
            interval=1            # 5-minute candles
        )

    # a = pd.DataFrame(a)
    # print(a.tail())
    
    
    a = a[::-1]
    print(a)
    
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


    

    # 1. nifty data fetch - done
    # 2. store it - done
    # 3. past data of index nifty fetch store before trade time start - done
    # 4. calculate atm, fetch atm strikes past data and store - done

    create_tables("NIFTY",index)
    insert_instrument_bulk(index,mapped_data_list)
    return b

validate_trading_start_time()
print(get_index_past_data(index="NIFTY"))

# calculate atm index by getting 9:15 candle close and calculate -> atm_strike = int(round(close / step) * step)


def get_atm_strikes_and_past_data():
    # date_str = "14-08-2025"
    date_str = datetime.now().strftime("%d-%m-%Y")
    print(date_str)

    # Start and end datetime objects
    start_dt = datetime.strptime(date_str + " 09:15:00", "%d-%m-%Y %H:%M:%S")
    end_dt = datetime.strptime(date_str + " 09:16:00", "%d-%m-%Y %H:%M:%S")

    # Convert to epoch timestamps
    start_time = time.mktime(start_dt.timetuple())
    end_time = time.mktime(end_dt.timetuple())

    print("Start time:", start_time, start_dt)
    print("End time:", end_time, end_dt)


    a = api.get_time_price_series(
                exchange='NSE',       # or NFO - nifty options, BSE, MCX, etc.
                token='26000',        # the instrument token
                starttime=start_time, 
                endtime=end_time,     
                interval=1            
            )

    # a = a[::-1]
    # return a[0]['intc']
    step = 50
    atm_strike = [int(round(float(a[0]['intc']) / step) * step)]
    exchange = "NFO"
    opt = api.instruments(exchange)
    opt = opt[(opt["name"] == "NIFTY") & (opt["segment"] == "NFO-OPT")]
    opt = opt[opt["expiry"] == sorted(list(opt["expiry"].unique()))[0]]
    opt = opt[opt["strike"].isin(atm_strike)]
    print(type(opt))
    atm_strikes = opt.to_dict(orient="records")
    
    # quit()
    # print(atm_strikes)
    # quit()
    for row in opt.itertuples(index=True):
        tradingsymbol = row.tradingsymbol
        token = row.instrument_token
        insert_algo_symbol(tradingsymbol, exchange, token)
        create_tables(tradingsymbol)
        date_str = "14-08-2025"

        start_time = time.mktime((datetime.strptime(date_str, "%d-%m-%Y") - timedelta(days=9)).replace(hour=9, minute=15).timetuple())
        end_time   = time.mktime(datetime.strptime(date_str, "%d-%m-%Y").replace(hour=15, minute=30).timetuple())

        print("Start time (epoch):", start_time)
        print("End time (epoch):", end_time)
        
        a = api.get_time_price_series(
                exchange='NFO',       # or NFO - nifty options, BSE, MCX, etc.
                token = str(token),        # the instrument token
                starttime=start_time, 
                endtime=end_time,     
                interval=1            
            )
        
        a = a[::-1]
        print(a)
        
        b = range_filter(a)
        print(b)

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

        print("data list",data_list[0])

        insert_instrument_bulk(tradingsymbol, data_list)
    return atm_strikes

k = get_atm_strikes_and_past_data()
# print(k)

# k = get_all_algo_symbols_df()
# tradingsymbol = k['tradingsymbol'][0]

# model_class = create_dynamic_single_data_model(f"{tradingsymbol}_data")
# k = list(model_class.select().order_by(model_class.date.desc()).limit(100).dicts())

# k = k[::-1]
# print("this is",k)
# quit()

    
def process_new_candle(instrument, exchange, token):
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

    # 2. Map to DB format (without RF yet)
    mapped = {
        'date': datetime.strptime(new_candle['time'], '%d-%m-%Y %H:%M:%S'),
        'open': float(new_candle['into']),
        'high': float(new_candle['inth']),
        'low': float(new_candle['intl']),
        'close': float(new_candle['intc']),
    }

    # 3. Insert raw candle (so DB has it)
    insert_instrument_data(instrument, mapped)

    # 4. Fetch last 800 candles from DB
    model_class = create_dynamic_single_data_model(f"{instrument}_data")
    past_candles = list(model_class
                        .select()
                        .order_by(model_class.date.desc())
                        .limit(800)
                        .dicts())
    past_candles = past_candles[::-1]

    # 5. Run RF
    rf_data = range_filter(past_candles)

    # 6. Get the latest with RF+color
    d = rf_data[-1]
    update_row = {
        'date': datetime.strptime(d['time'], '%d-%m-%Y %H:%M:%S'),
        'range_filter': float(d['range_filter']),
        'color': d['color']
    }

    # 7. Update DB row with RF+color
    (model_class
     .update(range_filter=update_row['range_filter'], color=update_row['color'])
     .where(model_class.date == update_row['date'])
     .execute())

    print(f"✅ Updated {instrument} @ {update_row['date']} RF={update_row['range_filter']} color={update_row['color']}")
    return update_row

quit()

# before 9:15 nifty past data, after getting 9:15data calculate atm and store past data of atm strikes
# after this, each minute fetch new data and store of atm strikes, nifty index - done
# now loop properly, and when we fetch new candles of atm ce, pe index if exists we dont need to insert again, no duplicates

# model_class = 'NIFTY21AUG25C24650_data'
k = get_all_algo_symbols_df()
tradingsymbol = k['tradingsymbol'][0]
# quit()
# k = get_complete_db(instrument=tradingsymbol,type='data',return_df=False)
# print(k)
# quit()
model_class = create_dynamic_single_data_model(f"{tradingsymbol}_data")
k = list(model_class.select().order_by(model_class.date.desc()).limit(100).dicts())
quit()
# load this candles to calculate range_filter() on each new candle and store in the db
while True:
    now = datetime.now()
    start_time = time.mktime((now.replace(second=0, microsecond=0)).timetuple())
    end_time = time.mktime((now.replace(second=59, microsecond=0)).timetuple())

    a = api.get_time_price_series(
        exchange='NSE',
        token='26000',
        starttime=start_time,
        endtime=end_time,
        interval=1
    )
    print(f"time now: {now}",a)
    print(a[::-1][0])
    # k.append(a)
   
    
    if a:
        new_candle = a[::-1][0]   # dict from API
        
        # Map to DB format
        mapped = {
            'date': datetime.strptime(new_candle['time'], '%d-%m-%Y %H:%M:%S'),
            'open': float(new_candle['into']),
            'high': float(new_candle['inth']),
            'low': float(new_candle['intl']),
            'close': float(new_candle['intc']),
        }

        # Append to past candles
        k.append(mapped)
        print("this is new",k)
    
    
    time.sleep(10)
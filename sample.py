import pandas as pd
from rf_app.utils import get_broker_api_obj, get_ltp, validate_trading_start_time
from rf_app.algo_models import get_complete_db
from datetime import datetime, timedelta
import time
import numpy as np
import os
from tasks import *
from loguru import logger

api, _ = get_broker_api_obj(emuln=False)

# atm, ce pe strikes rf signals
exchange = "NFO"

opt = api.instruments(exchange)

ce_symbol, ce_token, pe_symbol, pe_token = get_ce_pe_symbols_tokens()

k = get_complete_db(ce_symbol,type="data",return_df=True)
print(k)
# quit()

# initialise required first if it not function
# l = [ce_symbol,pe_symbol]
# for i in l:
#     print(i)

# quit()

# itertuples gives each row as pandas series like tuples which has column=value
def recent_changed_color_time():
    ce_symbol, ce_token, pe_symbol, pe_token = get_ce_pe_symbols_tokens()
    last_updated_time = {}
    symbols = ['NIFTY',ce_symbol, pe_symbol]
    for sym in symbols:
        k = get_complete_db(sym, type="data", return_df=True)
        
        last_color = None
        last_changed = None
        for row in k.itertuples():
            color1 = row.color
            time1 = row.date
            
            # as first is none we have to give value
            if last_color is None:
                last_color = color1
                continue
            
            if color1 != last_color:
                last_changed = time1
            
                last_color = color1
            
        last_updated_time[sym] = last_changed
    
    return last_updated_time
print(recent_changed_color_time())
quit()
# iterrows gives each row as dictionary
for _, row in k.iterrows():
    current_color = row['color']
    current_time = row['date']
    print(current_color)
    print(current_time)
    
    if last_color is None:
        last_color = current_color
        continue
    
    if current_color != last_color:
        last_changed = current_time
        
        logger.info(f"last time color changed from {last_color} to {current_color} at {last_changed=}")
        
    last_color = current_color
    # quit()

quit()
# print(opt)
# # quit()
# opt = opt[(opt["name"] == "NIFTY") & (opt["segment"] == "NFO-OPT")]
# # print(opt)
# # quit()

# opt = opt[opt["expiry"] == sorted(list(opt["expiry"].unique()))[0]]
# # print(opt)
# # quit()
# token = 26000
# spot = get_ltp(token)
# # print(spot)
# # quit()
# step = 50
# atm_strike = int(round(spot / step) * step)
# print("atm strike",atm_strike)
# itm_count = 1
# otm_count = 1
# strikes = [atm_strike]
# # + [atm_strike - i * step for i in range(1, itm_count + 1)] + [atm_strike + i * step for i in range(1, otm_count + 1)]
# strikes_set = set(strikes)
# opt = opt[opt["strike"].isin(strikes_set)]
# print(opt)

def range_filter_buy_sell(df):
    """
    Range Filter [DW] - Python version
    Fixed settings:
      - Filter Type: Type 1
      - Movement Source: Wicks (high/low)
      - Range Size: 2.618
      - Range Scale: ATR
      - Range Period: 300
      - Smooth Range: ON (smoothing period 32)
      - Average Filter Changes: ON (13 changes)
    """
    h = df["inth"].astype(float)
    l = df["intl"].astype(float)
    c = df["intc"].astype(float)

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
          if cond.iloc[i]:  # ✅ positional indexing
              if np.isnan(prev_ema):
                  prev_ema = series.iloc[i]
              else:
                  prev_ema = prev_ema + (series.iloc[i] - prev_ema) * (2 / (length + 1))
          ema.append(prev_ema)
      return pd.Series(ema, index=series.index)


    cond = filt != filt.shift(1)
    avg_filt = cond_ema(filt, cond, 13)

    # --- Apply averaging to bands as well ---
    upper_band = avg_filt + r
    lower_band = avg_filt - r

    # --- Trend detection ---
    trend = np.where(avg_filt > avg_filt.shift(1), 1,
                     np.where(avg_filt < avg_filt.shift(1), -1, np.nan))
    trend = pd.Series(trend).fillna(method="ffill").fillna(0)

    # --- Colors ---
    # trend = 1 - blue - uptrend, 2 - purple - downtrend, 0 - gray - no change
    colors = np.where(trend == 1, "blue",
                      np.where(trend == -1, "purple", "gray"))

    # --- Output ---
    df["range_filter"] = round(avg_filt,2)
    # df["upper_band"] = upper_band
    # df["lower_band"] = lower_band
    # df["trend"] = trend
    df["color"] = colors

    return df

start_time = time.mktime(time.strptime('01-08-2025 09:15:00', '%d-%m-%Y %H:%M:%S'))
end_time   = time.mktime(time.strptime('14-08-2025 15:30:00', '%d-%m-%Y %H:%M:%S'))
# Step 4: Call the method
a = api.get_time_price_series(
        exchange='NSE',       # or BSE, MCX, etc.
        token='26000',        # the instrument token
        starttime=start_time, 
        endtime=end_time,     
        interval=1            # 5-minute candles
    )

# df = pd.DataFrame(a)
# print(df)
# # quit()
# # df = df.head(1000)
# k = range_filter_buy_sell(df.iloc[::-1])
# k = k.iloc[::-1]
# k.to_csv('NIFTY_rf_signals_test.csv',index=False)
# print("NIFTY_rf_signals_test.csv")
# # print(k.tail(3))
# # quit()

import pandas as pd

# Read all three CSVs
index_df = pd.read_csv("NIFTY_rf_signals_test.csv")
ce_df = pd.read_csv("NIFTY21AUG25C24650_rf_signals_test.csv")
pe_df = pd.read_csv("NIFTY21AUG25P24650_rf_signals_test.csv")

dfs = {
    'index': index_df[['time', 'color', 'range_filter', 'inth', 'intl', 'intc']],
    'ce': ce_df[['time', 'color', 'range_filter', 'inth', 'intl', 'intc']],
    'pe': pe_df[['time', 'color', 'range_filter', 'inth', 'intl', 'intc']]
}

# Merge on time
merged = dfs['index']
for name, df in [('ce', dfs['ce']), ('pe', dfs['pe'])]:
    merged = merged.merge(df, on='time', suffixes=('', f'_{name}'))

# Convert time to datetime
merged['time'] = pd.to_datetime(merged['time'])
merged['date'] = merged['time'].dt.date

# Sort in chronological order
merged = merged.sort_values('time').reset_index(drop=True)

lot_size = 75
entry_price = None
trade_log = []

# Loop through each day separately
for date, day_df in merged.groupby('date'):
    current_position = None  # reset each day

    for i, row in day_df.iterrows():
        # RF in range check (for index, CE, or PE)
        rf_in_range = (
            (row['intl']    < row['range_filter']    < row["inth"]) or
            (row['intl_ce'] < row['range_filter_ce'] < row["inth_ce"]) or
            (row['intl_pe'] < row['range_filter_pe'] < row["inth_pe"])
        )

        # ENTRY when no position
        if current_position is None and rf_in_range:
            if row['color'] == 'blue' and row['color_ce'] == 'blue' and row['color_pe'] == 'purple':
                current_position = 'PE Sell'
                entry_price = row['intc_pe']
                trade_log.append((row['time'], 'Enter', current_position, row['range_filter_pe'], row['color_pe'],row['intc_pe']))
            elif row['color'] == 'purple' and row['color_ce'] == 'purple' and row['color_pe'] == 'blue':
                current_position = 'CE Sell'
                entry_price = row['intc_ce']
                trade_log.append((row['time'], 'Enter', current_position, row['range_filter_ce'],row['color_ce'],row['intc_ce']))

        # EXIT & possible reversal for PE Sell
        elif current_position == 'PE Sell':
            if row['color_pe'] == 'blue':  # exit when PE turns blue
                exit_price = row['intc_pe']
                pnl = (entry_price - exit_price) * lot_size
                trade_log.append((row['time'], 'Exit', current_position, row['range_filter_pe'],row['color_pe'],row['intc_pe'],float(pnl)))
                current_position = None

                # reversal to CE Sell if pattern + RF in range match
                if rf_in_range and row['color'] == 'purple' and row['color_ce'] == 'purple' and row['color_pe'] == 'blue':
                    current_position = 'CE Sell'
                    entry_price = row['intc_ce']
                    trade_log.append((row['time'], 'Enter', current_position, row['range_filter_ce'],row['color_ce'],row['intc_ce']))

        # EXIT & possible reversal for CE Sell
        elif current_position == 'CE Sell':
            if row['color_ce'] == 'blue':  # exit when CE turns blue
                exit_price = row['intc_ce']
                pnl = (entry_price - exit_price) * lot_size
                trade_log.append((row['time'], 'Exit', current_position, row['range_filter_ce'],row['color_ce'],row['intc_ce'],float(pnl)))
                current_position = None

                # reversal to PE Sell if pattern + RF in range match
                if rf_in_range and row['color'] == 'blue' and row['color_ce'] == 'blue' and row['color_pe'] == 'purple':
                    current_position = 'PE Sell'
                    entry_price = row['intc_pe']
                    trade_log.append((row['time'], 'Enter', current_position, row['range_filter_pe'],row['color_pe'],row['intc_pe']))

    # After finishing all rows of the day → force square-off if still open
    if current_position is not None:
        last_row = day_df.iloc[-1]
        
        if current_position == "PE Sell":
            squareoff_price = last_row['intc_pe']
        elif current_position == "CE Sell":
            squareoff_price = last_row['intc_ce']
        else:
            squareoff_price = None  # fallback
            
        pnl = (entry_price - squareoff_price) * lot_size
        
        trade_log.append((last_row['time'], 'SquareOff', current_position, float(last_row['range_filter']),row['color'],float(squareoff_price),float(pnl)))
        current_position = None  # reset for next day


# Show trades
for t in trade_log:
    print(t)

trade_log = pd.DataFrame(trade_log, columns=['time','position','trade', 'range filter', 'color','close', 'pnl'])

# Sort from recent to old
trade_log = trade_log.sort_values('time', ascending=True)

# Group by same trade id so Entry–Exit appear together
trade_log['group_id'] = (trade_log['position'] == 'Enter').cumsum()

# Within each trade, sort by Entry first, then Exit/SquareOff
trade_log = trade_log.sort_values(['group_id', 'time'], ascending=[False, True])

trade_log.drop('group_id',axis=1,inplace=True)

trade_log.to_csv('bt_rf_dw.csv', index=False)

print("bt_rf_dw.csv")

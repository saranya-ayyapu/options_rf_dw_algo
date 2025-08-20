from peewee import *
# from serilizers import *
import json
import pandas as pd
import os
from datetime import datetime
import logging
logging.basicConfig(level=logging.WARNING)

# Load environment variables from .env file
# load_dotenv(dotenv_path="_data/rf_dw_algo/.env")
data_directory_path = f"_data/rf_dw_algo"
os.makedirs(data_directory_path, exist_ok=True)

# Initialize SQLite database
# db = SqliteDatabase('_data/rf_dw_algo/db.sqlite3')

db = PostgresqlDatabase(
    os.getenv("DB_NAME", "RF_DW_Algo"),
    user = os.getenv("DB_USER", "postgres"),
    password = os.getenv("DB_PASSWORD", "saranya"),
    host = os.getenv("DB_HOST", "localhost"),
    port = int(os.getenv("DB_PORT", "5432"))
)
db.connect()


class Configurations(Model):
    time_frame = IntegerField(default=1) 
    start_time = TimeField(default="09:15")
    end_time = TimeField(default="15:30")
    trading_broker = CharField(default="flattrade")
    index = CharField(default="NIFTY")
    lot_size = IntegerField(default=1)
    emulation = BooleanField(default = True)
    initial_order_status = BooleanField(default=False)
    created_at = DateTimeField(default=datetime.now)
    
    class Meta:
        database = db
        
def update_initial_order_status(status: bool):
    config = Configurations.select().order_by(Configurations.id.desc()).first()
    if config and config.initial_order_status != status:
        config.initial_order_status = status
        config.save()
        return True
    return False

def get_current_config():
    config = Configurations.select().order_by(Configurations.created_at.desc()).first()
    if not config:
        raise Exception("No strategy config found.")
    return config

# Base model that defines common fields
class BaseOrder(Model):
    order_id = CharField()
    order_timestamp = DateTimeField()
    exchange_timestamp = DateTimeField(null=True)
    tradingsymbol = CharField()
    order_type = CharField()
    transaction_type = CharField()
    quantity = IntegerField()
    sl = FloatField(null=True)
    price = FloatField()
    # index_price = FloatField()
    t1 = FloatField(null=True)
    pnl = FloatField(null=True)
    status = CharField()
    remark = CharField(null=True)

    class Meta:
        database = db


class BaseTickData(Model):
    date = DateTimeField()
    now = DateTimeField()
    time_diff = IntegerField()
    close = FloatField()

    class Meta:
        database = db
        
class AlgoSymbols(Model):
    tradingsymbol = CharField()
    exchange = CharField()
    token = CharField()
    
    class Meta:
        database = db
        
def insert_algo_symbol(tradingsymbol, exchange, token):
    # Check if the symbol already exists
    existing = AlgoSymbols.select().where(AlgoSymbols.tradingsymbol == tradingsymbol).first()
    
    if not existing:
        # Insert only if it doesn't exist
        AlgoSymbols.create(
            tradingsymbol=tradingsymbol,
            exchange=exchange,
            token=token
        )
    else:
        print(f"{tradingsymbol} already exists in AlgoSymbols table.")
        
def get_algo_symbol_by_tradingsymbol(tradingsymbol):
    try:
        return AlgoSymbols.get(AlgoSymbols.tradingsymbol == tradingsymbol)
    except AlgoSymbols.DoesNotExist:
        return None


def get_all_algo_symbols_df():
    query = AlgoSymbols.select()
    data = [{
        "tradingsymbol": row.tradingsymbol,
        "exchange": row.exchange,
        "token": row.token
    } for row in query]
    return pd.DataFrame(data)

class MainData(Model):
    equity = CharField()
    symbol = CharField()
    token = CharField()
    tick_size = FloatField(null=True)
    expiry = DateTimeField()
    date = DateTimeField()
    pdh = FloatField(null=True)
    pdl = FloatField(null=True)
    range = FloatField(null=True) 
    rv25 = FloatField(null=True)
    rv26 = FloatField(null=True)
    rv60 = FloatField(null=True)
    kv1 = FloatField(null=True)
    kv2 = FloatField(null=True)
    kv3 = FloatField(null=True)
    s1 = FloatField(null=True)
    b2 = FloatField(null=True)
    s3 = FloatField(null=True)
    b4 = FloatField(null=True)
    s5 = FloatField(null=True)
    b6 = FloatField(null=True)
    s7 = FloatField(null=True)
    b8 = FloatField(null=True)
    s9 = FloatField(null=True)
    b10 = FloatField(null=True)
    s11 = FloatField(null=True)
    b12 = FloatField(null=True)
    curr_time = DateTimeField()
    exchange = CharField(null=True)

    class Meta:
        database = db


class BaseSingleData(Model):
    date = DateTimeField()
    open =  FloatField(null=True)
    high =  FloatField(null=True)
    low  =  FloatField(null=True)
    close =  FloatField(null=True)
    range_filter = FloatField(null=True)
    color = CharField(null=True)
    class Meta:
        database = db

def create_dynamic_single_data_model(table_name):
    class Meta:
        db_table = table_name
        database = db
    attributes = {'Meta': Meta}
    for field_name, field in BaseSingleData._meta.fields.items():
        attributes[field_name] = field
    return type(table_name, (BaseSingleData,), attributes)

# Function to create a new model dynamically
def create_dynamic_order_model(table_name):
    class Meta:
        db_table = table_name
        database = db

    # Create a dynamic model class with the given table name
    attributes = {'Meta': Meta}
    for field_name, field in BaseOrder._meta.fields.items():
        attributes[field_name] = field
    return type(table_name, (BaseOrder,), attributes)



def create_dynamic_tick_data_model(table_name):
    class Meta:
        db_table = table_name
        database = db
    attributes = {'Meta': Meta}
    for field_name, field in BaseTickData._meta.fields.items():
        attributes[field_name] = field
    return type(table_name, (BaseTickData,), attributes)

    
def create_tables(instruments, index=None):
    if isinstance(instruments, str):
        instruments = [instruments]  # convert single string to list

    tables = []
    for instrument in instruments:
        if not isinstance(instrument, str) or len(instrument) < 3:
            print(f"⚠️ Skipping invalid instrument name: {instrument}")
            continue

        if index and instrument.upper() != index.upper():
            continue

        instrument_single_model = create_dynamic_single_data_model(f'{instrument}_data')
        tables.append(instrument_single_model)

        if not index:
            instrument_order_model = create_dynamic_order_model(f'{instrument}_order')
            tables.append(instrument_order_model)

    if tables:
        db.create_tables(tables, safe=True)
    else:
        print("⚠️ No valid tables to create.")



def insert_tick_data(instrument , data):
    table_name = f"{instrument}_tick"
    
    # Check if table exists
    table_exists = db.execute_sql(
        f"SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name='{table_name}';"
    ).fetchone()
    
    # If table does not exist, create it dynamically
    if not table_exists:
        create_tables([instrument])

    # Insert data
    db.execute_sql(f"""
        INSERT INTO "{table_name}" (date, now, time_diff, close)
        VALUES ('{data['datetime']}', '{data['now']}', '{data['time_diff']}', '{data['close']}');
    """)

def insert_single_inst_data(instrument, row):
    table_name = f"{instrument}_data"

    # Check if table exists
    table_exists = db.execute_sql(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name = %s;",
        (table_name,)
    ).fetchone()

    if not table_exists:
        create_tables([instrument])

    db.execute_sql(f'DELETE FROM "{table_name}";')

    row_dict = row.to_dict()
    row_dict['date'] = row_dict['date']  # Fix the conversion

    values = (
        row_dict['date'],
        row_dict['open'],
        row_dict['high'],
        row_dict['low'],
        row_dict['close']
    )

    insert_query = f'INSERT INTO "{table_name}" (date, open, high, low, close) VALUES (%s, %s, %s, %s, %s)'
    db.execute_sql(insert_query, values)





def insert_order_data(instrument , data , remark=""):
    table_name = f"{instrument}_order"
    # Check if table exists
    table_exists = db.execute_sql(
        f"SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name='{table_name}';"
    ).fetchone()
    
    # If table does not exist, create it dynamically
    if not table_exists:
        create_tables([instrument])

    db.execute_sql(f"""INSERT INTO "{instrument}_order{remark}" (order_id,order_timestamp,exchange_timestamp,tradingsymbol,order_type,transaction_type,quantity,sl,price,t1,pnl,status ,remark ) VALUES ('{ data['order_id'] }', '{ data['order_timestamp'] }', '{ data['exchange_timestamp'] }', '{ data['tradingsymbol'] }', '{ data['order_type'] }', '{ data['transaction_type'] }', '{ data['quantity'] }', '{ data['sl'] }','{ data['price'] }','{ data['t1'] }','{ data['pnl'] }','{ data['status'] }','{ data['remark'] }');""")

def get_db(instrument , type=""):
    sort_by = "date"
    if type == "order":
        sort_by = "order_timestamp"
    query = f"""
    SELECT *
    FROM "{instrument}_{type}"
    ORDER BY {sort_by} DESC
    LIMIT 1;
    """
    last_entry = db.execute_sql(query)
    return last_entry.fetchone()

def get_complete_db(instrument , type="", return_df=False):
    query = f"""
    SELECT *
    FROM "{instrument}_{type}" ORDER BY ID;
    """
    last_entry = db.execute_sql(query)
    data =  last_entry.fetchall()
    if return_df:
        column_names = [desc[0] for desc in last_entry.description]
        data = pd.DataFrame(data, columns=column_names)
    return data

def update_last_order_db(instrument, id, data ,remark=""):
    query = f"""
    UPDATE "{instrument}_order{remark}"
    SET 
        exchange_timestamp = '{data["exchange_timestamp"]}',
        price = '{data["price"]}',
        status = '{data["status"]}',
        order_type = '{data["order_type"]}',
        trigger_price = '{data["trigger_price"]}',
        pnl = '{data["pnl"]}'
    WHERE id = {id};
    """
    db.execute_sql(query)

def update_sl(instrument, id, sl):
    query = f"""
    UPDATE "{instrument}_order"
    SET 
        sl = {sl}
    WHERE id = {id};
    """
    db.execute_sql(query)

def update_market_order_price(instrument, order_id, price):
    query = f"""
    UPDATE "{instrument}_order"
    SET 
        price = {price}
    WHERE order_id = '{order_id}';
    """
    db.execute_sql(query)

def update_order_status(instrument, order_id, status):
    query = f"""
    UPDATE "{instrument}_order"
    SET 
        status = '{status}'
    WHERE order_id = '{order_id}';
    """
    db.execute_sql(query)

def update_order_pnl(instrument, order_id, pnl):
    query = f"""
    UPDATE "{instrument}_order"
    SET
        pnl = {pnl}
    WHERE order_id = '{order_id}';
    """
    db.execute_sql(query)

def update_target(instrument, id, t1):
    if "combined" in instrument:
        query = f"""
        UPDATE "{instrument}_order"
        SET 
            target = {t1}
        WHERE id = {id};
        """
    else:
        query = f"""
        UPDATE "{instrument}_order"
        SET 
            t1 = {t1}
        WHERE id = {id};
        """
    db.execute_sql(query)

def update_price_sl(instrument, id, sl , price , qnty , target):
    query = f"""
    UPDATE "{instrument}_order"
    SET 
       quantity = {qnty}, sl = {sl} , price = {price} , target = {target}
    WHERE id = {id};
    """
    db.execute_sql(query)

def drop_all_tables():
    # Get all tables in public schema
    cursor = db.execute_sql("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public' AND table_type = 'BASE TABLE';
    """)
    tables = cursor.fetchall()
    for table in tables:
        table_name = table[0]
        # if table_name=='stateconfig':
        #     continue
        # Drop table with cascade to remove dependencies
        db.execute_sql(f'DROP TABLE IF EXISTS "{table_name}" CASCADE;')
    db.create_tables([Configurations,Holdings,UserInfo,AlgoSymbols])
    print(f"Dropped tables: {[t[0] for t in tables]}")


def fetch_all_tables():
    cursor = db.execute_sql("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public' AND table_type = 'BASE TABLE';
    """)
    tables = cursor.fetchall()
    
    table_names = set()
    for table in tables:
        full_name = table[0]
        # Split by underscore and take first part
        first_part = full_name.split("_")[0]
        table_names.add(first_part)
        
    return table_names


class Holdings(Model):
    entry_time = DateTimeField(null=True)
    entry_order_id = CharField()
    entry_price = FloatField()
    token = CharField()
    option_type = CharField()
    exit_time = DateTimeField(null=True)
    exit_order_id = CharField(null=True)
    exit_price = FloatField(null=True)
    tradingsymbol = CharField()
    quantity = IntegerField()
    status = CharField()  # e.g. "OPEN", "CLOSED"
    entry_color = CharField()
    exit_color = CharField(null=True)
    re_entry_order_id = CharField(null=True)
    remark = CharField(null=True)

    class Meta:
        database = db
        
def insert_holding(entry_order_id, entry_price, entry_time, tradingsymbol, token, option_type, entry_color, remark, quantity, status="OPEN"):
    return Holdings.create(
        entry_order_id=entry_order_id,
        entry_price=entry_price,
        entry_time=entry_time,
        tradingsymbol=tradingsymbol,
        token=token,
        status=status,
        option_type=option_type,
        entry_color = entry_color,
        remark = remark,
        quantity=quantity
    
    )
    
def update_holding_exit(entry_order_id, exit_order_id, exit_price, exit_time, exit_color,status):
    query = Holdings.update(
        exit_order_id=exit_order_id,
        exit_price=exit_price,
        exit_time=exit_time,
        exit_color = exit_color,
        status=status,
    ).where(Holdings.entry_order_id == entry_order_id)
    return query.execute()

def update_holdings_reentry_order_id(entry_order_id, re_entry_order_id,remark):
    query = Holdings.update(
        re_entry_order_id = re_entry_order_id,
        remark = remark
        ).where(Holdings.entry_order_id == entry_order_id)
    return query.execute()


def fetch_model_df(model):
    """Fetches all records from a Peewee model and returns a DataFrame."""
    try:
        query = model.select().dicts()
        data = list(query)
        if data:
            return pd.DataFrame(data)
        else:
            return pd.DataFrame()  # Empty DataFrame if no data
    except Exception as e:
        print(f"Error fetching data from {model.__name__}: {e}")
        return pd.DataFrame()

class UserInfo(Model):
    username = CharField(max_length=255, null=True)

    class Meta:
        database = db

## Config Table 
class StateConfig(Model):
    equity_changed = BooleanField(default=False)
    script_started = BooleanField(default=True)
    paper_trade = BooleanField(default=True)
    limit_paper_trade = BooleanField(default=True)
    date = CharField()
    trading_end_time = CharField()
    trading_broker = CharField(default='flattrade')
    no_of_trades = IntegerField()
    user_verify = BooleanField(default=False)
    class Meta:
        database = db


## Save Equity Table 
class EquityConfig(Model):
    equity = CharField(unique=True)  # e.g., "BSE", "OIL"
    symbol = CharField()
    lot_multiplier = IntegerField()
    entry_condition = CharField(default='0')
    trade_enable = BooleanField(default=False)
    target_points = FloatField(default=0)
    sl_points = FloatField(default=25)
    reentry = BooleanField(default=True)
    token = CharField(null=True)
    tick_size = FloatField(null=True)
    expiry = CharField(null=True)
    lot_size = IntegerField(null=True)
    no_of_trades = IntegerField(default=0)
    first_entry = BooleanField(default=False)
    previous_order = CharField(null=True)
    exchange = CharField(null=True)

    class Meta:
        database = db


def read_state_config(return_df = True):
    try:
        query = f"""
        SELECT *
        FROM Configurations ORDER BY ID;
        """
        last_entry = db.execute_sql(query)
        data =  last_entry.fetchall()
        if return_df:
            column_names = [desc[0] for desc in last_entry.description]
            data = pd.DataFrame(data, columns=column_names)
    except:
        return None
    return data

def table_exists(db, table_name):
    """
    Check if a table exists in SQLite or PostgreSQL using Peewee's db object.
    """
    if isinstance(db, PostgresqlDatabase):
        query = """
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' AND table_name = %s;
        """
        params = (table_name,)
    elif isinstance(db, SqliteDatabase):
        query = """
            SELECT name 
            FROM sqlite_master 
            WHERE type='table' AND name = ?;
        """
        params = (table_name,)
    else:
        raise NotImplementedError("Unsupported database type.")

    try:
        cursor = db.execute_sql(query, params)
        return cursor.fetchone() is not None
    except Exception as e:
        print(f"Error checking table existence: {e}")
        return False
    

def update_state_config(equity_changed=None, script_started=None, paper_trade=None, date=None,
                        trading_end_time=None, no_of_trades=None, trading_broker=None,user_verify=None,limit_paper_trade=None):
    # if not table_exists(db, "stateconfig"):
    #     db.create_tables([StateConfig,Holdings,MainData,UserInfo])

    # Check if row with id = 1 exists
    cursor = db.execute_sql("SELECT COUNT(*) FROM stateconfig WHERE id = 1;")
    row = cursor.fetchone()

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    if row[0] == 0:
        insert_query = """
            INSERT INTO stateconfig (
                id, equity_changed, script_started, paper_trade,
                date, trading_end_time,
                no_of_trades, trading_broker,user_verify,limit_paper_trade
            )
            VALUES (1, %s, %s, %s, %s, %s, %s, %s,%s,%s)
        """
        db.execute_sql(insert_query, (
            'TRUE' if equity_changed else 'FALSE',
            'TRUE' if script_started else 'FALSE',
            'TRUE' if paper_trade else 'FALSE',
            now_str,
            trading_end_time or "15:15:00",
            no_of_trades if no_of_trades is not None else 2,
            trading_broker or 'flattrade',
            user_verify or False,
            'TRUE' if limit_paper_trade else 'FALSE'
        ))
    else:
        query = "UPDATE stateconfig SET "
        updates = []

        if equity_changed is not None:
            updates.append(f"equity_changed = {'TRUE' if equity_changed else 'FALSE'}")
        if script_started is not None:
            updates.append(f"script_started = {'TRUE' if script_started else 'FALSE'}")
        if paper_trade is not None:
            updates.append(f"paper_trade = {'TRUE' if paper_trade else 'FALSE'}")
        if date is not None:
            updates.append(f"date = '{now_str}'")
        if trading_end_time is not None:
            updates.append(f"trading_end_time = '{trading_end_time}'")
        if no_of_trades is not None:
            updates.append(f"no_of_trades = {no_of_trades}")
        if trading_broker is not None:
            updates.append(f"trading_broker = '{trading_broker}'")
        if user_verify is not None:
            updates.append(f"user_verify = '{user_verify}'")
        if limit_paper_trade is not None:
            updates.append(f"limit_paper_trade = '{limit_paper_trade}'")

        if updates:
            query += ", ".join(updates) + " WHERE id = 1;"
            db.execute_sql(query)



def read_config(return_df = True):
    try:
        query = f"""
        SELECT *
        FROM equityconfig ORDER BY ID;
        """
        last_entry = db.execute_sql(query)
        data =  last_entry.fetchall()
        if return_df:
            column_names = [desc[0] for desc in last_entry.description]
            data = pd.DataFrame(data, columns=column_names)
    except:
        return pd.DataFrame({})
    return data

def update_equity_config(equity, **kwargs):
    """
    Update or create an EquityConfig by `equity`.
    
    Parameters:
        equity (str): The unique equity name to identify the record.
        kwargs: Other fields to update, e.g., symbol='OILUSD', lot_multiplier=1, etc.

    Example usage:
        update_equity_config(
            equity="OIL",
            symbol="OILUSD",
            lot_multiplier=1,
            target_points=10.5,
            sl_points=5.0,
            trade_enable=True
        )
    """
    if not table_exists(db, "equityconfig"):
        db.create_tables([EquityConfig])

    try:
        # Try fetching existing config by unique equity field
        config = EquityConfig.get(EquityConfig.equity == equity)
        update_fields = {k: v for k, v in kwargs.items() if hasattr(EquityConfig, k)}
        if update_fields:
            query = EquityConfig.update(update_fields).where(EquityConfig.equity == equity)
            query.execute()
    except DoesNotExist:
        # Insert new record if it doesn't exist
        fields = kwargs.copy()
        fields["equity"] = equity
        EquityConfig.create(**fields)

def remove_equity_config(equity):
    """
    Delete the EquityConfig entry with the given equity name.

    Args:
        equity (str): The unique equity identifier to delete.
    """
    if not table_exists(db, "equityconfig"):
        print("EquityConfig table does not exist.")
        return

    try:
        config = EquityConfig.get(EquityConfig.equity == equity)
        config.delete_instance()
        Holdings.delete().where(Holdings.equity == equity).execute()
        print(f"EquityConfig for '{equity}' has been removed.")
    except DoesNotExist:
        print(f"No EquityConfig found for equity '{equity}'.")



def get_table_with_table_name(table_name, return_df=False):

    try:
        if table_exists(db, table_name):
            query = f" SELECT * FROM {table_name};"
            last_entry = db.execute_sql(query)
            data =  last_entry.fetchall()
            if return_df:
                column_names = [desc[0] for desc in last_entry.description]
                data = pd.DataFrame(data, columns=column_names)
    except:
        if return_df:
            return pd.DataFrame({})
        else:
            return {}
    return data



def save_username(username_value):
    db.create_tables([UserInfo], safe=True)
    UserInfo.insert(id=1, username=username_value).on_conflict(
        conflict_target=[UserInfo.id],
        update={UserInfo.username: username_value}
    ).execute()
    

db.create_tables([UserInfo], safe=True)
db.create_tables([Holdings],safe=True)
if __name__ == "__main__":
    drop_all_tables()
    pass

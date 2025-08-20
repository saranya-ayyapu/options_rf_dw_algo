import os




DEFAULT_CONFIG = {
    "emulation": True,
    "trading_broker": "flattrade",
    "equity_name":"NIFTY",
    
    
}

LOT_SIZE_DICT = {
    "NIFTY": 75,
    "BANKNIFTY": 30,
    "FINNIFTY": 65,
    "MIDCPNIFTY": 120,
    "SENSEX": 20,
}

DEFAULT_Login_CONFIG = {
            "userid": "",
            "password": "",
            "twoFAKey": "",
            "vendor_code": "",
            "api_secret": "",
            "api_key":"",
            "imei": "IMEI_RANDOM_123"
            }

DEFAULT_REGISTER_CONFIG = {
            "name":"",
            "contact_no":"",
            "email_id":"",
            "user_broker":"",
            "user_id":"",
            }



EDITABLE_LOGIN_FIELD_LIST = [
    "userid",
    "password",
    "twoFAKey",
    "vendor_code",
    "api_secret" ,
    "imei" ,
    "api_key"
]

EDITABLE_REGISTER_FIELD_LIST = [
    "name",
    "contact_no",
    "email_id",
    "user_broker",
    "user_id",
]

EDITABLE_MAIN_WINDOW_FIELD_LIST = [
    "equity_name",
    "emulation"
    # "target_points",
    
    # "quantity",
    # "sl_type",
    # "target_type"
]


PROJECT_DIR = os.path.dirname(__file__).replace("utilities", "")

MAIN_WINDOW_UI_PATH = os.path.join(PROJECT_DIR, "dashboard", "ui", "main_window.ui")
CONFIG_DIALOG_UI_PATH = os.path.join(PROJECT_DIR, "settings", "ui", "config.ui")

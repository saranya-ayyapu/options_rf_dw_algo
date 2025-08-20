import json
import pyotp
import requests
import hashlib
from urllib.parse import urlparse, parse_qs
import cryptography.fernet
import base64
import os
import time
from loguru import logger
from datetime import date, datetime, timedelta
from loguru import logger
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from NorenRestApiPy.NorenApi import NorenApi

nifty_index_token = '26000'
banknifty_index_token = '26009'
nifty_strike_difference = 50
banknifty_strike_difference = 100





todays_date = date.today()
log_directory_path = f"_logs/{todays_date}"
timestamp_format = "%d-%m-%Y %H:%M:%S"

def get_timestamp(dt):
    return dt.strftime("%d-%m-%Y %H:%M:%S")

verify_request = True # Set to False if you want to disable SSL verification

def get_log_filename(file):
  filename = os.path.basename(file)
  base, ext = os.path.splitext(filename)
  return os.path.join(log_directory_path, base+"_{time}.log")



class FlatTradeApiPy(NorenApi):
    def __init__(self, cred={}, token_data={}):
        self.root_url = 'https://piconnect.flattrade.in/PiConnectTP/'
        NorenApi.__init__(self, host=self.root_url, websocket='wss://piconnect.flattrade.in/PiConnectWSTp/')

        self.cred = cred
        self.token_invalid = True
        if token_data:
            # Step 2: Extract encoded key and token
            encoded_key = token_data["key"]
            encoded_token = token_data["usertoken"]
            # Step 3: Decode both from Base64
            key = base64.b64decode(encoded_key)
            encrypted_token = base64.b64decode(encoded_token)
            # Step 4: Decrypt the token
            cipher = cryptography.fernet.Fernet(key)
            decrypted_token = cipher.decrypt(encrypted_token).decode()
            
            token_data["usertoken"] = decrypted_token

            self.set_session(token_data["userid"], token_data["password"], token_data["usertoken"])
            self.token_invalid = not self.get_user_details(token_data["userid"], token_data["usertoken"])
            logger.debug(f"Existing Token Valid Status = {not self.token_invalid}")

        if self.token_invalid:
            # Generate new token if invalid
            self.refresh_token(cred)

    def refresh_token(self, cred):
        if not cred:
            raise ValueError("Credentials are required to generate a new token.")

        new_token = self._generate_new_token()

        logger.debug(f"{new_token=}")
        
        if new_token:
            

            key = cryptography.fernet.Fernet.generate_key() 
            cipher = cryptography.fernet.Fernet(key)
            encrypted_token =  cipher.encrypt(new_token.encode())
            key = base64.b64encode(key).decode('utf-8')
            encoded_token = base64.b64encode(encrypted_token).decode('utf-8')

            token_data = {
                "userid": cred["userid"],
                "password": cred["password"],
                "usertoken":encoded_token,
                "key":key,
                "generated_at": str(datetime.now())
            }

            with open(token_file, "w") as f:
                    json.dump(token_data, f, indent=4)

            self.set_session(cred["userid"], token_data["password"], new_token)
            logger.critical(f"Token expired! Generated new user token for {cred['userid']}.")
            self.get_user_details(token_data["userid"], new_token)
            self.token_invalid = False
        else:
            logger.error(f"Failed to generate token for account {cred['userid']}.")


    



    def _generate_new_token(self):
        try:
            APIKEY = self.cred.get("api_key")
            secretKey = self.cred.get("api_secret")
            totp_key = self.cred.get("twoFAKey")
            password = self.cred.get("password")
            userid = self.cred.get("userid")

            if not all([APIKEY, secretKey, totp_key, password, userid]):
                logger.critical("Error: Missing credentials.")
                return None

            headerJson = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/99.0.4844.74 Safari/537.36",
                "Referer": "https://auth.flattrade.in/",
            }

            ses = requests.Session()
            sesUrl = 'https://authapi.flattrade.in/auth/session'
            passwordEncrypted = hashlib.sha256(password.encode()).hexdigest()

            # Step 1: Get Session ID
            try:
                res_pin = ses.post(sesUrl, headers=headerJson)
                res_pin.raise_for_status()
                sid = res_pin.text
                logger.info(f'SID: {sid}')
            except requests.RequestException as e:
                logger.error(f"Error getting session ID: {e}")
                return None

            # Step 2: Authenticate User
            url2 = 'https://authapi.flattrade.in/ftauth'
            payload = {
                "UserName": userid,
                "Password": passwordEncrypted,
                "PAN_DOB": pyotp.TOTP(totp_key).now(),
                "App": "", "ClientID": "", "Key": "",
                "APIKey": APIKEY,
                "Sid": sid,
                "Override": "Y",
                "Source": "AUTHPAGE"
            }

            try:
                res2 = ses.post(url2, json=payload)
                res2.raise_for_status()
                reqcodeRes = res2.json()
                print(reqcodeRes)
            except requests.RequestException as e:
                print(f"Error in authentication request: {e}")
                return None
            except ValueError:
                print("Error: Failed to parse JSON response from authentication request.")
                return None

            # Step 3: Extract Request Code
            try:
                parsed = urlparse(reqcodeRes['RedirectURL'])
                reqCode = parse_qs(parsed.query)['code'][0]
            except (KeyError, IndexError) as e:
                print(f"Error extracting request code: {e}")
                return None

            # Step 4: Generate API Secret & Request Token
            api_secret = hashlib.sha256((APIKEY + reqCode + secretKey).encode()).hexdigest()
            payload = {"api_key": APIKEY, "request_code": reqCode, "api_secret": api_secret}
            url3 = 'https://authapi.flattrade.in/trade/apitoken'

            try:
                res3 = ses.post(url3, json=payload)
                res3.raise_for_status()
                token = res3.json().get('token')
                if not token:
                    print("Error: No token received.")
                    return None
            except requests.RequestException as e:
                print(f"Error requesting API token: {e}")
                return None
            except ValueError:
                print("Error: Failed to parse JSON response from token request.")
                return None

            return token

        except Exception as e:
            print(f"Unexpected error: {e}")
            return None

    

    def get_user_details(self, username, susertoken):
        url = f"{self.root_url}/UserDetails"
        payload = 'jData=' + json.dumps({"uid": username}) + f'&jKey={susertoken}'
        response = requests.post(url, data=payload, verify=verify_request)
        if response.status_code != 200:
            return None
        resDict = response.json()

        if resDict.get('stat') == 'Ok':
            logger.warning(f'''ID = {resDict.get('uid', 'N/A')} username = {resDict.get('uname', 'N/A')}''')
        return resDict if resDict.get('stat') == 'Ok' else None
    



if __name__ == "__main__":

    # creds = {"api_key": "", "api_secret": "", "password": "", "twoFAKey": "", "userid": ""}
    # token_dat = {"userid": "", "password": "", "usertoken": "", "key": "", "generated_at": ""}
    logger.add(get_log_filename(__file__))

   

    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # BASE_DIR = os.path.join(BASE_DIR,"ltp_range")
    cred_file = os.path.join(BASE_DIR, "cred.json")
    token_file = os.path.join(BASE_DIR, "token.json")

    with open(cred_file, "r") as file:
        creds = json.load(file)


    if os.path.exists(token_file):
        with open(token_file, "r") as f:
            token_data = json.load(f)
    else:
        token_data = {}
    logger.info(f"existing_token_data = {token_data}")



    while True:
        api = FlatTradeApiPy(cred=creds, token_data=token_data)

        if api.token_invalid:
            logger.critical("❌ Token generation failed. Retrying in 5 seconds...")
            time.sleep(5)
        else:
            logger.success("✅ Token generated successfully.")
            os._exit(1)
import os
import pickle
import json
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials

class GmailAuth:
    SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
    
    def __init__(self, credentials_file='credentials.json', token_file='token.pickle'):
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.creds = None
    
    def authenticate(self):
        """Complete OAuth2 flow and return credentials"""
        # Check if credentials file exists
        if not os.path.exists(self.credentials_file):
            raise FileNotFoundError(f"Credentials file '{self.credentials_file}' not found. "
                                  "Please download it from Google Cloud Console.")
        
        # Load existing token if available
        if os.path.exists(self.token_file):
            print("📁 Found existing token file...")
            try:
                with open(self.token_file, 'rb') as token:
                    self.creds = pickle.load(token)
            except Exception as e:
                print(f"⚠️ Error loading token file: {e}")
                self.creds = None
        
        # Check if credentials are valid
        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                print("🔄 Refreshing expired token...")
                try:
                    self.creds.refresh(Request())
                except Exception as e:
                    print(f"❌ Failed to refresh token: {e}")
                    self.creds = None
            
            # If still no valid creds, start OAuth flow
            if not self.creds:
                print("🔐 Starting new OAuth2 flow...")
                print("A browser window will open - please log in and authorize the app")
                
                try:
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.credentials_file, self.SCOPES)
                    self.creds = flow.run_local_server(port=0)
                except Exception as e:
                    print(f"❌ OAuth flow failed: {e}")
                    raise
            
            # Save credentials for future use
            print("💾 Saving credentials for future use...")
            try:
                with open(self.token_file, 'wb') as token:
                    pickle.dump(self.creds, token)
            except Exception as e:
                print(f"⚠️ Warning: Could not save token file: {e}")
        
        print("✅ Authentication successful!")
        return self.creds

class Config:
    """Configuration class for the Nodus project"""
    
    def __init__(self):
        # Use environment variables if set, else fallback to defaults
        weaviate_url = os.environ.get("WEAVIATE_URL", "fcagsjdatn6zqnekxqfm2a.c0.asia-southeast1.gcp.weaviate.cloud")
        weaviate_api_key = os.environ.get("WEAVIATE_API_KEY", "L25TZzZDTlFyY2NUU0xDQV9wMldpbGRYVUtoTStkM0xmRkxoaXVTU0o2Z0tCWlJjajQvd3FCMHh5UCtVPV92MjAw")
        self.weaviate_config = {
            "cluster_url": weaviate_url,
            "api_key": weaviate_api_key
        }
        self.gmail_token = None
        self.instagram_credentials = None
        self.gmail_auth = GmailAuth()
        
        self.nostr_config = {
            "relays": [
                "wss://relay.damus.io",
                "wss://nos.lol",
                "wss://relay.nostr.band"
            ],
            "keys_file": "nostr_keys.json"
        }
    
    def get_gmail_credentials(self):
        """Get Gmail OAuth credentials"""
        return self.gmail_auth.authenticate()
    
    def set_gmail_token(self, token):
        """Set Gmail token"""
        self.gmail_token = token
    
    def set_instagram_credentials(self, username, password):
        """Set Instagram credentials"""
        self.instagram_credentials = {
            "username": username,
            "password": password
        }
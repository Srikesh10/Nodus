import base64
import time
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from datetime import datetime, timedelta
from nodus_pod import NodusPod
from config import GmailAuth

class GmailIngestor:
    def __init__(self, nodus_pod: NodusPod):
        self.pod = nodus_pod
        self.service = None
        self.auth = GmailAuth()

    def authenticate(self):
        """Simplified authentication using our OAuth helper"""
        try:
            creds = self.auth.authenticate()
            self.service = build('gmail', 'v1', credentials=creds)
            print("📧 Gmail API service initialized")
        except Exception as e:
            print(f"❌ Authentication failed: {e}")
            raise

    def _parse_email(self, message) -> dict:
        """Extract relevant data from raw email"""
        try:
            payload = message['payload']
            headers = {h['name']: h['value'] for h in payload.get('headers', [])}
            
            body = ""
            # Handle multipart messages
            if 'parts' in payload:
                for part in payload['parts']:
                    if part['mimeType'] == 'text/plain' and 'data' in part.get('body', {}):
                        try:
                            body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
                            break
                        except Exception:
                            continue
            # Handle single part messages
            elif payload['mimeType'] == 'text/plain' and 'data' in payload.get('body', {}):
                try:
                    body = base64.urlsafe_b64decode(payload['body']['data']).decode('utf-8')
                except Exception:
                    body = "Could not decode email body"
            
            subject = headers.get('Subject', 'No Subject')
            sender = headers.get('From', 'Unknown Sender')
            date_header = headers.get('Date', '')
            
            # Parse timestamp
            timestamp = datetime.fromtimestamp(
                int(message['internalDate'])/1000
            ).strftime('%Y-%m-%dT%H:%M:%S.%fZ')
            
            return {
                "content": f"Subject: {subject}\n\nFrom: {sender}\n\nDate: {date_header}\n\n{body}",
                "source": "gmail",
                "timestamp": timestamp,
                "owner": "user@nodus.com",
                "email_id": message['id']
            }
        except Exception as e:
            print(f"⚠️ Error parsing email {message.get('id', 'unknown')}: {e}")
            return None

    def ingest_recent_emails(self, days: int = 7, max_results: int = 10):
        """Batch import emails from last N days"""
        if not self.service:
            raise ValueError("Gmail service not authenticated. Call authenticate() first.")
        
        print(f"📥 Fetching emails from last {days} days (max {max_results})...")
        
        cutoff_date = datetime.now() - timedelta(days=days)
        date_string = cutoff_date.strftime('%Y/%m/%d')
        
        try:
            # Fetch message list
            results = self.service.users().messages().list(
                userId='me',
                maxResults=max_results,
                q=f"after:{date_string}"
            ).execute()
            
            messages = results.get('messages', [])
            print(f"Found {len(messages)} emails to process")
            
            if not messages:
                print("No emails found in the specified time range")
                return
            
            successful = 0
            for i, msg in enumerate(messages, 1):
                try:
                    print(f"Processing email {i}/{len(messages)}...")
                    
                    # Fetch full message
                    message = self.service.users().messages().get(
                        userId='me',
                        id=msg['id'],
                        format='full'
                    ).execute()
                    
                    # Parse and store
                    email_data = self._parse_email(message)
                    if email_data:
                        self.pod.insert_data_object("UserData", email_data)
                        successful += 1
                        print(f"✅ Email {i} ingested successfully")
                    else:
                        print(f"⚠️ Skipped email {i} due to parsing error")
                    
                    # Small delay to avoid rate limiting
                    time.sleep(0.1)
                    
                except HttpError as e:
                    print(f"❌ Gmail API error for email {i}: {e}")
                except Exception as e:
                    print(f"❌ Failed to process email {i}: {str(e)}")
            
            print(f"\n🎉 Ingestion complete! {successful}/{len(messages)} emails processed")
            
        except HttpError as e:
            print(f"❌ Gmail API error: {e}")
        except Exception as e:
            print(f"❌ Failed to fetch emails: {str(e)}")

    def test_connection(self):
        """Test if we can connect to Gmail API"""
        if not self.service:
            raise ValueError("Not authenticated")
        
        try:
            profile = self.service.users().getProfile(userId='me').execute()
            print(f"✅ Connected to Gmail account: {profile['emailAddress']}")
            print(f"📊 Total messages: {profile['messagesTotal']}")
            return True
        except Exception as e:
            print(f"❌ Connection test failed: {e}")
            return False

    def close(self):
        """Properly close the Gmail service connection"""
        if self.service:
            try:
                # Close the underlying HTTP connection
                if hasattr(self.service, '_http') and hasattr(self.service._http, 'close'):
                    self.service._http.close()
                # Also try to close the httplib2 connection if it exists
                if hasattr(self.service, '_http') and hasattr(self.service._http, 'connections'):
                    for conn in self.service._http.connections.values():
                        if hasattr(conn, 'close'):
                            conn.close()
                print("📧 Gmail service connection closed")
            except Exception as e:
                print(f"⚠️  Warning during Gmail cleanup: {e}")
            finally:
                self.service = None

    def __enter__(self):
        """Context manager entry"""
        self.authenticate()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit with proper cleanup"""
        self.close()
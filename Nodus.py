# updated_nodus_pod.py
"""
Updated Nodus Pod with Nostr/NIP-05 Authentication
Multi-user system with proper identity isolation
"""

import weaviate
import weaviate.classes as wvc
from weaviate.auth import AuthApiKey
from weaviate.classes.config import Property, DataType, Configure
from weaviate.classes.query import Filter
from datetime import datetime
from typing import List, Dict, Optional
import warnings
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer
from Nostr import NostrAuthenticator, NostrIdentity
from pynostr.key import PrivateKey

# Suppress deprecation warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

# Add test mode for demo purposes
def generate_test_keys():
    """Generate test Nostr keys for demonstration"""
    private_key = PrivateKey()
    public_key = private_key.public_key
    return {
        "private_key": private_key.hex(),
        "public_key": public_key.hex(),
        "nip05_id": f"demo@{public_key.hex()[:8]}.test"
    }

# --------------------------
# 1. Updated Data Models
# --------------------------

class DataProperty(BaseModel):
    """Blueprint for individual data properties"""
    name: str
    data_type: str = Field(alias="dataType")
    description: Optional[str] = None
    index_filterable: bool = Field(default=False, alias="indexFilterable")

class CollectionSchema(BaseModel):
    """Class-level schema definition"""
    class_name: str = Field(alias="className")
    description: str
    properties: List[DataProperty]
    vectorizer: str = "text2vec-transformers"

class DataObject(BaseModel):
    """Object-level instance with authenticated owner"""
    content: str
    source: str
    timestamp: str
    owner: str  # Now uses verified NIP-05 identifier
    owner_pubkey: str  # Added for additional verification

# --------------------------
# 2. Authenticated Nodus Pod Class
# --------------------------

class AuthenticatedNodusPod:
    """Multi-user Nodus Pod with Nostr authentication"""
    
    def __init__(self, cluster_url: str, api_key: str, test_mode: bool = False):
        """Initialize with authentication system"""
        self.cluster_url = cluster_url
        self.api_key = api_key
        self.client = None
        self.client_version = "v4"
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        
        # Authentication system
        self.authenticator = NostrAuthenticator(test_mode=test_mode)
        self.current_identity: Optional[NostrIdentity] = None
        
        # Updated schema with owner verification
        self.schemas = {
            "UserData": CollectionSchema(
                className="UserData",
                description="Multi-user personal data with Nostr authentication",
                properties=[
                    DataProperty(
                        name="content",
                        dataType="text",
                        description="Original content body"
                    ),
                    DataProperty(
                        name="source",
                        dataType="text",
                        description="Data origin: gmail|instagram|maps|etc",
                        indexFilterable=True
                    ),
                    DataProperty(
                        name="timestamp",
                        dataType="date",
                        description="When the data was created",
                        indexFilterable=True
                    ),
                    DataProperty(
                        name="owner",
                        dataType="text",
                        description="NIP-05 identifier (verified)",
                        indexFilterable=True
                    ),
                    DataProperty(
                        name="owner_pubkey",
                        dataType="text",
                        description="Nostr public key of owner",
                        indexFilterable=True
                    )
                ]
            )
        }
    
    def authenticate(self) -> bool:
        """Authenticate user with Nostr/NIP-05"""
        print("\n🔐 Authentication required to access your Nodus Pod")
        identity = self.authenticator.authenticate_interactive()
        
        if identity:
            self.current_identity = identity
            print(f"✅ Authenticated as: {identity.nip05_id}")
            return True
        else:
            print("❌ Authentication failed")
            return False
    
    def authenticate_with_key(self, private_key_hex: str, nip05_id: str) -> bool:
        """Authenticate with provided credentials (for programmatic use)"""
        identity = self.authenticator.authenticate_with_private_key(private_key_hex, nip05_id)
        
        if identity:
            self.current_identity = identity
            return True
        return False
    
    def require_auth(self):
        """Decorator/helper to ensure user is authenticated"""
        if not self.current_identity or not self.current_identity.verified:
            raise PermissionError("Authentication required. Please authenticate first.")
    
    def get_current_owner(self) -> str:
        """Get current authenticated user's NIP-05 identifier"""
        self.require_auth()
        return self.current_identity.nip05_id
    
    def get_current_pubkey(self) -> str:
        """Get current authenticated user's public key"""
        self.require_auth()
        return self.current_identity.pubkey
    
    def connect(self):
        """Establish connection to Weaviate"""
        try:
            self.client = weaviate.connect_to_weaviate_cloud(
                cluster_url=f"https://{self.cluster_url}",
                auth_credentials=AuthApiKey(self.api_key),
                skip_init_checks=True,
                additional_config=wvc.init.AdditionalConfig(
                    timeout=wvc.init.Timeout(init=30)
                )
            )
            print("🔗 Connected to Weaviate cluster")
        except Exception as e:
            raise Exception(f"Failed to connect to Weaviate: {e}")
        return self.client
    
    def vectorize_text(self, text: str) -> List[float]:
        """Convert text to vector"""
        if not text or not isinstance(text, str):
            text = ""
        
        try:
            return self.embedding_model.encode(text).tolist()
        except Exception as e:
            print(f"⚠️  Vectorization failed: {e}")
            return [0.0] * 384
    
    def ensure_collection_exists(self, collection_name: str) -> bool:
        """Create collection if it doesn't exist"""
        if not self.client.collections.exists(collection_name):
            schema = self.schemas[collection_name]
            
            properties = []
            for prop in schema.properties:
                if prop.data_type == "text":
                    data_type = DataType.TEXT
                elif prop.data_type == "date":
                    data_type = DataType.DATE
                elif prop.data_type == "number[]":
                    data_type = DataType.NUMBER_ARRAY
                else:
                    data_type = DataType.TEXT
                
                properties.append(Property(
                    name=prop.name,
                    data_type=data_type,
                    index_filterable=prop.index_filterable
                ))
            
            # Use vectorizer 'none' since we provide our own vectors
            self.client.collections.create(
                name=schema.class_name,
                properties=properties,
                vectorizer_config=Configure.Vectorizer.none(),
                description=schema.description
            )
            print(f"✅ Created collection: {collection_name}")
            return True
        return False
    
    def insert_data_object(self, collection_name: str, data: Dict) -> str:
        """Insert data object for authenticated user only"""
        self.require_auth()
        
        # Automatically set owner information
        data["owner"] = self.get_current_owner()
        data["owner_pubkey"] = self.get_current_pubkey()
        
        self.ensure_collection_exists(collection_name)
        validated = DataObject(**data)
        vector = self.vectorize_text(validated.content)
        
        collection = self.client.collections.get(collection_name)
        uuid = collection.data.insert(
            properties=validated.dict(),
            vector=vector
        )
        
        print(f"📝 Data inserted for {self.get_current_owner()}")
        return str(uuid)
    
    def search_data(self, collection_name: str, query: str = "", limit: int = 10):
        """Search data for authenticated user only"""
        self.require_auth()
        
        owner = self.get_current_owner()
        query_vector = self.vectorize_text(query) if query else None
        
        collection = self.client.collections.get(collection_name)
        
        # Always filter by owner for data isolation
        owner_filter = Filter.by_property("owner").equal(owner)
        
        try:
            if query and query_vector:
                results = collection.query.hybrid(
                    query=query,
                    vector=query_vector,
                    limit=limit,
                    filters=owner_filter
                )
            elif query_vector:
                results = collection.query.near_vector(
                    near_vector=query_vector,
                    limit=limit,
                    filters=owner_filter
                )
            else:
                results = collection.query.fetch_objects(
                    limit=limit,
                    filters=owner_filter
                )
            
            print(f"🔍 Search completed for {owner}")
            return results
            
        except Exception as e:
            print(f"⚠️  Search failed: {e}")
            return self._empty_response()
    
    def get_user_data_stats(self) -> Dict:
        """Get statistics about current user's data"""
        self.require_auth()
        
        owner = self.get_current_owner()
        results = self.search_data("UserData", limit=1000)
        
        if not results.objects:
            return {
                "total_objects": 0,
                "sources": {},
                "owner": owner
            }
        
        # Analyze data
        source_counts = {}
        for obj in results.objects:
            source = obj.properties.get('source', 'Unknown')
            source_counts[source] = source_counts.get(source, 0) + 1
        
        return {
            "total_objects": len(results.objects),
            "sources": source_counts,
            "owner": owner,
            "pubkey": self.get_current_pubkey()[:16] + "..."
        }
    
    def _empty_response(self):
        """Return empty response object"""
        class EmptyResponse:
            def __init__(self):
                self.objects = []
        return EmptyResponse()
    
    def logout(self):
        """Logout current user"""
        if self.current_identity:
            print(f"👋 Logging out {self.current_identity.nip05_id}")
            self.current_identity = None
            self.authenticator.logout()
    
    def get_client_info(self):
        """Get client information"""
        auth_info = ""
        if self.current_identity:
            auth_info = f" | Authenticated as: {self.current_identity.nip05_id}"
        
        try:
            if hasattr(self.client, 'get_meta'):
                meta = self.client.get_meta()
                return f"Weaviate version: {meta.get('version', 'unknown')}{auth_info}"
            else:
                return f"Client version: {self.client_version}{auth_info}"
        except:
            return f"Client version: {self.client_version}{auth_info}"
    
    def __enter__(self):
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            try:
                if hasattr(self.client, 'close'):
                    self.client.close()
            except:
                pass

# --------------------------
# 3. Updated Gmail Ingestor
# --------------------------

class AuthenticatedGmailIngestor:
    """Gmail ingestor that works with authenticated Nodus Pod"""
    
    def __init__(self, authenticated_pod: AuthenticatedNodusPod):
        self.pod = authenticated_pod
        self.service = None
        
        # Import here to avoid circular imports
        from Config import GmailAuth
        self.auth = GmailAuth()
    
    def authenticate_gmail(self):
        """Authenticate with Gmail API"""
        try:
            from googleapiclient.discovery import build
            creds = self.auth.authenticate()
            self.service = build('gmail', 'v1', credentials=creds)
            print("📧 Gmail API service initialized")
        except Exception as e:
            print(f"❌ Gmail authentication failed: {e}")
            raise
    
    def ingest_recent_emails(self, days: int = 7, max_results: int = 10):
        """Ingest emails for the authenticated user"""
        # Ensure both Nodus and Gmail are authenticated
        self.pod.require_auth()
        
        if not self.service:
            raise ValueError("Gmail service not authenticated")
        
        print(f"📥 Ingesting emails for {self.pod.get_current_owner()}...")
        
        # [Gmail ingestion logic remains the same, but now uses authenticated owner]
        from datetime import timedelta
        import base64
        
        cutoff_date = datetime.now() - timedelta(days=days)
        date_string = cutoff_date.strftime('%Y/%m/%d')
        
        try:
            results = self.service.users().messages().list(
                userId='me',
                maxResults=max_results,
                q=f"after:{date_string}"
            ).execute()
            
            messages = results.get('messages', [])
            print(f"Found {len(messages)} emails to process")
            
            successful = 0
            for i, msg in enumerate(messages, 1):
                try:
                    message = self.service.users().messages().get(
                        userId='me',
                        id=msg['id'],
                        format='full'
                    ).execute()
                    
                    email_data = self._parse_email(message)
                    if email_data:
                        # Owner info is automatically added by the pod
                        self.pod.insert_data_object("UserData", email_data)
                        successful += 1
                        print(f"✅ Email {i} ingested successfully")
                    
                except Exception as e:
                    print(f"❌ Failed to process email {i}: {e}")
            
            print(f"\n🎉 Ingestion complete! {successful}/{len(messages)} emails processed")
            
        except Exception as e:
            print(f"❌ Gmail ingestion failed: {e}")
    
    def _parse_email(self, message) -> dict:
        """Parse email message (same as before, but without owner field)"""
        try:
            payload = message['payload']
            headers = {h['name']: h['value'] for h in payload.get('headers', [])}
            
            body = ""
            if 'parts' in payload:
                for part in payload['parts']:
                    if part['mimeType'] == 'text/plain' and 'data' in part.get('body', {}):
                        try:
                            body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
                            break
                        except Exception:
                            continue
            elif payload['mimeType'] == 'text/plain' and 'data' in payload.get('body', {}):
                try:
                    body = base64.urlsafe_b64decode(payload['body']['data']).decode('utf-8')
                except Exception:
                    body = "Could not decode email body"
            
            subject = headers.get('Subject', 'No Subject')
            sender = headers.get('From', 'Unknown Sender')
            date_header = headers.get('Date', '')
            
            timestamp = datetime.fromtimestamp(
                int(message['internalDate'])/1000
            ).strftime('%Y-%m-%dT%H:%M:%S.%fZ')
            
            # Note: owner and owner_pubkey will be added automatically by the pod
            return {
                "content": f"Subject: {subject}\n\nFrom: {sender}\n\nDate: {date_header}\n\n{body}",
                "source": "gmail",
                "timestamp": timestamp,
                "email_id": message['id']
            }
        except Exception as e:
            print(f"⚠️ Error parsing email: {e}")
            return None
    
    def __enter__(self):
        self.authenticate_gmail()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.service:
            try:
                if hasattr(self.service, '_http') and hasattr(self.service._http, 'close'):
                    self.service._http.close()
            except:
                pass

# --------------------------
# 4. Example Usage
# --------------------------

if __name__ == "__main__":
    config = {
        "cluster_url": "q9wogcsqjsdctswgomzg.c0.asia-southeast1.gcp.weaviate.cloud",
        "api_key": "fxkyJ5ZhhsSFfR2tBQc8wEAYx6Jz5utKw7zN"
    }
    
    try:
        with AuthenticatedNodusPod(**config) as pod:
            # Authentication is required before any operations
            if not pod.authenticate():
                print("❌ Authentication failed, exiting")
                exit(1)
            
            print(f"✅ {pod.get_client_info()}")
            
            # Now all operations are tied to the authenticated user
            sample_data = {
                "content": "Test data for authenticated user",
                "source": "manual",
                "timestamp": datetime.now().strftime('%Y-%m-%dT%H:%M:%S.%fZ')
            }
            
            obj_id = pod.insert_data_object("UserData", sample_data)
            print(f"📝 Inserted object: {obj_id}")
            
            # Search only returns data for the authenticated user
            results = pod.search_data("UserData", query="test", limit=3)
            print(f"🔍 Found {len(results.objects)} results")
            
            # Get user stats
            stats = pod.get_user_data_stats()
            print(f"📊 User stats: {stats}")
            
    except Exception as e:
        print(f"🔥 Error: {e}")
        import traceback
        traceback.print_exc()
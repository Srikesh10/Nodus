# nostr_auth.py
"""
Nostr/NIP-05 Authentication System for Nodus Pod
Handles user identity verification and authentication using Nostr protocol
"""

import json
import requests
import time
import hashlib
import secrets
from typing import Optional, Dict, Tuple
from dataclasses import dataclass
from urllib.parse import urlparse
import re

# Using pynostr (the only one that worked for you)
from pynostr.event import Event
from pynostr.key import PrivateKey, PublicKey
from pynostr.message_type import ClientMessageType
from pynostr.filters import FiltersList, Filters
from pynostr.base_relay import RelayPolicy
from pynostr.relay_manager import RelayManager

@dataclass
class NostrIdentity:
    """Represents a verified Nostr identity"""
    nip05_id: str  # e.g., "john@nodus.com"
    pubkey: str    # Nostr public key (hex)
    name: str      # Display name
    verified: bool = False
    verified_at: Optional[float] = None

class NIP05Verifier:
    """Handles NIP-05 identity verification"""
    
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.cache = {}  # Simple in-memory cache
        self.cache_ttl = 3600  # 1 hour cache
    
    def parse_nip05(self, nip05_id: str) -> Tuple[str, str]:
        """Parse NIP-05 identifier into name and domain"""
        if '@' not in nip05_id:
            raise ValueError(f"Invalid NIP-05 format: {nip05_id}")
        
        name, domain = nip05_id.split('@', 1)
        if not name or not domain:
            raise ValueError(f"Invalid NIP-05 format: {nip05_id}")
        
        return name, domain
    
    def verify_nip05(self, nip05_id: str, pubkey: str) -> bool:
        """
        Verify NIP-05 identity by checking the well-known URL
        Returns True if the pubkey matches the one published at the domain
        """
        try:
            # Check cache first
            cache_key = f"{nip05_id}:{pubkey}"
            if cache_key in self.cache:
                cached_result, cached_time = self.cache[cache_key]
                if time.time() - cached_time < self.cache_ttl:
                    print(f"✅ Using cached NIP-05 verification for {nip05_id}")
                    return cached_result
            
            name, domain = self.parse_nip05(nip05_id)
            
            # Construct the well-known URL
            url = f"https://{domain}/.well-known/nostr.json?name={name}"
            print(f"🔍 Verifying NIP-05: {nip05_id} -> {url}")
            
            # Fetch the JSON
            response = requests.get(url, timeout=self.timeout)
            response.raise_for_status()
            
            data = response.json()
            
            # Check if the name exists and pubkey matches
            names = data.get('names', {})
            if name not in names:
                print(f"❌ Name '{name}' not found in NIP-05 response")
                return False
            
            published_pubkey = names[name]
            
            # Normalize pubkeys (remove 0x prefix if present)
            pubkey_clean = pubkey.lower().replace('0x', '')
            published_clean = published_pubkey.lower().replace('0x', '')
            
            verified = pubkey_clean == published_clean
            
            # Cache the result
            self.cache[cache_key] = (verified, time.time())
            
            if verified:
                print(f"✅ NIP-05 verification successful for {nip05_id}")
            else:
                print(f"❌ NIP-05 verification failed: pubkey mismatch")
                print(f"   Expected: {published_clean}")
                print(f"   Got:      {pubkey_clean}")
            
            return verified
            
        except requests.RequestException as e:
            print(f"❌ HTTP error during NIP-05 verification: {e}")
            return False
        except json.JSONDecodeError as e:
            print(f"❌ Invalid JSON in NIP-05 response: {e}")
            return False
        except Exception as e:
            print(f"❌ NIP-05 verification error: {e}")
            return False

class NostrAuthenticator:
    """Main authentication class for Nostr identities"""
    
    def __init__(self, relay_urls: list = None, test_mode: bool = False):
        self.verifier = NIP05Verifier()
        self.relay_urls = relay_urls or [
            "wss://relay.damus.io",
            "wss://nos.lol", 
            "wss://relay.snort.social"
        ]
        self.current_identity: Optional[NostrIdentity] = None
        self.relay_manager = None
        self.test_mode = test_mode
    
    def generate_challenge(self) -> str:
        """Generate a random challenge for authentication"""
        return secrets.token_hex(32)
    
    def create_auth_event(self, private_key: PrivateKey, challenge: str, nip05_id: str) -> Event:
        """Create a signed authentication event"""
        content = f"Nodus Pod Authentication Challenge: {challenge}"
        
        # Create authentication event (kind 22242 is commonly used for auth)
        event = Event(
            content=content,
            public_key=private_key.public_key.hex(),
            kind=22242,  # Authentication event kind
            tags=[
                ["challenge", challenge],
                ["nip05", nip05_id],
                ["purpose", "nodus_pod_auth"]
            ]
        )
        
        # Sign the event
        private_key.sign_event(event)
        return event
    
    def verify_auth_event(self, event: Event, challenge: str, nip05_id: str) -> bool:
        """Verify that an authentication event is valid"""
        try:
            # Verify event signature
            public_key = PublicKey(bytes.fromhex(event.public_key))
            if not public_key.verify_signed_event_hash(event):
                print("❌ Invalid event signature")
                return False
            
            # Check challenge
            challenge_tag = None
            nip05_tag = None
            purpose_tag = None
            
            for tag in event.tags:
                if len(tag) >= 2:
                    if tag[0] == "challenge":
                        challenge_tag = tag[1]
                    elif tag[0] == "nip05":
                        nip05_tag = tag[1]
                    elif tag[0] == "purpose":
                        purpose_tag = tag[1]
            
            if challenge_tag != challenge:
                print("❌ Challenge mismatch")
                return False
            
            if nip05_tag != nip05_id:
                print("❌ NIP-05 mismatch")
                return False
            
            if purpose_tag != "nodus_pod_auth":
                print("❌ Wrong purpose tag")
                return False
            
            # Verify NIP-05
            if not self.verifier.verify_nip05(nip05_id, event.public_key):
                print("❌ NIP-05 verification failed")
                return False
            
            print("✅ Authentication event verified successfully")
            return True
            
        except Exception as e:
            print(f"❌ Error verifying auth event: {e}")
            return False
    
    def authenticate_with_private_key(self, private_key_hex: str, nip05_id: str) -> Optional[NostrIdentity]:
        """Authenticate with provided credentials (for programmatic use)"""
        try:
            private_key = PrivateKey(bytes.fromhex(private_key_hex))
            public_key = private_key.public_key
            
            print(f"🔐 Authenticating {nip05_id} with pubkey: {public_key.hex()[:16]}...")
            
            # In test mode, skip NIP-05 verification
            if self.test_mode:
                print("🔧 Test mode: Skipping NIP-05 verification")
                identity = NostrIdentity(
                    nip05_id=nip05_id,
                    pubkey=public_key.hex(),
                    name=nip05_id.split('@')[0],
                    verified=True,
                    verified_at=time.time()
                )
                self.current_identity = identity
                return identity
            
            # Normal mode: verify NIP-05
            if self.verifier.verify_nip05(nip05_id, public_key.hex()):
                identity = NostrIdentity(
                    nip05_id=nip05_id,
                    pubkey=public_key.hex(),
                    name=nip05_id.split('@')[0],
                    verified=True,
                    verified_at=time.time()
                )
                self.current_identity = identity
                return identity
            else:
                print("❌ NIP-05 verification failed")
                return None
                
        except Exception as e:
            print(f"❌ Authentication error: {e}")
            return None
    
    def authenticate_interactive(self) -> Optional[NostrIdentity]:
        """Interactive authentication flow"""
        print("\n🔐 NOSTR AUTHENTICATION")
        print("=" * 40)
        
        # Get NIP-05 identifier
        nip05_id = input("Enter your NIP-05 identifier (e.g., john@nodus.com): ").strip()
        if not nip05_id:
            print("❌ NIP-05 identifier required")
            return None
        
        # Get private key
        print("\nTo authenticate, you need your Nostr private key.")
        print("⚠️  Your private key will only be used locally and not stored.")
        private_key_hex = input("Enter your private key (hex format): ").strip()
        
        if not private_key_hex:
            print("❌ Private key required")
            return None
        
        # Clean up private key format
        private_key_hex = private_key_hex.replace('0x', '').replace(' ', '')
        
        if len(private_key_hex) != 64:
            print(f"❌ Invalid private key length. Expected 64 chars, got {len(private_key_hex)}")
            return None
        
        return self.authenticate_with_private_key(private_key_hex, nip05_id)
    
    def get_current_identity(self) -> Optional[NostrIdentity]:
        """Get the currently authenticated identity"""
        return self.current_identity
    
    def is_authenticated(self) -> bool:
        """Check if user is currently authenticated"""
        return self.current_identity is not None and self.current_identity.verified
    
    def logout(self):
        """Clear current authentication"""
        self.current_identity = None
        print("👋 Logged out successfully")

# Example usage and testing
if __name__ == "__main__":
    # Demo/testing code
    auth = NostrAuthenticator()
    
    print("🧪 Nostr Authentication System Test")
    print("=" * 40)
    
    # Test NIP-05 verification with a known example
    verifier = NIP05Verifier()
    
    # This would work if you have a real NIP-05 setup
    # test_result = verifier.verify_nip05("test@nodus.com", "dummy_pubkey")
    # print(f"Test verification result: {test_result}")
    
    # Interactive authentication
    identity = auth.authenticate_interactive()
    
    if identity:
        print(f"\n✅ Authentication successful!")
        print(f"   Identity: {identity.nip05_id}")
        print(f"   Pubkey: {identity.pubkey[:16]}...")
        print(f"   Name: {identity.name}")
        print(f"   Verified: {identity.verified}")
    else:
        print("\n❌ Authentication failed")
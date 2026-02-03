#!/usr/bin/env python3
"""
Nodus Pod Setup Script
Helps set up the development environment and test the system
"""

import os
import sys
import subprocess
from pathlib import Path

def install_requirements():
    """Install all required dependencies"""
    print("📦 Installing required dependencies...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Dependencies installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False

def check_credentials():
    """Check if required credential files exist"""
    print("\n🔍 Checking for required credential files...")
    
    missing_files = []
    
    # Check for Gmail credentials
    if not os.path.exists("credentials.json"):
        missing_files.append("credentials.json (Gmail OAuth)")
    
    if missing_files:
        print("❌ Missing credential files:")
        for file in missing_files:
            print(f"   - {file}")
        
        print("\n📋 Setup Instructions:")
        print("1. Gmail Integration:")
        print("   - Go to Google Cloud Console")
        print("   - Create a new project or select existing")
        print("   - Enable Gmail API")
        print("   - Create OAuth 2.0 credentials")
        print("   - Download as 'credentials.json'")
        
        return False
    else:
        print("✅ All credential files found")
        return True

def test_imports():
    """Test if all imports work correctly"""
    print("\n🧪 Testing imports...")
    
    try:
        from Nodus import AuthenticatedNodusPod, AuthenticatedGmailIngestor
        print("✅ Nodus imports successful")
    except ImportError as e:
        print(f"❌ Nodus import failed: {e}")
        return False
    
    try:
        from Config import Config
        print("✅ Config import successful")
    except ImportError as e:
        print(f"❌ Config import failed: {e}")
        return False
    
    try:
        from Nostr import NostrAuthenticator
        print("✅ Nostr import successful")
    except ImportError as e:
        print(f"❌ Nostr import failed: {e}")
        return False
    
    return True

def test_weaviate_connection():
    """Test connection to Weaviate cluster"""
    print("\n🔗 Testing Weaviate connection...")
    
    try:
        from Config import Config
        from Nodus import AuthenticatedNodusPod
        
        config = Config()
        
        # Test connection without authentication
        with AuthenticatedNodusPod(**config.weaviate_config) as pod:
            print("✅ Weaviate connection successful")
            print(f"ℹ️  {pod.get_client_info()}")
            return True
            
    except Exception as e:
        print(f"❌ Weaviate connection failed: {e}")
        return False

def create_sample_nip05_setup():
    """Create a sample NIP-05 setup guide"""
    print("\n📝 Creating NIP-05 setup guide...")
    
    guide_content = """
# NIP-05 Setup Guide for Nodus Pod

## What is NIP-05?
NIP-05 is a way to verify your Nostr identity using a domain name, similar to email verification.

## Setting up NIP-05 for Testing:

### Option 1: Use a Public NIP-05 Service
1. Visit services like:
   - nostr-check.com
   - nostrplebs.com
   - iris.to

2. Create your identifier (e.g., yourname@nostrplebs.com)
3. Get your Nostr keys (public/private key pair)

### Option 2: Self-Host (Advanced)
1. Own a domain (e.g., yourdomain.com)
2. Create `/.well-known/nostr.json` with:
   ```json
   {
     "names": {
       "yourname": "your_public_key_in_hex"
     }
   }
   ```

### Testing Your Setup:
1. Run the Nodus Pod application
2. When prompted for NIP-05, enter: yourname@yourdomain.com
3. Enter your private key (hex format)
4. The system will verify your identity

### Security Notes:
- Your private key is only used locally for signing
- Never share your private key with anyone
- The system verifies your identity through the domain's .well-known endpoint
"""
    
    with open("NIP05_SETUP_GUIDE.md", "w") as f:
        f.write(guide_content)
    
    print("✅ Created NIP05_SETUP_GUIDE.md")

def main():
    print("🚀 NODUS POD SETUP SCRIPT")
    print("=" * 40)
    
    # Check Python version
    if sys.version_info < (3, 8):
        print("❌ Python 3.8+ required")
        sys.exit(1)
    
    print(f"✅ Python {sys.version.split()[0]} detected")
    
    # Install dependencies
    if not install_requirements():
        print("❌ Setup failed at dependency installation")
        sys.exit(1)
    
    # Test imports
    if not test_imports():
        print("❌ Setup failed at import testing")
        sys.exit(1)
    
    # Check credentials
    creds_ok = check_credentials()
    
    # Test Weaviate connection
    weaviate_ok = test_weaviate_connection()
    
    # Create guides
    create_sample_nip05_setup()
    
    print("\n📋 SETUP SUMMARY:")
    print("=" * 40)
    print(f"✅ Dependencies: Installed")
    print(f"✅ Imports: Working")
    print(f"{'✅' if creds_ok else '❌'} Credentials: {'Ready' if creds_ok else 'Missing'}")
    print(f"{'✅' if weaviate_ok else '❌'} Weaviate: {'Connected' if weaviate_ok else 'Failed'}")
    
    if creds_ok and weaviate_ok:
        print("\n🎉 Setup complete! You can now run:")
        print("   python Main.py")
    else:
        print("\n⚠️  Setup incomplete. Please address the issues above.")
        if not creds_ok:
            print("   📋 Check the credential setup instructions")
        if not weaviate_ok:
            print("   🔗 Check your Weaviate configuration")

if __name__ == "__main__":
    main()
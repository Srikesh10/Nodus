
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

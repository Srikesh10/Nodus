from Nodus import AuthenticatedNodusPod, AuthenticatedGmailIngestor
from Config import Config

def interactive_search(pod):
    """Interactive search function with smart semantic search"""
    print("\n" + "="*60)
    print("🔍 NODUS POD INTERACTIVE SEARCH")
    print("="*60)
    print("You can search your personal data using keywords or phrases.")
    print("The system uses AI to find related content, not just exact matches.")
    print("Example: 'cybersecurity' will find 'security threats', 'data breaches', etc.")
    print(f"Searching as: {pod.get_current_owner()}")
    print("\nType 'quit' to exit search mode.")
    
    while True:
        print("\n" + "-"*40)
        user_query = input("🔍 Enter search term: ").strip()
        
        if user_query.lower() in ['quit', 'exit', 'q', '']:
            print("👋 Exiting search mode...")
            break
        
        print(f"\n🔍 Searching for: '{user_query}'")
        print("⏳ Processing with hybrid search (keyword + semantic)...")
        
        try:
            results = pod.search_data(
                collection_name="UserData",
                query=user_query,
                limit=5
            )
            
            if results.objects:
                print(f"\n✅ Found {len(results.objects)} relevant results:")
                print("="*50)
                
                for i, obj in enumerate(results.objects, 1):
                    props = obj.properties
                    content = props.get('content', '')
                    source = props.get('source', 'Unknown')
                    timestamp = props.get('timestamp', 'Unknown')
                    
                    # Create a preview of the content
                    if len(content) > 200:
                        preview = content[:200] + "..."
                    else:
                        preview = content
                    
                    print(f"\n📄 Result {i}:")
                    print(f"   📧 Source: {source.upper()}")
                    print(f"   📅 Date: {timestamp}")
                    print(f"   📝 Preview: {preview}")
                    print(f"   🆔 ID: {getattr(obj, 'uuid', 'N/A')}")
                    
                    if i < len(results.objects):
                        print("-" * 30)
            else:
                print(f"❌ No results found for '{user_query}'")
                print("💡 Try different keywords or check if data has been ingested.")
                
        except Exception as e:
            print(f"❌ Search error: {e}")

def show_data_summary(pod):
    """Show summary of stored data for current user"""
    try:
        stats = pod.get_user_data_stats()
        
        print(f"\n📊 DATA SUMMARY for {stats['owner']}:")
        print(f"   Total objects: {stats['total_objects']}")
        print(f"   Public Key: {stats['pubkey']}")
        
        if stats['sources']:
            print(f"   Data sources:")
            for source, count in stats['sources'].items():
                print(f"     - {source.upper()}: {count} items")
        else:
            print("   No data sources found")
            
    except Exception as e:
        print(f"❌ Error getting data summary: {e}")

def test_authentication_flow(pod):
    """Test different authentication methods"""
    print("\n🔐 AUTHENTICATION TEST")
    print("="*40)
    
    # Show current auth status
    if pod.current_identity:
        print(f"✅ Currently authenticated as: {pod.current_identity.nip05_id}")
        print(f"   Public Key: {pod.current_identity.pubkey[:16]}...")
        print(f"   Verified: {pod.current_identity.verified}")
    else:
        print("❌ Not currently authenticated")
    
    return pod.current_identity is not None

def main():
    print("=== NODUS POD - AUTHENTICATED DEMO ===\n")
    
    config = Config()
    
    try:
        print("🚀 Connecting to Weaviate...")
        
        # Add test mode option
        print("\n🔧 Demo Options:")
        print("1. Use test mode (generates demo keys)")
        print("2. Use real Nostr authentication")
        demo_choice = input("Enter your choice (1-2): ").strip()
        
        test_mode = demo_choice == "1"
        
        with AuthenticatedNodusPod(**config.weaviate_config, test_mode=test_mode) as pod:
            print("✅ Connected to Weaviate cluster")
            
            if test_mode:
                # Generate test keys
                from Nodus import generate_test_keys
                test_keys = generate_test_keys()
                print("\n🔑 Generated test credentials:")
                print(f"NIP-05: {test_keys['nip05_id']}")
                print(f"Private Key: {test_keys['private_key']}")
                print(f"Public Key: {test_keys['public_key']}")
                
                # Authenticate with test keys
                if not pod.authenticate_with_key(test_keys['private_key'], test_keys['nip05_id']):
                    print("❌ Test authentication failed")
                    return
            else:
                # Regular authentication
                print("\n🔐 Authentication required to proceed...")
                if not pod.authenticate():
                    print("❌ Authentication failed. Cannot proceed without valid identity.")
                    return
            
            print(f"ℹ️  {pod.get_client_info()}")
            
            # Show menu
            while True:
                print("\n" + "="*50)
                print("📋 NODUS POD MAIN MENU")
                print("="*50)
                print(f"👤 Authenticated as: {pod.get_current_owner()}")
                print("-"*50)
                print("1. Ingest Gmail data")
                print("2. Interactive search (your custom queries)")
                print("3. View data summary")
                print("4. Test authentication status")
                print("5. Logout and re-authenticate")
                print("6. Add sample data for testing")
                print("7. Exit")
                
                choice = input("\nEnter your choice (1-7): ").strip()
                
                if choice == '1':
                    print("\n📧 Setting up Gmail integration...")
                    try:
                        with AuthenticatedGmailIngestor(pod) as gmail:
                            # Test Gmail connection
                            gmail.authenticate_gmail()
                            
                            print("\n📥 Starting email ingestion...")
                            gmail.ingest_recent_emails(days=7, max_results=10)
                            print("✅ Gmail ingestion completed!")
                            
                    except Exception as e:
                        print(f"❌ Gmail ingestion error: {e}")
                        import traceback
                        traceback.print_exc()
                
                elif choice == '2':
                    interactive_search(pod)
                
                elif choice == '3':
                    show_data_summary(pod)
                
                elif choice == '4':
                    test_authentication_flow(pod)
                
                elif choice == '5':
                    print("\n🔄 Logging out...")
                    pod.logout()
                    print("Please restart the application to re-authenticate.")
                    break
                
                elif choice == '6':
                    print("\n📝 Adding sample data for testing...")
                    try:
                        from datetime import datetime
                        sample_data = {
                            "content": f"Sample test data created at {datetime.now()}. This is for testing the Nodus Pod functionality with authenticated users.",
                            "source": "manual_test",
                            "timestamp": datetime.now().strftime('%Y-%m-%dT%H:%M:%S.%fZ')
                        }
                        
                        obj_id = pod.insert_data_object("UserData", sample_data)
                        print(f"✅ Sample data inserted with ID: {obj_id}")
                        
                    except Exception as e:
                        print(f"❌ Error adding sample data: {e}")
                
                elif choice == '7':
                    print("\n👋 Goodbye!")
                    break
                
                else:
                    print("❌ Invalid choice. Please enter 1-7.")
    
    except KeyboardInterrupt:
        print("\n⏹️ Process interrupted by user")
    except Exception as e:
        print(f"🔥 Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
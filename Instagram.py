import instaloader
from datetime import datetime
from Nodus import NodusPod

class InstagramIngestor:
    def __init__(self, nodus_pod: NodusPod):
        self.pod = nodus_pod
        self.loader = instaloader.Instaloader()

    def authenticate(self, username: str, password: str):
        """Login to Instagram"""
        self.loader.login(username, password)

    def ingest_posts(self, username: str, count: int = 20):
        """Import user posts"""
        profile = instaloader.Profile.from_username(self.loader.context, username)
        
        processed = 0
        for post in profile.get_posts():
            if processed >= count:
                break
                
            try:
                post_data = {
                    "content": post.caption or "",
                    "source": "instagram",
                    "timestamp": post.date_utc.isoformat() + "Z",
                    "owner": f"{username}@instagram.com"
                }
                self.pod.insert_data_object("UserData", post_data)
                print(f"✅ Ingested post: {post.shortcode}")
                processed += 1
                
            except Exception as e:
                print(f"⚠️ Failed to ingest post {post.shortcode}: {str(e)}")
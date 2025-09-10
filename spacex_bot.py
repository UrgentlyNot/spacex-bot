import tweepy
import requests
import json
import os
import logging
import time
from datetime import datetime, timedelta, timezone

# Set up logging
logging.basicConfig(filename="spacex_bot.log", level=logging.INFO)
logging.info("Script started")

# X API credentials (from environment variables for deployment, or hardcoded for testing)
API_KEY = os.getenv("2jkTcTMXlCHvV0uBtXeljMIOg")
API_SECRET = os.getenv("DcQwT8E8AWVibUMqGmJbfVtwdAhLoPUW1odTxFurClYl3gjZKy")
ACCESS_TOKEN = os.getenv("1937648923667275776-FH63fObei7SioRmRLUy3WKs8IQi0RR")
ACCESS_TOKEN_SECRET = os.getenv("fN1i6hnsJkab3eTzxoA9CqE1JSMEs8zCaQumxzuy4VBVa")
BEARER_TOKEN = os.getenv("AAAAAAAAAAAAAAAAAAAAAN0y4AEAAAAABPDOTP%2BqaJV%2F6BaWvCyNMEqsITw%3DuTjvbybelmGAIjaHfSgfjcdSeOLFG3BlnevW3S2akq2pR7ghoQ")

# Authenticate with X API v2
try:
    client = tweepy.Client(
        bearer_token=BEARER_TOKEN,
        consumer_key=API_KEY,
        consumer_secret=API_SECRET,
        access_token=ACCESS_TOKEN,
        access_token_secret=ACCESS_TOKEN_SECRET
    )
    # Verify credentials
    user = client.get_me().data
    logging.info(f"Authenticated as: {user.username}")
    print(f"Authenticated as: {user.username}")
except tweepy.TweepyException as e:
    logging.error(f"X API v2 authentication failed: {e}")
    print(f"Authentication error: {e}")
    exit()

# File to track tweeted items, upcoming launches, and past launches
TRACKER_FILE = "tweeted_launches.json"
TWEET_TRACKER_FILE = "tweeted_x_posts.json"
UPCOMING_FILE = "upcoming_launches.json"
PAST_FILE = "past_launches.json"

def load_json(file_path):
    if os.path.exists(file_path):
        with open(file_path, "r") as f:
            return json.load(f)
    return []

def save_json(file_path, data):
    with open(file_path, "w") as f:
        json.dump(data, f)

def get_spacex_launches(endpoint="upcoming"):
    url = f"https://api.spacexdata.com/v4/launches/{endpoint}"
    try:
        response = requests.get(url)
        response.raise_for_status()
        logging.info(f"Fetched SpaceX {endpoint} launches")
        return response.json()
    except requests.RequestException as e:
        logging.error(f"Error fetching SpaceX data: {e}")
        print(f"Error fetching SpaceX data: {e}")
        return []

def tweet_launch(launch):
    launch_id = launch.get("id")
    tweeted_launches = load_json(TRACKER_FILE)
    if launch_id in tweeted_launches:
        print(f"Launch {launch_id} already tweeted.")
        logging.info(f"Launch {launch_id} already tweeted")
        return

    name = launch.get("name", "Unknown Mission")
    date = launch.get("date_utc", "TBD")
    tweet = f"🚀 Upcoming SpaceX Launch: {name} on {date}"
    try:
        client.create_tweet(text=tweet)
        tweeted_launches.append(launch_id)
        save_json(TRACKER_FILE, tweeted_launches)
        print(f"Tweeted: {tweet}")
        logging.info(f"Tweeted: {tweet}")
    except tweepy.TweepyException as e:
        print(f"Error tweeting launch: {e}")
        logging.error(f"Error tweeting launch: {e}")

def tweet_daily_launches(launches):
    now = datetime.now(timezone.utc)
    next_24hrs = now + timedelta(hours=24)
    daily_launches = [l for l in launches if l.get("date_utc") and now < datetime.fromisoformat(l["date_utc"]) < next_24hrs]
    if not daily_launches:
        tweet = "No SpaceX launches scheduled in the next 24 hours."
    else:
        launch_list = "\n".join([f"- {l['name']} on {l['date_utc']}" for l in daily_launches])
        tweet = f"SpaceX Launches in Next 24 Hours:\n{launch_list}"
    try:
        client.create_tweet(text=tweet)
        print(f"Tweeted daily launches: {tweet}")
        logging.info(f"Tweeted daily launches: {tweet}")
    except tweepy.TweepyException as e:
        print(f"Error tweeting daily launches: {e}")
        logging.error(f"Error tweeting daily launches: {e}")

def check_scrubbed_launches(current_launches):
    previous_launches = load_json(UPCOMING_FILE)
    scrubbed = []
    for prev in previous_launches:
        if prev["id"] not in [c["id"] for c in current_launches]:
            scrubbed.append(prev)
        else:
            current = next(c for c in current_launches if c["id"] == prev["id"])
            if current["date_utc"] != prev["date_utc"]:
                tweet = f"🚨 SpaceX Launch Scrubbed: {prev['name']} was scheduled for {prev['date_utc']}. New opportunity: {current['date_utc']}"
                try:
                    client.create_tweet(text=tweet)
                    print(f"Tweeted scrub: {tweet}")
                    logging.info(f"Tweeted scrub: {tweet}")
                except tweepy.TweepyException as e:
                    print(f"Error tweeting scrub: {e}")
                    logging.error(f"Error tweeting scrub: {e}")
    save_json(UPCOMING_FILE, current_launches)

def tweet_post_launch(launch):
    launch_id = launch.get("id")
    past_launches = load_json(PAST_FILE)
    if launch_id in past_launches:
        return

    name = launch.get("name", "Unknown")
    date = launch.get("date_utc", "TBD")
    payload = launch.get("payloads", [{}])[0].get("type", "Unknown")
    rocket = launch.get("rocket", {}).get("name", "Unknown")
    launchpad = launch.get("launchpad", {}).get("name", "Unknown")
    landing = launch.get("cores", [{}])[0].get("landing_attempt", "No landing info")
    tweet = f"🚀 SpaceX Launch Complete: {name}\nTakeoff: {date}\nPayload: {payload}\nRocket: {rocket}\nLaunch Pad: {launchpad}\nLanding: {landing}"
    try:
        client.create_tweet(text=tweet)
        past_launches.append(launch_id)
        save_json(PAST_FILE, past_launches)
        print(f"Tweeted post-launch: {tweet}")
        logging.info(f"Tweeted post-launch: {tweet}")
    except tweepy.TweepyException as e:
        print(f"Error tweeting post-launch: {e}")
        logging.error(f"Error tweeting post-launch: {e}")

def search_elon_posts():
    query = "from:elonmusk (Starship OR Starlink OR \"SpaceX deal\") -launch -rocket -falcon -mission"
    try:
        tweets = client.search_recent_tweets(query=query, max_results=10)
        logging.info("Fetched Elon posts")
        return tweets.data if tweets.data else []
    except tweepy.TweepyException as e:
        if e.response and e.response.status_code == 429:
            logging.error(f"Rate limit exceeded: {e}. Waiting 15 minutes.")
            print(f"Rate limit exceeded: {e}. Waiting 15 minutes.")
            time.sleep(900)  # Wait 15 minutes
            return []
        logging.error(f"Error searching Elon posts: {e}")
        print(f"Error searching Elon posts: {e}")
        return []

def tweet_elon_post(post):
    post_id = post.id
    tweeted_posts = load_json(TWEET_TRACKER_FILE)
    if str(post_id) in tweeted_posts:
        print(f"Post {post_id} already tweeted.")
        logging.info(f"Post {post_id} already tweeted")
        return

    text = post.text[:200] + "..." if len(post.text) > 200 else post.text
    post_url = f"https://x.com/elonmusk/status/{post_id}"
    tweet = f"📰 Elon Musk Update: {text} {post_url}"
    if len(tweet) > 280:
        text = post.text[:280 - len(post_url) - 25] + "..."
        tweet = f"📰 Elon Musk Update: {text} {post_url}"
    try:
        client.create_tweet(text=tweet)
        tweeted_posts.append(str(post_id))
        save_json(TWEET_TRACKER_FILE, tweeted_posts)
        print(f"Tweeted: {tweet}")
        logging.info(f"Tweeted: {tweet}")
    except tweepy.TweepyException as e:
        print(f"Error tweeting post: {e}")
        logging.error(f"Error tweeting post: {e}")

# Main loop
def main():
    search_interval = 3  # Search Elon every 3 hours
    cycle_count = 0
    while True:
        now = datetime.now(timezone.utc)
        launches = get_spacex_launches("upcoming")
        if launches:
            # Daily list at 01:00 GMT
            if now.hour == 1 and now.minute == 0:
                tweet_daily_launches(launches)
            # Check for scrubs
            check_scrubbed_launches(launches)
            # Tweet upcoming if new
            tweet_launch(launches[0])
        else:
            print("No launches found.")
            logging.info("No launches found")

        # Check for completed launches
        past_launches = get_spacex_launches("past")
        if past_launches:
            latest_past = past_launches[-1]
            tweet_post_launch(latest_past)

        # Search Elon posts every 3 hours
        if cycle_count % search_interval == 0:
            logging.info("Checking Elon posts")
            posts = search_elon_posts()
            if posts:
                for post in posts[:2]:
                    tweet_elon_post(post)
            else:
                print("No relevant Elon posts found.")
                logging.info("No relevant Elon posts found")

        cycle_count += 1
        time.sleep(60)  # Check every minute for time-sensitive tasks like 01:00 GMT

if __name__ == "__main__":
    main()

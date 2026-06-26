import feedparser
import requests
import re
from typing import List, Dict, Any
from backend.config import YOUTUBE_API_KEY

# YouTube RSS Feeds for popular Bengali channels (Fallback if API key is not configured)
YOUTUBE_CHANNELS = {
    "yt_somoy_tv": "UCEj7H8sL5f_fG2wDdu1957g",
    "yt_jamuna_tv": "UCtSgPt-M3s5VdhpZ38ZJjIg",
    "yt_independent_tv": "UCwW8v1_S3_Q1sZ_i7vGCoUg",
    "yt_zee_24_ghanta": "UChVsn_E484jS_T5u5tN3y2w",
    "yt_abp_ananda": "UCm619a9F6675k_aL9D2i_QQ",
    "yt_sohag_360": "UCdZp1560Qn3Xw-6HhbhgBkA"
}

# RSS feeds prioritised: Indian sources / Google Trends IN first
FEEDS = {
    "google_trends_in": "https://trends.google.com/trends/trendingsearches/daily/rss?geo=IN",
    "zee_bengali": "https://zeenews.india.com/bengali/rss.xml",
    "sangbad_pratidin": "https://www.sangbadpratidin.in/feed/",
    "bbc_bengali": "https://www.bbc.com/bengali/index.xml",
    "prothom_alo": "https://www.prothomalo.com/feed",
    "dhaka_tribune": "https://bangla.dhakatribune.com/feed",
}

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

def clean_text(text: str) -> str:
    if not text:
        return ""
    # Remove HTML tags
    text = re.sub(r'<[^>]*>', '', text)
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def fetch_youtube_api_trends(gl: str) -> List[Dict[str, Any]]:
    if not YOUTUBE_API_KEY:
        print(f"[YouTube API GL={gl}] No API key configured. Skipping.")
        return []
    
    videos = []
    url = "https://www.googleapis.com/youtube/v3/videos"
    params = {
        "part": "snippet",
        "chart": "mostPopular",
        "regionCode": gl,
        "maxResults": 15,
        "key": YOUTUBE_API_KEY
    }
    
    print(f"[YouTube API GL={gl}] Fetching trends...")
    try:
        response = requests.get(url, params=params, timeout=10)
        print(f"[YouTube API GL={gl}] Response Code: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            items = data.get("items", [])
            for item in items:
                snippet = item.get("snippet", {})
                title = snippet.get("title", "")
                channel = snippet.get("channelTitle", "")
                published = snippet.get("publishedAt", "")
                video_id = item.get("id", "")
                desc = f"Channel: {channel} | Published: {published}. Link: https://www.youtube.com/watch?v={video_id}"
                print(f"  - Title: {title}")
                if title:
                    videos.append({
                        "source": f"youtube_api_{gl.lower()}",
                        "title": clean_text(title),
                        "description": clean_text(desc)
                    })
        else:
            print(f"[YouTube API GL={gl}] Error Response: {response.text}")
    except Exception as e:
        print(f"[YouTube API GL={gl}] Exception during fetch: {e}")
    return videos

def fetch_youtube_channel_feed(channel_name: str, channel_id: str) -> List[Dict[str, Any]]:
    videos = []
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    print(f"[YouTube RSS Channel={channel_name}] Fetching feed from URL: {url}")
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        print(f"[YouTube RSS Channel={channel_name}] Response Code: {response.status_code}")
        if response.status_code == 200:
            feed = feedparser.parse(response.content)
            entries = feed.entries[:6]
            print(f"[YouTube RSS Channel={channel_name}] Parsed {len(entries)} entries from feed.")
            for entry in entries:
                title = entry.title
                link = entry.link
                author = entry.author
                published = entry.published
                desc = f"Channel: {author} | Published: {published}. Link: {link}"
                print(f"  - Title: {title}")
                if title:
                    videos.append({
                        "source": f"youtube_{channel_name}",
                        "title": clean_text(title),
                        "description": clean_text(desc)
                    })
        else:
            print(f"[YouTube RSS Channel={channel_name}] Error loading feed: {response.text}")
    except Exception as e:
        print(f"[YouTube RSS Channel={channel_name}] Exception during fetch: {e}")
    return videos

def fetch_rss_feed(source_name: str, url: str) -> List[Dict]:
    results = []
    print(f"[RSS Source={source_name}] Fetching RSS feed from URL: {url}")
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        print(f"[RSS Source={source_name}] Response Code: {response.status_code}")
        if response.status_code == 200:
            feed = feedparser.parse(response.content)
            entries = feed.entries[:10]
            print(f"[RSS Source={source_name}] Parsed {len(entries)} entries from feed.")
            for entry in entries:
                title = entry.title
                desc = clean_text(getattr(entry, 'description', '') or getattr(entry, 'summary', ''))
                print(f"  - Title: {title}")
                results.append({
                    "title": clean_text(title),
                    "link": entry.link,
                    "description": desc
                })
        else:
            print(f"[RSS Source={source_name}] Error loading RSS feed: {response.text}")
    except Exception as e:
        print(f"[RSS Source={source_name}] Exception during fetch: {e}")
    return results

def get_merged_trends() -> List[Dict]:
    all_topics = []
    seen_titles = set()
    
    # 0. Static evergreen YouTube topics
    static_yt_topics = [
        {"source": "youtube_static", "title": "কৃত্রিম বুদ্ধিমত্তা (AI) কীভাবে আপনার ক্যারিয়ার পরিবর্তন করবে?", "description": "এআই কীভাবে বিভিন্ন কর্মক্ষেত্রে প্রভাব ফেলছে এবং শিক্ষার্থীরা কীভাবে নিজেদের প্রস্তুত করতে পারে।"},
        {"source": "youtube_static", "title": "কম বাজেটে সেরা ৫টি স্মার্টফোন (২০২৬)", "description": "চলতি বছরের সেরা বাজেট ফ্রেন্ডলি ফোনগুলোর খুঁটিনাটি ফিচার ও দামের রিভিউ।"},
        {"source": "youtube_static", "title": "মহাবিশ্বের ব্ল্যাক হোল রহস্য: বিজ্ঞান যখন কল্পবিজ্ঞানকে হার মানায়", "description": "সহজ বাংলায় ব্ল্যাক হোলের কার্যপ্রণালী এবং সাম্প্রতিক বৈজ্ঞানিক আবিষ্কারের চমৎকার বিশ্লেষণ।"},
        {"source": "youtube_static", "title": "সফল উদ্যোক্তাদের ৫টি সকালের অভ্যাস", "description": "পৃথিবীর শীর্ষ সফল ব্যক্তিদের সকালের রুটিন এবং কীভাবে আপনি তা আপনার জীবনে প্রয়োগ করতে পারেন।"},
        {"source": "youtube_static", "title": "স্মার্ট উপায়ে ভ্রমণের হ্যাকস: কম খরচে ভারত ও বাংলাদেশ ভ্রমণ", "description": "বাজেট ট্রাভেলারদের জন্য হোটেল বুকিং, খাবার এবং যাতায়াতের সেরা কিছু টিপস ও ট্রিকস।"},
        {"source": "youtube_static", "title": "কীভাবে ঘরে বসে ফ্রিল্যান্সিং শুরু করবেন?", "description": "নতুনদের জন্য ফ্রিল্যান্সিং এর সঠিক গাইডলাইন, কাজের ক্ষেত্র এবং সহজ পদ্ধতি।"},
        {"source": "youtube_static", "title": "ইউটিউব চ্যানেলের ভিউ বাড়াতে সঠিক এসইও (SEO) করার কৌশল", "description": "টাইটেল, ডেসক্রিপশন এবং কি-ওয়ার্ড ব্যবহারের মাধ্যমে কন্টেন্ট র‍্যাংক করার সেরা পদ্ধতি।"},
        {"source": "youtube_static", "title": "ছাদবাগান ও ছাদে সবজি চাষের সহজ পদ্ধতি", "description": "শহরের বারান্দায় বা ছাদে অল্প জায়গায় প্রাকৃতিকভাবে সবজি উৎপাদনের পদ্ধতি।"},
        {"source": "youtube_static", "title": "মোবাইল ফোন আসক্তি দূর করার ৫টি কার্যকরী উপায়", "description": "মোবাইলের অতিরিক্ত ব্যবহার কমানোর সহজ ও বাস্তবসম্মত পরামর্শ।"},
        {"source": "youtube_static", "title": "৫ মিনিটে ঝটপট তৈরি করুন বিকেলের নাস্তা", "description": "ঝটপট ও সুস্বাদু নাস্তা বানানোর রেসিপি যা ছোট-বড় সবার পছন্দ হবে।"}
    ]
    
    print("\n================== FETCHING RAW FEEDS ==================")
    
    # Add static topics first
    print("\n--- [STEP 0] Injecting Static Evergreen YouTube Topics ---")
    for item in static_yt_topics:
        title = item["title"]
        if title.lower() not in seen_titles:
            seen_titles.add(title.lower())
            all_topics.append(item)
            print(f"Injected Static Topic: {title}")

    # 1. Fetch live YouTube Content
    yt_videos = []
    if YOUTUBE_API_KEY:
        print("\n--- [STEP 1] Fetching Live YouTube Trends via API ---")
        # Fetch IN first, then BD
        for gl in ["IN", "BD"]:
            yt_videos.extend(fetch_youtube_api_trends(gl))
    
    # Fallback to Channel RSS feeds if API returned no videos
    if not yt_videos:
        print("\n--- [STEP 1 FALLBACK] Fetching YouTube Channel RSS Feeds ---")
        for name, cid in YOUTUBE_CHANNELS.items():
            yt_videos.extend(fetch_youtube_channel_feed(name, cid))
    
    for item in yt_videos:
        title = item["title"]
        if title.lower() not in seen_titles:
            seen_titles.add(title.lower())
            all_topics.append(item)

    # 2. Fetch RSS feeds (Bangladeshi and Indian Bengali news sources)
    print("\n--- [STEP 2] Fetching RSS Feeds ---")
    for source, url in FEEDS.items():
        feed_items = fetch_rss_feed(source, url)
        for item in feed_items:
            title = item["title"]
            if title.lower() not in seen_titles:
                seen_titles.add(title.lower())
                all_topics.append({
                    "source": source,
                    "title": title,
                    "description": item["description"]
                })

    print("\n================== ALL AGGREGATED TOPICS ==================")
    for idx, t in enumerate(all_topics):
        print(f"Rank {idx+1}: Source: {t['source']} | Title: {t['title']} | Description: {t['description']}")
    print(f"Total Unique Merged Topics: {len(all_topics)}")
    print("===========================================================\n")
    
    return all_topics

if __name__ == "__main__":
    trends = get_merged_trends()

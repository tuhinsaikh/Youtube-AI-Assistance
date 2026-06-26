import json
import re
import os
from typing import TypedDict, List, Dict, Any
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, END
from langchain_ollama import ChatOllama
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from backend.config import OLLAMA_BASE_URL, MOCK_LLM, GROQ_API_KEY
from backend.services.trends import get_merged_trends

# Pydantic Schemas for Structured Output
class TopicAnalysis(BaseModel):
    rank: int = Field(description="Rank of the topic from 1 to 30")
    title: str = Field(description="Catchy, engaging title of the topic in Bengali and in India")
    description: str = Field(description="Brief outline of the YouTube video content")
    source: str = Field(description="Feeds source or platform where the trend originated (e.g., youtube, bbc_bengali, etc.)")
    category: str = Field(description="Target Category: Tech & AI, Science, Howto & Lifestyle, Gaming, Education, Travel & Food, Art & Creativity, Motivation, Podcasts, Safe Pranks & Comedy, or People & Blogs")
    engagement_score: int = Field(description="Estimated engagement score out of 100 based on Bengali audience and Indian audience demand")
    analytical_reasoning: str = Field(description="Detailed analysis of why this is trending and its specific Bengali appeal")

class TopicAnalysisResponse(BaseModel):
    topics: List[TopicAnalysis] = Field(description="List of top 30 ranked trending topics")

class ScriptScene(BaseModel):
    timestamp: str = Field(description="Timestamp of the scene, e.g. [0:00 - 0:10]")
    section: str = Field(description="Section label of the scene in Bengali (e.g. হুক (Hook) ও ভূমিকা, সমস্যা ও বাস্তব চিত্র)")
    visual: str = Field(description="Detailed visual description in English for AI image generation")
    bg_music: str = Field(description="Background music cue description in Bengali")
    voice_over: str = Field(description="Exact spoken narration in Bengali")

class ScriptOutput(BaseModel):
    video_title: str = Field(description="Bengali video title")
    category: str = Field(description="Style/Category (ধরণ) of the content, e.g. Myth vs Reality")
    tone: str = Field(description="Emotional tone (টোন) of the video")
    scenes: List[ScriptScene] = Field(description="List of scenes making up the full script")

# Define the Graph State
class WorkflowState(TypedDict):
    raw_topics: List[Dict[str, Any]]
    ranked_topics: List[Dict[str, Any]]
    selected_topic: str
    model: str
    script_history: List[str]
    current_script: str
    scene_breakdown: List[Dict[str, Any]]

# Generate 30 diverse mock topics matching the schema
MOCK_RANKED_30_TOPICS = [
    {
        "rank": 1,
        "title": "কৃত্রিম বুদ্ধিমত্তা (AI) কীভাবে আপনার ক্যারিয়ার পরিবর্তন করবে?",
        "description": "ভিডিওটিতে আলোচনা করা হবে কীভাবে এআই বিভিন্ন কর্মক্ষেত্রে প্রভাব ফেলছে এবং কীভাবে শিক্ষার্থীরা নিজেদের ভবিষ্যৎ ক্যারিয়ারের জন্য প্রস্তুত করতে পারে।",
        "source": "youtube",
        "category": "Tech & AI",
        "engagement_score": 95,
        "analytical_reasoning": "এআই ক্যারিয়ার সচেতন তরুণ প্রজন্মকে খুবই টানে। এটি এই মুহূর্তের সবচেয়ে ট্রেন্ডিং প্রযুক্তি।"
    },
    {
        "rank": 2,
        "title": "কম বাজেটে সেরা ৫টি স্মার্টফোন (২০২৬)",
        "description": "চলতি বছরের সেরা বাজেট ফ্রেন্ডলি ফোনগুলোর খুঁটিনাটি ফিচার, দাম এবং কর্মক্ষমতার রিভিউ।",
        "source": "youtube",
        "category": "Tech & AI",
        "engagement_score": 93,
        "analytical_reasoning": "বাঙালি দর্শকদের মাঝে বাজেট স্মার্টফোনের রিভিউ ও গাইডলাইনের সবসময়ই ব্যাপক চাহিদা থাকে।"
    },
    {
        "rank": 3,
        "title": "মহাবিশ্বের ব্ল্যাক হোল রহস্য: বিজ্ঞান যখন কল্পবিজ্ঞানকে হার মানায়",
        "description": "সহজ বাংলায় ব্ল্যাক হোলের কার্যপ্রণালী, রহস্যময় ঘটনা এবং সাম্প্রতিক বৈজ্ঞানিক আবিষ্কারের চমৎকার বিশ্লেষণ।",
        "source": "bbc_bengali",
        "category": "Science",
        "engagement_score": 90,
        "analytical_reasoning": "মহাকাশ ও বিজ্ঞান বিষয়ক তথ্যভিত্তিক ভিডিও বাংলায় দারুণ জনপ্রিয়তা পাচ্ছে।"
    },
    {
        "rank": 4,
        "title": "সফল উদ্যোক্তাদের ৫টি সকালের অভ্যাস",
        "description": "পৃথিবীর শীর্ষ সফল ব্যক্তিদের সকালের রুটিন এবং কীভাবে আপনি তা আপনার জীবনে প্রয়োগ করতে পারেন।",
        "source": "google_trends_in",
        "category": "Motivation",
        "engagement_score": 88,
        "analytical_reasoning": "উৎসাহমূলক ও জীবনযাত্রার মান উন্নয়ন সংক্রান্ত ভিডিওর একটি বিশ্বস্ত ও নিয়মিত দর্শক রয়েছে।"
    },
    {
        "rank": 5,
        "title": "স্মার্ট উপায়ে ভ্রমণের হ্যাকস: কম খরচে ভারত ও বাংলাদেশ ভ্রমণ",
        "description": "বাজেট ট্রাভেলারদের জন্য হোটেল বুকিং, খাবার এবং যাতায়াতের সেরা কিছু টিপস ও ট্রিকস।",
        "source": "youtube",
        "category": "Travel & Food",
        "engagement_score": 87,
        "analytical_reasoning": "ভ্রমণ ও অ্যাডভেঞ্চার ভালোবাসেন এমন বাঙালিদের জন্য এটি খুবই তথ্যবহুল এবং কাজের হবে।"
    },
    {
        "rank": 6,
        "title": "কীভাবে ঘরে বসে ফ্রিল্যান্সিং শুরু করবেন?",
        "description": "নতুনদের জন্য ফ্রিল্যান্সিং এর সঠিক গাইডলাইন, কাজের ক্ষেত্র এবং পেমেন্ট উত্তোলনের সহজ পদ্ধতি।",
        "source": "youtube",
        "category": "Education",
        "engagement_score": 86,
        "analytical_reasoning": "ছাত্র ও বেকারদের কাছে এটি দারুণ আকর্ষণীয় একটি বিষয়।"
    },
    {
        "rank": 7,
        "title": "ডিপ ফেক প্রযুক্তি: কীভাবে ভিডিও দেখে প্রতারিত হচ্ছেন?",
        "description": "ডিপ ফেকের আসল রূপ উন্মোচন এবং এ থেকে বাঁচার জন্য সাইবার নিরাপত্তা সংক্রান্ত পরামর্শ।",
        "source": "zee_bengali",
        "category": "Tech & AI",
        "engagement_score": 84,
        "analytical_reasoning": "অনলাইন নিরাপত্তা ও সাইবার সচেতনতা তৈরি নিয়ে দর্শকদের কৌতূহল রয়েছে।"
    },
    {
        "rank": 8,
        "title": "বাঙালি রান্নায় স্বাদ বাড়ানোর গোপন মসলা হ্যাকস",
        "description": "পুরোনো ঐতিহ্যবাহী রান্নার স্বাদ দ্বিগুণ করতে ৫টি সহজ ঘরোয়া মসলার মিশ্রণ।",
        "source": "sangbad_pratidin",
        "category": "Howto & Lifestyle",
        "engagement_score": 82,
        "analytical_reasoning": "খাদ্যরসিক বাঙালিদের জন্য রান্নাবান্না ও খাবারের ভিডিও খুবই জনপ্রিয়।"
    },
    {
        "rank": 9,
        "title": "সময় বাঁচানোর সেরা ৫টি কম্পিউটার ও উইন্ডোজ ট্রিকস",
        "description": "কম্পিউটারে কাজ দ্রুত করার কিছু অসাধারণ কিবোর্ড শর্টকাট ও হিডেন সেটিংস।",
        "source": "youtube",
        "category": "Tech & AI",
        "engagement_score": 81,
        "analytical_reasoning": "প্রাত্যহিক প্রযুক্তি ব্যবহারের টিপস দর্শকদের বাস্তব জীবনে অনেক সাহায্য করে।"
    },
    {
        "rank": 10,
        "title": "রক্তাল্পতা বা অ্যানিমিয়া দূর করার সহজ উপায়",
        "description": "খাবারের পুষ্টিগুণ ঠিক রেখে কীভাবে প্রাকৃতিকভাবে রক্তাল্পতা দূর করবেন, তার সমাধান।",
        "source": "prothom_alo",
        "category": "Howto & Lifestyle",
        "engagement_score": 80,
        "analytical_reasoning": "স্বাস্থ্য সচেতন মানুষের জন্য এ জাতীয় উপদেশমূলক ভিডিওর দীর্ঘস্থায়ী ভিউ থাকে।"
    },
    {
        "rank": 11,
        "title": "জেমস ওয়েব টেলিস্কোপের পাঠানো সাম্প্রতিক মহাজাগতিক ছবিগুলোর রহস্য",
        "description": "নাসার জেমস ওয়েব টেলিস্কোপ থেকে পাওয়া মহাকাশের অবাক করা ছবি ও আবিষ্কারের সহজ বাংলা ব্যাখ্যা।",
        "source": "bbc_bengali",
        "category": "Science",
        "engagement_score": 79,
        "analytical_reasoning": "রহস্যময় বৈজ্ঞানিক আবিষ্কার মহাকাশপ্রেমী দর্শকদের কৌতূহলকে তৃপ্ত করে।"
    },
    {
        "rank": 12,
        "title": "বাজেট ফ্রেন্ডলি ঘর সাজানোর সেরা আইডিয়া",
        "description": "কম খরচে ইনডোর গাছপালা এবং রিসাইকেল করা জিনিসপত্র দিয়ে বাড়ি নান্দনিক করার টিপস।",
        "source": "sangbad_pratidin",
        "category": "Howto & Lifestyle",
        "engagement_score": 78,
        "analytical_reasoning": "বাসা সাজানো ও ডিআইওয়াই ক্যাটাগরি ফ্যামিলি অডিয়েন্সের মাঝে খুব জনপ্রিয়।"
    },
    {
        "rank": 13,
        "title": "স্মার্টফোনের ব্যাটারির লাইফ বাড়ানোর সঠিক নিয়ম",
        "description": "ভুল চার্জিং পদ্ধতি কীভাবে আপনার ফোনের ব্যাটারি নষ্ট করছে এবং তা ঠিক করার উপায়।",
        "source": "youtube",
        "category": "Tech & AI",
        "engagement_score": 77,
        "analytical_reasoning": "মোবাইল ব্যাটারি ও চার্জিং নিয়ে প্রায় প্রতিটি ব্যবহারকারীই চিন্তিত থাকেন।"
    },
    {
        "rank": 14,
        "title": "বাঙালি লোকসংগীতের বিবর্তন: একতারা থেকে আধুনিক স্টুডিও",
        "description": "ঐতিহ্যবাহী লালনগীতি ও বাউল গানের রূপান্তর এবং আধুনিক মিউজিক ইন্ডাস্ট্রিতে এর প্রভাব।",
        "source": "dhaka_tribune",
        "category": "People & Blogs",
        "engagement_score": 76,
        "analytical_reasoning": "বাঙালি সংস্কৃতি ও সংগীতের গৌরবময় ইতিহাস দর্শকদের আবেগ স্পর্শ করে।"
    },
    {
        "rank": 15,
        "title": "নতুন ভাষা শেখার ৩টি বৈজ্ঞানিক ও সহজ কৌশল",
        "description": "খুব দ্রুত যেকোনো নতুন ভাষা (যেমন ইংরেজি, স্প্যানিশ) আয়ত্ত করার মেমরি হ্যাকস।",
        "source": "google_trends_in",
        "category": "Education",
        "engagement_score": 75,
        "analytical_reasoning": "শিক্ষার্থী ও চাকরিপ্রার্থীদের জন্য ভাষা শেখা ক্যারিয়ারের বড় সম্পদ।"
    },
    {
        "rank": 16,
        "title": "টাকা জমানোর সহজ '৫০/৩০/২০' বাজেট ফর্মুলা",
        "description": "আপনার আয়ের সঠিক বণ্টন ও ভবিষ্যতের জন্য সঞ্চয় করার কার্যকরী বৈশ্বিক আর্থিক নিয়ম।",
        "source": "youtube",
        "category": "Education",
        "engagement_score": 74,
        "analytical_reasoning": "ব্যক্তিগত অর্থনৈতিক পরিকল্পনা ও অর্থ সাশ্রয়ের টিপস দারুণ সাড়া ফেলে।"
    },
    {
        "rank": 17,
        "title": "সুন্দরবন রক্ষায় আধুনিক প্রযুক্তির ব্যবহার",
        "description": "ড্রোনের মাধ্যমে রয়েল বেঙ্গল টাইগার ট্র্যাকিং এবং চোরাশিকারীদের রুখতে বনের আধুনিক পাহারা পদ্ধতি।",
        "source": "prothom_alo",
        "category": "Science",
        "engagement_score": 73,
        "analytical_reasoning": "প্রকৃতি ও রয়েল বেঙ্গল টাইগার সংশ্লিষ্ট জাতীয় গর্বের খবর সবাইকে টানে।"
    },
    {
        "rank": 18,
        "title": "কফি পানের উপকারিতা বনাম অপকারিতা: বিজ্ঞান কী বলে?",
        "description": "প্রতিদিন কফি পানের স্বাস্থ্যগত ভালো-মন্দ দিক এবং সঠিক পরিমাণ নিয়ে আলোচনা।",
        "source": "prothom_alo",
        "category": "Howto & Lifestyle",
        "engagement_score": 72,
        "analytical_reasoning": "দৈনন্দিন লাইফস্টাইলে খাদ্যাভ্যাস নিয়ে বিজ্ঞানসম্মত আলোচনা বিশ্বস্ত ভিউয়ারশিপ পায়।"
    },
    {
        "rank": 19,
        "title": "কীভাবে আপনার কনফিডেন্স বা আত্মবিশ্বাস বাড়াবেন?",
        "description": "কথা বলার জড়তা কাটানো এবং যেকোনো পরিস্থিতিতে দায়িত্বশীল ব্যক্তিত্ব বজায় রাখার সাইকোলজিক্যাল টিপস।",
        "source": "google_trends_in",
        "category": "Motivation",
        "engagement_score": 71,
        "analytical_reasoning": "ব্যক্তিত্ব উন্নয়ন ও মোটিভেশনাল ভিডিওর দারুণ চল রয়েছে বাঙালির মাঝে।"
    },
    {
        "rank": 20,
        "title": "সিলিকন ভ্যালিতে বাঙালি ইঞ্জিনিয়ারদের সাফল্যের গল্প",
        "description": "গুগল, মেটা এবং অ্যাপল এর মতো জায়ান্ট কোম্পানিতে কাজ করা বাঙালি সফটওয়্যার ইঞ্জিনিয়ারদের অণুপ্রেরণাদায়ক সাক্ষাৎকার।",
        "source": "dhaka_tribune",
        "category": "Podcasts",
        "engagement_score": 70,
        "analytical_reasoning": "বিশ্বমঞ্চে বাঙালির আইটি ক্ষেত্রে সাফল্য তরুণ প্রজন্মকে অনুপ্রাণিত করে।"
    },
    {
        "rank": 21,
        "title": "স্টাডি হ্যাকস: কীভাবে পড়াশোনায় দীর্ঘক্ষণ মনোযোগ ধরে রাখবেন?",
        "description": "পোমোডোরো টেকনিক এবং পরীক্ষার প্রস্তুতি নেওয়ার সেরা বৈজ্ঞানিক মেথডসমূহ।",
        "source": "google_trends_in",
        "category": "Education",
        "engagement_score": 69,
        "analytical_reasoning": "পরীক্ষার আগে বা ক্যারিয়ার প্রস্তুতিতে ছাত্রদের জন্য এই ভিডিওগুলো সোনার খনি।"
    },
    {
        "rank": 22,
        "title": "কম্পিউটারের প্রসেসর ক্রয়ের সহজ গাইড: Intel নাকি AMD?",
        "description": "গেমার ও কন্টেন্ট ক্রিয়েটরদের জন্য সঠিক বাজেট প্রসেসর সিলেক্ট করার তুলনামূলক গাইডলাইন।",
        "source": "youtube",
        "category": "Gaming",
        "engagement_score": 68,
        "analytical_reasoning": "পিসি বিল্ডারদের জন্য এটি অত্যন্ত দরকারী সিদ্ধান্তমূলক ভিডিও।"
    },
    {
        "rank": 23,
        "title": "কীভাবে মানসিকভাবে শক্তিশালী থাকা যায়: স্ট্রেস ম্যানেজমেন্ট",
        "description": "কর্মক্ষেত্রের মানসিক চাপ কমাতে ব্রিদিং এক্সারসাইজ এবং সচেতনতার সহজ অনুশীলন।",
        "source": "bbc_bengali",
        "category": "Motivation",
        "engagement_score": 67,
        "analytical_reasoning": "মেডিকেল ও মানসিক স্বাস্থ্য সংক্রান্ত সচেতনতা বৃদ্ধিতে কন্টেন্টের ভালো চাহিদা রয়েছে।"
    },
    {
        "rank": 24,
        "title": "ইন্টারনেটের ইতিহাস: ডাব্লুডাব্লুডাব্লু (WWW) থেকে আজকের ৫জি প্রযুক্তি",
        "description": "কীভাবে ইন্টারনেট আবিষ্কার হয়েছিল এবং কীভাবে এটি আমাদের সামাজিক যোগাযোগকে চিরতরে বদলে দিল।",
        "source": "zee_bengali",
        "category": "Science",
        "engagement_score": 66,
        "analytical_reasoning": "নস্টালজিয়া এবং ঐতিহাসিক বিবর্তনমূলক ভিডিও তথ্যপ্রেমীরা পছন্দ করেন।"
    },
    {
        "rank": 25,
        "title": "ল্যাপটপ কেনার আগে ৫টি বিষয় অবশ্যই দেখে নিন",
        "description": "বাজেট, র‍্যাম, স্টোরেজ টাইপ এবং ডিসপ্লে প্যানেল সংক্রান্ত দরকারী চেকলিস্ট।",
        "source": "youtube",
        "category": "Tech & AI",
        "engagement_score": 65,
        "analytical_reasoning": "নতুন ল্যাপটপ কেনার সময় দর্শকরা দ্বিধাদ্বন্দ্বে থাকেন, তাদের সঠিক দিকনির্দেশনা দেবে এটি।"
    },
    {
        "rank": 26,
        "title": "প্লাস্টিক দূষণ রোধে পাটপণ্য তৈরিতে নতুন অগ্রগতি",
        "description": "পাট দিয়ে তৈরি পলিথিনের বিকল্প সোনালী ব্যাগ নিয়ে সাম্প্রতিক অগ্রগতি ও সম্ভাবনা।",
        "source": "prothom_alo",
        "category": "Science",
        "engagement_score": 64,
        "analytical_reasoning": "দেশীয় উদ্ভাবন ও সোনালী আঁশের গৌরব পুনরুদ্ধারের কাহিনী বাঙালি দর্শক খুব গর্বের সাথে দেখে।"
    },
    {
        "rank": 27,
        "title": "স্টেজে ভয় কাটিয়ে কথা বলার ৫টি সুবর্ণ নিয়ম",
        "description": "হাজার মানুষের সামনে ভয় কাটিয়ে কথা বলার জন্য বডি ল্যাঙ্গুয়েজ ও ভয়েস মডুলেশনের টিপস।",
        "source": "google_trends_in",
        "category": "Education",
        "engagement_score": 63,
        "analytical_reasoning": "স্টেজের ভয় দূর করতে ছাত্র ও পেশাজীবী উভয়ের জন্যই এটি চমৎকার পথপ্রদর্শক।"
    },
    {
        "rank": 28,
        "title": "ইউটিউব চ্যানেলের ভিউ বাড়াতে সঠিক এসইও (SEO) করার কৌশল",
        "description": "টাইটেল, ডেসক্রিপশন এবং কি-ওয়ার্ড ব্যবহারের মাধ্যমে কন্টেন্ট র‍্যাংক করার সেরা পদ্ধতি।",
        "source": "youtube",
        "category": "Tech & AI",
        "engagement_score": 62,
        "analytical_reasoning": "নতুন কন্টেন্ট ক্রিয়েটররা তাদের চ্যানেলের ভিউ বাড়াতে এই ভিডিওগুলো দেখতে ভালোবাসেন।"
    },
    {
        "rank": 29,
        "title": "বারান্দায় বারোমাসি কাঁচামরিচ ও টমেটো চাষ করার টিপস",
        "description": "শহরের বারান্দায় বা ছাদে অল্প জায়গায় প্রাকৃতিকভাবে সবজি উৎপাদনের পদ্ধতি।",
        "source": "sangbad_pratidin",
        "category": "Howto & Lifestyle",
        "engagement_score": 61,
        "analytical_reasoning": "ছাদবাগান ও হোম কাল্টিভেশন নিয়ে গৃহিণীদের মাঝে বেশ ভালো কৌতূহল দেখা যায়।"
    },
    {
        "rank": 30,
        "title": "মিষ্টি আলুর চমৎকার ৪টি স্বাস্থ্য উপকারিতা যা আপনার জানা উচিত",
        "description": "ভিটামিন ও খনিজে ভরপুর মিষ্টি আলু স্বাস্থ্যের জন্য অত্যন্ত উপকারী।",
        "source": "google_trends_in",
        "category": "Health",
        "engagement_score": 72,
        "analytical_reasoning": "স্বাস্থ্য সচেতন দর্শকদের মাঝে পুষ্টিকর খাবারের ভিডিও বেশ জনপ্রিয়।"
    }
]

# Helper to instantiate LLM based on model name prefix
def get_chat_model(model_name: str, temperature: float = 0.7):
    if model_name.startswith("groq:"):
        actual_model = model_name.replace("groq:", "")
        groq_api_key = os.getenv("GROQ_API_KEY") or GROQ_API_KEY
        if not groq_api_key:
            raise ValueError("GROQ_API_KEY environment variable is not set. Please configure it to use Groq models.")
        return ChatGroq(
            groq_api_key=groq_api_key,
            model=actual_model,
            temperature=temperature
        )
    else:
        return ChatOllama(
            base_url=OLLAMA_BASE_URL,
            model=model_name,
            temperature=temperature
        )

# Helper to run LLM invocation
def run_llm_prompt(system_prompt: str, human_prompt: str, model_name: str) -> str:
    if MOCK_LLM:
        return ""
    try:
        llm = get_chat_model(model_name, temperature=0.7)
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_prompt)
        ]
        response = llm.invoke(messages)
        return response.content.strip()
    except Exception as e:
        print(f"Error calling LLM {model_name}: {e}")
        raise e

# Node 1: Topic Collector
def collect_topics_node(state: WorkflowState) -> Dict[str, Any]:
    print("--- NODE: COLLECT TOPICS ---")
    raw_list = get_merged_trends()
    return {"raw_topics": raw_list}

# Node 2: Topic Ranker and Filter (Subagent 2) with Structured Output
def rank_topics_node(state: WorkflowState) -> Dict[str, Any]:
    print("--- NODE: RANK AND FILTER TOPICS (Structured Output & Custom Categories) ---")
    raw = state.get("raw_topics", [])
    model_name = state.get("model", "llama3:latest")

    if not raw or MOCK_LLM:
        print("MOCK_LLM is enabled or raw feeds are empty. Returning mock ranked topics list.")
        return {"ranked_topics": MOCK_RANKED_30_TOPICS}

    topics_str = ""
    for idx, item in enumerate(raw[:60]):
        topics_str += f"- Title: {item['title']}\n  Description: {item.get('description', '')}\n  Source: {item['source']}\n\n"

    system_prompt = (
        "You are an expert Bengali Content Strategist and AI Video Producer. Your task is to evaluate raw trending topics and rank the top 30.\n"
        "Here are the strict filtering and ranking guidelines:\n"
        "1. STRICTLY FILTER OUT all political topics, political figures, government policy debates, election news, and crime reports.\n"
        "2. STRICTLY PRIORITIZE YouTube source topics (indicated by sources containing 'youtube'). YouTube-native topics are most important because the end goal is to create and upload engaging content directly to YouTube.\n"
        "3. Prioritize Target Audiences in this exact order:\n"
        "   - First Priority: Indian YouTube Audience (both general trends adaptable to Bengali, and Indian Bengali-speaking viewers in West Bengal/other states).\n"
        "   - Second Priority: General Bengali Audience (universal topics that resonate with all Bengali speakers).\n"
        "   - Third Priority: Bangladeshi YouTube Audience.\n"
        "4. Focus on, categorize, and rank the top 30 topics based on these exact targeted categories and subtopics:\n"
        "   - Tech & AI: Smartphones, gadgets, AI tools, cybersecurity, software tips, coding\n"
        "   - Science: Space, discoveries, biology, physics, inventions\n"
        "   - Howto & Lifestyle: Food recipes, home decor, gardening, parenting, relationship tips\n"
        "   - Gaming: Game reviews, esports, gaming tips\n"
        "   - Education: Study hacks, language learning, career guidance, competitive exam tips\n"
        "   - Travel & Food: Destinations, local cuisine, street food, budget travel\n"
        "   - Art & Creativity: Drawing, photography, music production, film-making\n"
        "   - Motivation: Life hacks, productivity, self-improvement, success stories\n"
        "   - Podcasts: Interview-style discussions, life stories\n"
        "   - Safe Pranks & Comedy: Harmless pranks, stand-up, relatable comedy skits\n"
        "   - People & Blogs: Vlogs, daily life stories, community events\n"
        "5. Provide a creative, click-worthy Bengali title for each topic.\n"
        "6. Provide a brief description in Bengali that can be used as a video outline.\n"
        "7. Ensure the ranking favors YouTube-first trending content with high viral potential for the target Indian & Bengali audiences.\n\n"
        "Output ONLY as a valid JSON object with this structure:\n"
        "{\n"
        "  \"topics\": [\n"
        "    {\n"
        "      \"rank\": 1,\n"
        "      \"title\": \"Bengali title here\",\n"
        "      \"description\": \"Brief video outline in Bengali\",\n"
        "      \"source\": \"source_name\",\n"
        "      \"category\": \"Category Name\",\n"
        "      \"engagement_score\": 95,\n"
        "      \"analytical_reasoning\": \"Why this topic is trending and its specific Bengali/Indian appeal\"\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    human_prompt = f"Here are the raw trending topics to rank:\n\n{topics_str}\n\nRank the top 30 topics as per the guidelines."

    try:
        llm = get_chat_model(model_name, temperature=0.3)
        structured_llm = llm.with_structured_output(TopicAnalysisResponse)
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_prompt)
        ]
        result = structured_llm.invoke(messages)
        if result and result.topics:
            ranked = [t.model_dump() for t in result.topics]
            return {"ranked_topics": ranked}
    except Exception as e:
        print(f"Structured output LLM error: {e}")

    print("Using mock ranked topics list fallback.")
    return {"ranked_topics": MOCK_RANKED_30_TOPICS}


def generate_dynamic_mock_script(topic: str, model_name: str = "llama3:latest") -> str:
    # If MOCK_LLM is False, call the LLM using the specified Shorts creation prompt
    print(f"--- NODE: GENERATE DYNAMIC MOCK SCRIPT FOR TOPIC: {topic} ---")
    if not MOCK_LLM:
        system_prompt = (
            "Create a highly engaging Bengali YouTube Shorts script.\n\n"
            "Step 1:\n"
            "Determine the most suitable content style from:\n"
            "* Storytelling\n"
            "* Listicle\n"
            "* Mystery\n"
            "* Problem-Solution\n"
            "* Comparison\n"
            "* Timeline\n"
            "* Fact-Based\n"
            "* Future Prediction\n"
            "* Myth vs Reality\n\n"
            "Step 2:\n"
            "Determine the best emotional tone.\n\n"
            "Step 3:\n"
            "Create a complete faceless YouTube Shorts script.\n\n"
            "Requirements:\n"
            "* Strong hook within first 3 seconds\n"
            "* Retention focused\n"
            "* No face reveal required\n"
            "* Visuals must be AI-image/video friendly\n"
            "* Natural spoken Bengali\n"
            "* Avoid boring educational language\n"
            "* Avoid generic CTA\n"
        )
        human_prompt = f"Topic:\n{topic}"
        try:
            llm = get_chat_model(model_name, temperature=0.7)
            structured_llm = llm.with_structured_output(ScriptOutput)
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=human_prompt)
            ]
            result = structured_llm.invoke(messages)
            if result:
                lines = []
                lines.append(f"ভিডিওর শিরোনাম: {result.video_title}")
                lines.append(f"ধরণ: {result.category}")
                lines.append(f"টোন: {result.tone}")
                lines.append("")
                for scene in result.scenes:
                    lines.append(scene.timestamp)
                    lines.append(f"সেকশন: {scene.section}")
                    lines.append(f"ভিজুয়াল: {scene.visual}")
                    lines.append(f"ব্যাকগ্রাউন্ড মিউজিক: {scene.bg_music}")
                    lines.append(f"ভয়েস-ওভার: {scene.voice_over}")
                    lines.append("")
                return "\n".join(lines).strip()
        except Exception as e:
            print(f"generate_dynamic_mock_script LLM call failed: {e}")

    # Fallback/Mock Mode (when MOCK_LLM is True or LLM fails)
    topic_desc = "আজকালকার জীবনে এই বিষয়ের ব্যবহার অত্যন্ত বৃদ্ধি পেয়েছে।"
    topic_category = "Tech & AI"
    try:
        for t in MOCK_RANKED_30_TOPICS:
            if t["title"].lower() == topic.lower() or topic.lower() in t["title"].lower() or t["title"].lower() in topic.lower():
                topic_desc = t["description"]
                topic_category = t["category"]
                break
    except:
        pass

    script_str = f"""ভিডিওর শিরোনাম: {topic}
ধরণ: Myth vs Reality
টোন: Relatable & Informative

[০:০০ - ০:১০]
সেকশন: হুক (Hook) ও ভূমিকা
ভিজুয়াল: A young person looking at their smartphone, glowing screen, dark ambient bedroom, high resolution.
ব্যাকগ্রাউন্ড মিউজিক: হালকা ও আকর্ষক পপ মিউজিক।
ভয়েস-ওভার: সকালে চোখ খোলার আগে আমাদের হাত কী খোঁজে জানেন? ঈশ্বর বা বাবা-মায়ের আশীর্বাদ নয়, আমাদের হাত খোঁজে—মোবাইল ফোন!

[০:১০ - ০:২৫]
সেকশন: সমস্যা ও বাস্তব চিত্র
ভিজুয়াল: A high-tech digital workspace showcasing concepts related to {topic_category}, 3D render style, vibrant colors.
ব্যাকগ্রাউন্ড মিউজিক: কিছুটা গম্ভীর ও চিন্তাভাবনামূলক টিউন।
ভয়েস-ওভার: প্রথমে আমাদের বুঝতে হবে যে, {topic} কেন এত গুরুত্বপূর্ণ হয়ে উঠেছে। {topic_desc} এর ব্যবহার আমাদের কাজ সহজ করে দেয় এবং আমাদের সময় বাঁচায়।

[০:২৫ - ০:৪০]
সেকশন: গভীর বিশ্লেষণ
ভিজুয়াল: A close up of a hand holding a modern smartphone, glowing screen with notifications, dark background.
ব্যাকগ্রাউন্ড মিউজিক: দ্রুত এবং কিছুটা রহস্যময় ইলেকট্রনিক বিট।
ভয়েস-ওভার: তবে প্রযুক্তিকে অতিরিক্ত ব্যবহারের কিছু নেতিবাচক দিকও কিন্তু রয়েছে যা আমাদের অমূল্য সময় গিলে খাচ্ছে।

[০:৪০ - ০:৫৫]
সেকশন: সমাধান ও ইতিবাচক দিক
ভিজুয়াল: A focused student studying at a wooden desk with a notebook and laptop, warm atmospheric lighting.
ব্যাকগ্রাউন্ড মিউজিক: পজিティブ এবং মোティブেশনাল পিয়ানো মিউজিক।
ভয়েস-ওভার: তবে সঠিক আত্মনিয়ন্ত্রণ এবং প্রযুক্তির পরিমিত ব্যবহারই কিন্তু আমাদের এই সমস্যা থেকে মুক্তি দিতে পারে এবং আমাদের জীবনকে আরও সফল করে তুলতে পারে।

[০:৫৫ - ১:০০]
সেকশন: সমাপ্তি (Outro / Call to Action)
ভিজুয়াল: Modern 3D render of YouTube Like and Subscribe buttons floating in the air, glowing neon lights.
ব্যাকগ্রাউন্ড মিউজিক: শান্ত এবং মিষ্টি সুর।
ভয়েস-ওভার: তাই প্রযুক্তিকে বুদ্ধিমানের মতো ব্যবহার করুন। ভিডিওটি ভালো লাগলে লাইক ও সাবস্ক্রাইব করতে ভুলবেন না!
"""
    return script_str


# Helper to classify roll type and asset type based on visual description
def classify_roll_and_asset(visual_desc: str, index: int) -> tuple[str, str]:
    desc_lower = visual_desc.lower()
    
    a_roll_keywords = ["বক্তা", "ক্যামেরা", "সরাসরি", "অভিনেতা", "talking to camera", "host", "speaker", "presenter", "face", "portrait"]
    is_a_roll = any(kw in desc_lower for kw in a_roll_keywords)
    
    graphic_keywords = ["লেখা", "টাইটেল", "টেক্সট", "ইনফোগ্রাফিক", "স্ক্রিনে লেখা", "overlay", "graphic", "text", "words", "chart", "infographic", "button"]
    is_graphic = any(kw in desc_lower for kw in graphic_keywords)
    
    photo_keywords = ["ছবি", "স্থির", "স্থিরচিত্র", "photo", "still", "image", "diagram"]
    is_photo = any(kw in desc_lower for kw in photo_keywords)
    
    roll = "A-Roll" if is_a_roll else "B-Roll"
    
    if is_graphic:
        asset = "Graphic"
    elif is_photo:
        asset = "Photo"
    else:
        asset = "Video"
        
    return roll, asset

# Helper to parse script structure into scenes list
def parse_script_to_scenes(script: str) -> List[Dict[str, Any]]:
    # Normalize Bengali digits to English digits
    def bengali_to_english_digits(text: str) -> str:
        mapping = {
            '০': '0', '১': '1', '২': '2', '৩': '3', '৪': '4',
            '৫': '5', '৬': '6', '৭': '7', '৮': '8', '৯': '9'
        }
        for b, e in mapping.items():
            text = text.replace(b, e)
        return text

    # Regex to find scenes matching [Time - Time] Title
    pattern = re.compile(
        r'\[([0-9০-৯]+:[0-9০-৯]+|[0-9০-৯]+)\s*-\s*([0-9০-৯]+:[0-9০-৯]+|[0-9০-৯]+)\]\s*(.*?)(?=\[(?:[0-9০-৯]+:[0-9০-৯]+|[0-9০-৯]+)\s*-\s*(?:[0-9০-৯]+:[0-9০-৯]+|[0-9০-৯]+)\]|$)',
        re.DOTALL | re.IGNORECASE
    )
    
    matches = pattern.findall(script)
    scenes = []
    
    for idx, match in enumerate(matches):
        start_raw = match[0]
        end_raw = match[1]
        content = match[2].strip()
        
        # Convert timestamps to English digits
        start_eng = bengali_to_english_digits(start_raw)
        end_eng = bengali_to_english_digits(end_raw)
        
        # Convert to seconds
        def to_seconds(t_str: str) -> int:
            if ':' in t_str:
                parts = t_str.split(':')
                return int(parts[0]) * 60 + int(parts[1])
            try:
                return int(t_str)
            except ValueError:
                return 0
                
        start_sec = to_seconds(start_eng)
        end_sec = to_seconds(end_eng)
        duration = max(5, end_sec - start_sec)
        
        # Extract fields using flexible regex keys (supporting visual: or visual (দৃশ্য):)
        section_match = re.search(r'সেকশন:\s*(.*?)(?=\n\s*(?:ভিজুয়াল|ব্যাকগ্রাউন্ড\s*মিউজিক|ভয়েস-ওভার|\[)|$)', content, re.DOTALL | re.IGNORECASE)
        visual_match = re.search(r'ভিজুয়াল\s*(?:\(দৃশ্য\))?:\s*(.*?)(?=\n\s*(?:সেকশন|ব্যাকগ্রাউন্ড\s*মিউজিক|ভয়েস-ওভার|\[)|$)', content, re.DOTALL | re.IGNORECASE)
        music_match = re.search(r'ব্যাকগ্রাউন্ড\s*মিউজিক:\s*(.*?)(?=\n\s*(?:সেকশন|ভিজুয়াল|ভয়েস-ওভার|\[)|$)', content, re.DOTALL | re.IGNORECASE)
        voice_match = re.search(r'ভয়েস-ওভার\s*(?:\(কথা\))?:\s*(.*?)(?=\n\s*(?:সেকশন|ভিজুয়াল|ব্যাকগ্রাউন্ড\s*মিউজিক|\[)|$)', content, re.DOTALL | re.IGNORECASE)
        
        section = section_match.group(1).strip() if section_match else f"Scene {idx+1}"
        visual = visual_match.group(1).strip() if visual_match else "ভিজুয়াল দৃশ্য পাওয়া যায়নি"
        music = music_match.group(1).strip() if music_match else "মৃদু সুর"
        voice = voice_match.group(1).strip() if voice_match else "কোন ভয়েস-ওভার নেই"
        
        # Clean quotes from voice-over
        voice = voice.strip('"').strip("'").strip('“').strip('”')
        
        # Classify roll and asset type
        roll_type, asset_type = classify_roll_and_asset(visual, idx)
        
        # Generate English image prompt based on visual keywords
        image_prompt = visual
        if any(ord(c) > 127 for c in visual):
            image_prompt = f"A high-quality scene depicting {section}"
            if roll_type == "A-Roll":
                image_prompt = "A professional host speaking directly to the camera in a modern tech studio setup, high resolution"
            elif "মোবাইল" in visual or "ফোন" in visual or "screen" in visual.lower():
                image_prompt = "A close up of a hand holding a modern smartphone, glowing screen with notifications, dark background"
            elif "পরিবার" in visual or "টেবিল" in visual:
                image_prompt = "A family sitting at a dining table, everyone staring at their smartphone screens, cold lighting"
            elif "ঘড়ি" in visual or "রাত" in visual:
                image_prompt = "A young person lying in bed late at night scrolling on a glowing phone screen, tired face, cinematic lighting"
            elif "পড়াশোনা" in visual or "ডেস্ক" in visual:
                image_prompt = "A focused student studying at a wooden desk with a notebook and laptop, warm atmospheric lighting"
            elif "লাইক" in visual or "সাবস্ক্রাইব" in visual:
                image_prompt = "A 3D render of a YouTube subscribe button and like button, clean vector graphics"

        scenes.append({
            "scene_number": idx + 1,
            "duration": duration,
            "roll_type": roll_type,
            "asset_type": asset_type,
            "description": visual,
            "bg_music": music,
            "image_prompt": image_prompt,
            "narration": voice
        })
        
    if not scenes:
        # Fallback if no timestamps were matched
        paragraphs = [p.strip() for p in script.split('\n\n') if p.strip()]
        for idx, p in enumerate(paragraphs):
            visual = f"Visual scene illustrating part {idx+1}"
            narration = p
            vis_match = re.search(r'(?:ভিজুয়াল|দৃশ্য|Visual):\s*(.*?)(?=\n|$)', p)
            if vis_match:
                visual = vis_match.group(1)
                narration = re.sub(r'(?:ভিজুয়াল|দৃশ্য|Visual):\s*.*', '', p).strip()
            
            narration = re.sub(r'^(?:ভয়েস-ওভার|ন্যারেটর|সংবাদদাতা|স্পিকার):\s*', '', narration)
            
            roll_type, asset_type = classify_roll_and_asset(visual, idx)
            scenes.append({
                "scene_number": idx + 1,
                "duration": max(5, min(15, int(len(narration.split()) / 2.5) if narration else 5)),
                "roll_type": roll_type,
                "asset_type": asset_type,
                "description": visual,
                "bg_music": "মৃদু সুর",
                "image_prompt": visual if not any(ord(c) > 127 for c in visual) else "A highly detailed cinematic scene illustration",
                "narration": narration
            })
            
    return scenes

# LLM API: Script Generation
def generate_script_llm(topic: str, model_name: str, duration_type: str = "short") -> str:
    print(f"--- GENERATING SCRIPT FOR TOPIC: {topic} ({model_name}, {duration_type}) ---")
    return generate_dynamic_mock_script(topic, model_name)
def refine_script_llm(current_script: str, feedback: str, model_name: str) -> str:
    print(f"--- REFINING SCRIPT WITH FEEDBACK: {feedback} ---")
    if MOCK_LLM:
        return current_script + f"\n\n[এডিটর নোট: স্ক্রিপ্ট সংশোধন করা হয়েছে প্রতিক্রিয়া অনুযায়ী: '{feedback}']"

    system_prompt = (
        "You are an expert Bengali scriptwriter. The user is not satisfied with the current script and wants changes.\n"
        "Please rewrite the script incorporating their feedback. Return the response using the structured format.\n"
    )
    human_prompt = (
        f"Here is the current script:\n{current_script}\n\n"
        f"User feedback/changes required: {feedback}\n\n"
        f"Provide the updated Bengali script:"
    )
    
    try:
        llm = get_chat_model(model_name, temperature=0.5)
        structured_llm = llm.with_structured_output(ScriptOutput)
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_prompt)
        ]
        result = structured_llm.invoke(messages)
        if result:
            lines = []
            lines.append(f"ভিডিওর শিরোনাম: {result.video_title}")
            lines.append(f"ধরণ: {result.category}")
            lines.append(f"টোন: {result.tone}")
            lines.append("")
            for scene in result.scenes:
                lines.append(scene.timestamp)
                lines.append(f"সেকশন: {scene.section}")
                lines.append(f"ভিজুয়াল: {scene.visual}")
                lines.append(f"ব্যাকগ্রাউন্ড মিউজিক: {scene.bg_music}")
                lines.append(f"ভয়েস-ওভার: {scene.voice_over}")
                lines.append("")
            return "\n".join(lines).strip()
    except Exception as e:
        print(f"Script refinement LLM error: {e}")
    return current_script

# LLM API: Scene Breakdown
def generate_scenes_llm(script: str, model_name: str) -> List[Dict[str, Any]]:
    print(f"--- GENERATING SCENE BREAKDOWN ---")
    if MOCK_LLM:
        scenes = parse_script_to_scenes(script)
        if scenes:
            return scenes
        return parse_script_to_scenes(generate_dynamic_mock_script("কৃত্রিম বুদ্ধিমত্তা (AI) কীভাবে আপনার ক্যারিয়ার পরিবর্তন করবে?"))

    system_prompt = (
        "You are an expert video director. Your job is to break down a Bengali YouTube script into visual scenes.\n"
        "For each distinct section of the script, create a scene object containing:\n"
        "1. scene_number (integer)\n"
        "2. duration (integer in seconds)\n"
        "3. roll_type (string, either 'A-Roll' or 'B-Roll')\n"
        "4. asset_type (string, one of 'Video', 'Photo', 'Graphic')\n"
        "5. description (detailed explanation of the visual in Bengali)\n"
        "6. bg_music (description of the background music in Bengali)\n"
        "7. image_prompt (a highly descriptive visual prompt written in English for Stable Diffusion/Midjourney to generate this image)\n"
        "8. narration (the exact Bengali sentence spoken in this scene)\n\n"
        "Output the result strictly as a valid JSON array of scene objects. Do not include any markdown wrap (like ```json) or other conversational wrapper text. The JSON format:\n"
        "[\n"
        "  {\n"
        "    \"scene_number\": 1,\n"
        "    \"duration\": 10,\n"
        "    \"roll_type\": \"B-Roll\",\n"
        "    \"asset_type\": \"Video\",\n"
        "    \"description\": \"...\",\n"
        "    \"bg_music\": \"...\",\n"
        "    \"image_prompt\": \"...\",\n"
        "    \"narration\": \"...\"\n"
        "  }\n"
        "]"
    )
    
    try:
        content = run_llm_prompt(system_prompt, f"Break down this script into scenes:\n\n{script}", model_name)
        json_match = re.search(r'\[\s*\{.*\}\s*\]', content, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(0))
        scenes = parse_script_to_scenes(script)
        if scenes:
            return scenes
    except Exception as e:
        print(f"Scene breakdown LLM error: {e}")
        scenes = parse_script_to_scenes(script)
        if scenes:
            return scenes
    return parse_script_to_scenes(generate_dynamic_mock_script("কৃত্রিম বুদ্ধিমত্তা (AI) কীভাবে আপনার ক্যারিয়ার পরিবর্তন করবে?"))

# Build the Graph
workflow = StateGraph(WorkflowState)
workflow.add_node("collect_topics", collect_topics_node)
workflow.add_node("rank_topics", rank_topics_node)
workflow.set_entry_point("collect_topics")
workflow.add_edge("collect_topics", "rank_topics")
workflow.add_edge("rank_topics", END)

app_graph = workflow.compile()

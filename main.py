
import asyncio
import os
import re
import subprocess
import textwrap
from datetime import datetime, timezone
from pathlib import Path

import feedparser
import edge_tts
from PIL import Image, ImageDraw, ImageFont

OUTPUT = Path("output")
OUTPUT.mkdir(exist_ok=True)

RSS_FEEDS = [
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "https://feeds.arstechnica.com/arstechnica/technology-lab"
]

WIDTH, HEIGHT = 1080, 1920
VOICE = "en-US-GuyNeural"


def get_font(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for path in paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", value).strip()


def get_news():
    articles = []
    for url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for item in feed.entries[:5]:
                title = clean_text(item.get("title", ""))
                summary = clean_text(
                    item.get("summary", item.get("description", ""))
                )
                source = clean_text(feed.feed.get("title", "Tech News"))

                if title and summary:
                    articles.append({
                        "title": title,
                        "summary": summary[:650],
                        "source": source,
                        "url": item.get("link", "")
                    })
        except Exception as error:
            print("Feed error:", error)

    # Remove duplicate headlines
    unique = {}
    for article in articles:
        unique[article["title"].lower()] = article

    return list(unique.values())[:3]


def make_script(articles):
    if not articles:
        return None, []

    parts = [
        "Welcome to FutureByte. Discover what comes next.",
        "Here are three technology stories you should know about."
    ]

    for number, article in enumerate(articles, 1):
        parts.append(
            f"Story number {number}. {article['title']}. "
            f"According to {article['source']}, "
            f"{article['summary']}"
        )

    parts.append(
        "These are the latest stories collected from the sources "
        "mentioned in this video. Always check the original reports "
        "for full details. Subscribe to FutureByte for more technology updates."
    )

    return " ".join(parts), articles


def create_slide(title, subtitle, number):
    image = Image.new("RGB", (WIDTH, HEIGHT), (7, 13, 30))
    draw = ImageDraw.Draw(image)

    # Simple futuristic background
    for y in range(HEIGHT):
        shade = int(18 + (y / HEIGHT) * 24)
        draw.line((0, y, WIDTH, y), fill=(5, shade, 55))

    draw.rectangle((65, 90, 1015, 1830), outline=(0, 180, 255), width=4)

    draw.text((100, 140), "FUTUREBYTE", font=get_font(58, True),
              fill=(0, 210, 255))
    draw.text((100, 280), f"TECH UPDATE  /  {number}",
              font=get_font(32, True), fill=(255, 190, 40))

    y = 520
    for line in textwrap.wrap(title, width=22):
        draw.text((100, y), line, font=get_font(66, True),
                  fill="white")
        y += 88

    y += 70
    for line in textwrap.wrap(subtitle[:260], width=34):
        draw.text((100, y), line, font=get_font(36),
                  fill=(195, 215, 235))
        y += 55

    draw.text((100, 1690), "DISCOVER WHAT COMES NEXT",
              font=get_font(30, True), fill=(0, 210, 255))

    path = OUTPUT / f"slide_{number}.png"
    image.save(path)
    return path


async def create_voice(script):
    audio_path = OUTPUT / "voice.mp3"
    communicate = edge_tts.Communicate(script, VOICE)
    await communicate.save(str(audio_path))
    return audio_path


def create_video(articles, audio_path):
    slides = []

    intro = create_slide(
        "Discover What Comes Next",
        "AI, robotics, science and future technology.",
        1
    )
    slides.append(intro)

    for index, article in enumerate(articles, 2):
        slides.append(
            create_slide(article["title"], article["summary"], index)
        )

    outro = create_slide(
        "Stay Curious. Stay Ahead.",
        "Subscribe to FutureByte.",
        len(slides) + 1
    )
    slides.append(outro)

    # Create a slideshow video using FFmpeg
    duration_per_slide = 7
    inputs = []
    for slide in slides:
        inputs.extend([
            "-loop", "1",
            "-t", str(duration_per_slide),
            "-i", str(slide)
        ])

    filter_parts = []
    for i in range(len(slides)):
        filter_parts.append(
            f"[{i}:v]scale={WIDTH}:{HEIGHT},"
            f"setsar=1,fps=25,format=yuv420p[v{i}]"
        )

    concat_inputs = "".join(f"[v{i}]" for i in range(len(slides)))
    filter_parts.append(
        f"{concat_inputs}concat=n={len(slides)}:v=1:a=0[outv]"
    )

    silent_video = OUTPUT / "silent.mp4"
    command = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[outv]",
        "-an",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        str(silent_video)
    ]

    subprocess.run(command, check=True)

    final_video = OUTPUT / "FutureByte_video.mp4"
    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(silent_video),
        "-i", str(audio_path),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac",
        "-shortest",
        "-movflags", "+faststart",
        str(final_video)
    ], check=True)

    return final_video


async def main():
    print("FutureByte automation started")

    articles = get_news()
    if not articles:
        print("No news articles found. Stopping.")
        return

    script, articles = make_script(articles)

    with open(OUTPUT / "script.txt", "w", encoding="utf-8") as file:
        file.write(script)

    audio = await create_voice(script)
    video = create_video(articles, audio)

    print("Video created:", video)
    print("Please review facts, audio and sources before publishing.")


if __name__ == "__main__":
    asyncio.run(main())

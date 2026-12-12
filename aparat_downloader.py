
import re
import requests
from pathlib import Path
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor

BASE_DIR = Path.home() / "Downloads" / "Aparat"
BASE_DIR.mkdir(parents=True, exist_ok=True)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
    "Referer": "https://www.aparat.com/"
})


def safe_name(name):
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    return name.strip(" .")[:150] or "video"


def get_playlist(playlist_id):
    url = (
        "https://www.aparat.com/api/fa/v1/video/playlist/one/"
        f"playlist_id/{playlist_id}"
    )

    response = SESSION.get(url, timeout=30)
    response.raise_for_status()
    data = response.json()

    title = data["data"]["attributes"]["title"]
    videos = [
        item for item in data.get("included", [])
        if item.get("type") == "Video"
    ]

    return title, videos


def get_best_video(video_id):
    url = (
        "https://www.aparat.com/api/fa/v1/video/video/show/"
        f"videohash/{video_id}"
    )

    response = SESSION.get(url, timeout=30)
    response.raise_for_status()

    formats = response.json()["data"]["attributes"]["file_link_all"]

    if not formats:
        raise ValueError("No downloadable formats found")

    def quality_number(item):
        match = re.search(r"\d+", item.get("profile", ""))
        return int(match.group()) if match else 0

    best = max(formats, key=quality_number)

    urls = best.get("urls", [])
    if not urls:
        raise ValueError("No video URL found")

    return urls[0], best.get("profile", "Unknown")


def download_video(index, video, folder):
    title = video["attributes"].get("title", f"Video {index}")
    video_id = video["attributes"]["uid"]

    filename = f"{index:03d} - {safe_name(title)}.mp4"
    output = folder / filename

    if output.exists():
        print(f"[SKIP] {filename}")
        return

    try:
        video_url, quality = get_best_video(video_id)

        print(f"\n[{index}] Downloading: {title} ({quality})")

        with SESSION.get(
            video_url,
            stream=True,
            timeout=(30, 120)
        ) as response:

            response.raise_for_status()
            total = int(response.headers.get("content-length", 0))
            downloaded = 0

            with open(output, "wb") as file:
                for chunk in response.iter_content(1024 * 256):
                    if not chunk:
                        continue

                    file.write(chunk)
                    downloaded += len(chunk)

                    if total:
                        percent = downloaded * 100 / total
                        print(
                            f"\r{filename[:35]}: {percent:.1f}%",
                            end="",
                            flush=True
                        )

        print(f"\n[DONE] {filename}")

    except Exception as error:
        if output.exists():
            output.unlink()

        print(f"\n[ERROR] {title}: {error}")


def main():
    print("=" * 50)
    print("       APARAT PLAYLIST DOWNLOADER")
    print("=" * 50)

    playlist_url = input("\nPlaylist URL: ").strip()

    match = re.search(
        r"/playlist/(\d+)",
        urlparse(playlist_url).path
    )

    if not match:
        print("Invalid Aparat playlist URL.")
        input("Press Enter to exit...")
        return

    playlist_id = match.group(1)

    try:
        print("\nGetting playlist information...")

        title, videos = get_playlist(playlist_id)

        if not videos:
            print("No videos found in playlist.")
            return

        folder = BASE_DIR / safe_name(title)
        folder.mkdir(parents=True, exist_ok=True)

        print(f"\nPlaylist: {title}")
        print(f"Videos found: {len(videos)}")
        print(f"Save location: {folder}")

        confirm = input("\nStart download? (y/n): ").lower()

        if confirm != "y":
            return

        for index, video in enumerate(videos, start=1):
            download_video(index, video, folder)

        print("\nDownload process finished.")
        print(f"Files saved in: {folder}")

    except Exception as error:
        print(f"\nPlaylist error: {error}")

    input("\nPress Enter to exit...")


if __name__ == "__main__":
    main()

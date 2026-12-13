from pathlib import Path
import time

import requests


CATEGORY_KEYWORDS = {
    "限速50": "限速50交通标志",
    "禁止通行": "禁止通行交通标志",
    "直行": "直行交通标志",
    "左转": "左转交通标志",
    "注意行人": "注意行人交通标志",
    "其他物体": "广告牌 路灯 建筑物",
}


class BaiduImageSpider:
    BASE_URL = "https://image.baidu.com/search/acjson"

    def __init__(self, category, keyword, pages=5, per_page=30, save_root="traffic_sign_images"):
        self.category = category
        self.keyword = keyword
        self.pages = pages
        self.per_page = per_page
        self.save_dir = Path(save_root) / category
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
                "Referer": "https://image.baidu.com/",
            }
        )

    @staticmethod
    def fix_image_url(url):
        if not url:
            return None
        url = url.strip()
        if url.startswith("//"):
            return f"https:{url}"
        if url.startswith("http://"):
            return f"https://{url[7:]}"
        if url.startswith("https://"):
            return url
        return None

    def get_image_urls(self, page):
        params = {
            "tn": "resultjson_com",
            "word": self.keyword,
            "pn": page * self.per_page,
            "rn": self.per_page,
            "ala": 0,
            "nojc": 0,
            "newReq": 1,
        }
        try:
            response = self.session.get(self.BASE_URL, params=params, timeout=15)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            print(f"第 {page + 1} 页请求失败：{exc}")
            return []

        if payload.get("antiFlag"):
            print("百度接口触发了反爬限制，请稍后重试或更新请求参数。")
            return []

        data = payload.get("data", [])
        if isinstance(data, dict):
            data = data.get("images", [])
        if not isinstance(data, list):
            return []

        urls = []
        for item in data:
            if not isinstance(item, dict):
                continue
            raw_url = (
                item.get("thumburl")
                or item.get("thumbURL")
                or item.get("objurl")
                or item.get("objURL")
                or item.get("middleURL")
            )
            url = self.fix_image_url(raw_url)
            if url:
                urls.append(url)
        return urls

    def download_image(self, url, index):
        target = self.save_dir / f"{self.category}_{index}.jpg"
        partial = target.with_suffix(".jpg.part")
        try:
            with self.session.get(url, stream=True, timeout=(10, 20)) as response:
                response.raise_for_status()
                content_type = response.headers.get("Content-Type", "").lower()
                if not content_type.startswith("image/"):
                    print(f"跳过非图片响应：{url}")
                    return False
                with partial.open("wb") as file:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            file.write(chunk)
            if partial.stat().st_size == 0:
                partial.unlink(missing_ok=True)
                return False
            partial.replace(target)
            return True
        except (requests.RequestException, OSError) as exc:
            partial.unlink(missing_ok=True)
            print(f"图片下载失败：{url}（{exc}）")
            return False

    def run(self):
        print(f"开始爬取「{self.category}」图片...")
        downloaded = 0
        try:
            for page in range(self.pages):
                urls = self.get_image_urls(page)
                if not urls:
                    print(f"第 {page + 1} 页未获取到图片链接，停止当前类别。")
                    break
                for url in urls:
                    if self.download_image(url, downloaded + 1):
                        downloaded += 1
                        print(f"\r已下载 {downloaded} 张", end="", flush=True)
                    time.sleep(0.3)
                print()
                time.sleep(1.5)
        finally:
            self.session.close()
        print(f"「{self.category}」爬取完成，共下载 {downloaded} 张图片")
        return downloaded


def main():
    total = 0
    for category, keyword in CATEGORY_KEYWORDS.items():
        spider = BaiduImageSpider(category, keyword)
        total += spider.run()
    print(f"所有交通路牌图片爬取完成，共下载 {total} 张。")
    print("图片保存在 ./traffic_sign_images/ 目录下，请在训练前人工清洗数据。")


if __name__ == "__main__":
    main()

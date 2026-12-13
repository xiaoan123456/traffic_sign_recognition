from pathlib import Path
import runpy


def main():
    script_path = Path(__file__).with_name("1.download_data.py")
    namespace = runpy.run_path(str(script_path))
    spider_class = namespace["BaiduImageSpider"]
    spider = spider_class("限速50", "限速50交通标志")
    spider.run()


if __name__ == "__main__":
    main()

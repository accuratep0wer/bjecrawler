# Newspaper crawlers

`BJNewsCrawler.py` downloads [新京报](https://epaper.bjnews.com.cn/) as one PDF using the publisher's full-resolution page scans in reading order.

```sh
python3 -m pip install -r requirements.txt
python3 BJNewsCrawler.py --output-dir ./downloads
```

Use the same command for daily scheduled runs. It uses the current date in Beijing and saves `XinJingBao_YYYYMMDD.pdf`. If the file already exists, the crawler reuses it. If the publisher has no issue for that date, the crawler reports it and creates no file. A failed download exits with an error.

To download an issue for a specific date, add `--date YYYY-MM-DD`.

`BENCrawler.py` is the original 北京晚报 crawler.

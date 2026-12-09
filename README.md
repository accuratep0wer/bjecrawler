# Newspaper crawlers

## 京报网 editions

`BJDCrawler.py` downloads the five papers in [京报网 电子报](https://www.bjd.com.cn/common/v2/epaper.shtml). It uses the dated publisher edition to find all pages in reading order, including editions with skipped page numbers.

| Paper | `--paper` | Official edition page |
| --- | --- | --- |
| 北京日报 | `bjrb` | [北京日报](https://www.bjd.com.cn/bjrb/dzb) |
| 北京晚报 | `bjwb` | [北京晚报](https://bjrbdzb.bjd.com.cn/bjwb/paperindex.htm) |
| 北京城市副中心报 | `fzxb` | [北京城市副中心报](https://bjrbdzb.bjd.com.cn/fzxb/paperindex.htm) |
| 北京商报 | `bjsb` | [北京商报](https://bjsbdzb.bjd.com.cn/bjsb/paperindex.htm) |
| 北京青年报 | `bjqn` | [北京青年报](https://bqbdzb.bjd.com.cn/bjqn/paperindex.htm) |

Install dependencies with Python 3.9 or later and make sure `curl` is on your PATH.

```sh
python3 -m pip install -r requirements.txt
python3 BJDCrawler.py --output-dir ./downloads
```

Each published issue goes in `downloads/YYYY-MM-DD/<paper>/`, with a PDF for each page in `pages/`, a merged issue PDF, and `sources.json` containing the edition URL and the verified asset URL for every page. The crawler saves publisher PDFs as supplied and converts the publisher's scan when a page PDF is unavailable.

Run daily after 北京晚报 has had time to publish, for example at 18:00 Beijing time. The default date is today in Beijing. A missing edition is skipped, and a failed download reports an error while the other papers continue. Existing complete issues are reused.

For a specific date or publication, add `--date YYYY-MM-DD` or `--paper <paper>`. Repeat `--paper` to select more than one paper.

## 新京报

`BJNewsCrawler.py` downloads [新京报](https://epaper.bjnews.com.cn/) as one PDF using the publisher's full-resolution page scans in reading order.

```sh
python3 BJNewsCrawler.py --output-dir ./downloads
```

Use the same command for daily scheduled runs. It uses the current date in Beijing and saves `XinJingBao_YYYYMMDD.pdf`. If the file already exists, the crawler reuses it. If the publisher has no issue for that date, the crawler reports it and creates no file. A failed download exits with an error.

To download an issue for a specific date, add `--date YYYY-MM-DD`.

The original `BENCrawler.py` uses the legacy 北京晚报 archive. Use `BJDCrawler.py --paper bjwb` for the current edition.

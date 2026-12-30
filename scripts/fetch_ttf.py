"""抓歐洲天然氣 TTF 近月期貨每日收盤（Yahoo Finance TTF=F，免費、不需金鑰），寫入 ttf.json。
由 GitHub Actions 每天執行；網頁只讀 ttf.json，不在瀏覽器裡呼叫任何付費 API。"""
import json, os, sys, time, urllib.request
from datetime import datetime, timezone, timedelta

TPE = timezone(timedelta(hours=8))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ttf.json')
HOSTS = ['query1.finance.yahoo.com', 'query2.finance.yahoo.com']
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'}

def fetch_yf():
    """備援：yfinance 會先取得 Yahoo 的 cookie 再抓，可避開 GitHub 機房 IP 常見的 429。"""
    import yfinance as yf
    df = yf.Ticker('TTF=F').history(period='6mo', interval='1d', auto_adjust=False)
    out = {}
    for idx, row in df.iterrows():
        c = row.get('Close')
        if c is None or c != c: continue
        out[idx.strftime('%Y-%m-%d')] = round(float(c), 3)  # 索引已是交易所當地時間
    if len(out) < 5: raise RuntimeError('yfinance 資料太少')
    return out

def fetch():
    try:
        return fetch_direct()
    except SystemExit as e:
        print(e, '→ 改用 yfinance')
    return fetch_yf()

def fetch_direct():
    last = None
    for attempt in range(2):
        for h in HOSTS:
            url = f'https://{h}/v8/finance/chart/TTF=F?range=6mo&interval=1d'
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                    j = json.load(r)
                res = j['chart']['result'][0]
                ts, closes = res['timestamp'], res['indicators']['quote'][0]['close']
                tz = res.get('meta', {}).get('gmtoffset', 0)
                out = {}
                for t, c in zip(ts, closes):
                    if c is None: continue
                    d = datetime.fromtimestamp(t + tz, timezone.utc).strftime('%Y-%m-%d')  # 交易所當地日期
                    out[d] = round(float(c), 3)
                if len(out) >= 5:
                    return out
                last = f'{h}: 資料太少'
            except Exception as e:
                last = f'{h}: {e}'
        time.sleep(10)
    raise SystemExit('抓不到 TTF：' + str(last))

def main():
    new = fetch()
    old = {}
    if os.path.exists(OUT):
        try: old = json.load(open(OUT, encoding='utf-8')).get('prices', {})
        except Exception: old = {}
    merged = {**old, **new}                      # 新資料覆蓋同日舊值，保留更早的累積歷史
    keep = sorted(merged)[-400:]                 # 最多留約一年半
    prices = {d: merged[d] for d in keep}
    data = {
        'source': 'Yahoo Finance TTF=F（ICE 荷蘭 TTF 近月期貨，歐元/MWh，每日收盤）',
        'updated': datetime.now(TPE).strftime('%Y-%m-%d %H:%M'),
        'last': {'date': keep[-1], 'value': prices[keep[-1]]},
        'prices': prices,
    }
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print('TTF', keep[-1], prices[keep[-1]], '共', len(prices), '筆')

if __name__ == '__main__':
    main()

import os, re, glob, time, random, logging, requests
from datetime import datetime
from pyvirtualdisplay import Display
from DrissionPage import ChromiumPage, ChromiumOptions

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
URL = os.getenv("PANEL_URL", "https://panel.switched.cloud").rstrip("/")
USER = (os.getenv("ACCOUNT_USERNAME") or os.getenv("ACCOUNT_EMAIL") or "").strip()
PWD = os.getenv("ACCOUNT_PASSWORD", "").strip()
COOKIE = os.getenv("RAW_COOKIE", "").strip()
PROXY = os.getenv("PROXY_URL", "").strip()
DAILY_ADS = int(os.getenv("DAILY_ADS", "3"))
AUTO_PLUS = os.getenv("AUTO_PLUS", "true").lower() == "true"
WARN_H = int(os.getenv("EMERGENCY_HOURS", "24"))
KEEP_H = int(os.getenv("PLUS_KEEP_HOURS", "72"))
RUN_H = int(os.getenv("RUN_HOUR", "9"))
START_NOW = os.getenv("RUN_ON_START", "true").lower() == "true"
ONCE_ONLY = os.getenv("ONCE_ONLY", "false").lower() == "true"
TG_TOK, TG_ID = os.getenv("TG_BOT_TOKEN", ""), os.getenv("TG_CHAT_ID", "")
PP_TOK = os.getenv("PUSHPLUS_TOKEN", "")

os.makedirs("/data/chrome_profile", exist_ok=True)
os.makedirs("/data/screenshots", exist_ok=True)

def shot(p, name):
    try: p.get_screenshot(path=f"/data/screenshots/{name}.png")
    except Exception: pass

def notify(msg):
    if TG_TOK and TG_ID:
        try: requests.post(f"https://api.telegram.org/bot{TG_TOK}/sendMessage", json={"chat_id": TG_ID, "text": f"[Switched保号]\n{msg}"}, timeout=10)
        except Exception: pass
    if PP_TOK:
        try: requests.post("http://www.pushplus.plus/send", json={"token": PP_TOK, "title": "Switched保号", "content": msg}, timeout=10)
        except Exception: pass

def init_page():
    for f in glob.glob("/data/chrome_profile/Singleton*"):
        try: os.remove(f)
        except OSError: pass
    co = ChromiumOptions().set_browser_path("/usr/bin/chromium")
    co.set_user_data_path("/data/chrome_profile").mute(True)
    for a in ["--no-sandbox", "--disable-dev-shm-usage", "--window-size=1280,900", "--disable-blink-features=AutomationControlled"]:
        co.set_argument(a)
    if PROXY: co.set_proxy(PROXY)
    return ChromiumPage(co)

def login(p):
    if COOKIE:
        p.get(URL); exp = int(time.time()) + 31536000
        for s in COOKIE.split(";"):
            if "=" in s:
                k, v = s.strip().split("=", 1)
                p.set.cookies({"name": k, "value": v, "url": URL, "expires": exp})
    p.get(f"{URL}/tokens"); time.sleep(5)
    if "login" not in p.url.lower() and "zaleris" not in p.url.lower(): return
    logging.info("Zaleris SSO 自动过盾登录中...")
    p.ele("#login", timeout=8).input(USER, clear=True)
    p.ele("#password", timeout=5).input(PWD, clear=True)
    r = p.ele("#remember", timeout=2)
    if r and not r.states.is_checked: r.click(by_js=True)
    ts = p.ele(".cf-turnstile", timeout=5)
    for i in range(20):
        el = p.ele("@name=cf-turnstile-response", timeout=1)
        if el and el.attr("value"): break
        if i in (3, 10) and ts and ts.rect.size[1] > 10:
            x, y = ts.rect.viewport_location; h = ts.rect.size[1]
            p.actions.move_to((int(x+28), int(y+h/2))).click()
        time.sleep(1)
    p.ele("css:button.primary").click(); time.sleep(8); shot(p, "1_login")
    if "login" in p.url.lower(): raise RuntimeError("登录失败，请查看 data/screenshots/1_login.png")

def get_stat(p):
    p.get(f"{URL}/tokens"); time.sleep(4)
    tx = p.ele("tag:main").text
    b = re.search(r"Balance\s+(\d+)\s+Cloud", tx)
    s = re.search(r"(\d+(?:\.\d+)?)\s+of a Cloud Token saved", tx)
    c = re.search(r"Linkvertise.*?(\d+)\s+of\s+(\d+)\s+today", tx, re.S)
    r = re.search(r"Runtime\s*(?:(\d+)\s*d(?:ays?)?)?\s*(?:(\d+)\s*h(?:ours?)?)?", tx)
    bal = int(b.group(1)) if b else 0
    tot = round(bal + (float(s.group(1)) if s else 0.0), 2)
    done = int(c.group(1)) if c else 0
    rh = (int(r.group(1))*24 if r and r.group(1) else 0) + (int(r.group(2)) if r and r.group(2) else 0)
    return bal, tot, done, rh, ("adds 1 day" not in tx)

def do_streak(p):
    p.get(f"{URL}/tokens/streak"); time.sleep(4)
    if "/tokens" not in p.url: p.get(f"{URL}/tokens"); time.sleep(3)
    for b in p.eles("tag:button"):
        if (b.text or "").strip() == "Claim" and b.states.is_displayed:
            b.click(); time.sleep(3)
    shot(p, "2_streak")

def one_ad(p):
    while p.tabs_count > 1: p.latest_tab.close()
    p.get(f"{URL}/tokens"); time.sleep(4)
    btn = p.ele("text:Earn with Linkvertise", timeout=5)
    if not btn: return False
    btn.click(); time.sleep(7); t = p.latest_tab
    for kw in ["Get access", "Watch Ads", "Continue"]:
        b = t.ele(f"text:{kw}", timeout=4)
        if b and b.states.is_displayed: b.click(); time.sleep(3)
    for _ in range(30):
        if "switched.cloud" in t.url or p.tabs_count > 2:
            time.sleep(5); break
        if "your-target" in t.url:
            time.sleep(2); oh = t.ele("text:Open here", timeout=5)
            if oh: oh.click(); time.sleep(7)
            break
        sk = t.ele("text:Skip Ad", timeout=0.4)
        if sk and sk.states.is_displayed: sk.click()
        time.sleep(3)
    shot(t, "3_ad_last")
    while p.tabs_count > 1: p.latest_tab.close()
    return True

def manage_plan(p, bal, rh, hp):
    act = []
    if AUTO_PLUS and not hp and bal >= 15:
        p.get(f"{URL}/plus"); time.sleep(4)
        p.run_js("window.confirm = () => true;")
        fm = p.ele("css:form[action*='/plus/buy/plus']", timeout=4)
        if fm:
            p.run_js("arguments[0].submit();", fm)
            time.sleep(6)
            shot(p, "4_plus"); act.append("已开Plus")
            bal, _, _, rh, hp = get_stat(p)
    if (0 < rh < WARN_H and bal >= 1) or (hp and 0 < rh < KEEP_H and bal > 15):
        p.get(f"{URL}/tokens"); time.sleep(3)
        ar = p.ele("text:Add runtime", timeout=4)
        if ar:
            ar.click(); time.sleep(3)
            md = p.ele("css:.fi-modal", timeout=4)
            if md:
                sb = md.ele("css:button[type=submit]") or md.ele("tag:button@text():Add runtime")
                if sb: sb.click(); time.sleep(4); act.append("已续期1点")
    shot(p, "5_final")
    return ",".join(act) if act else "囤点保号中"

def run_once():
    with Display(visible=0, size=(1280, 900)):
        p = init_page()
        try:
            login(p); do_streak(p)
            bal, tot, done, rh, hp = get_stat(p); fails = 0
            while done < DAILY_ADS and fails < 2:
                logging.info(f"自动刷广告: 今日进度 {done}/{DAILY_ADS}")
                if not one_ad(p): break
                nb, ntot, ndone, rh, hp = get_stat(p)
                fails = 0 if (ntot > tot or ndone > done) else fails + 1
                bal, tot, done = nb, ntot, ndone
            act = manage_plan(p, bal, rh, hp)
            _, tot, done, rh, hp = get_stat(p)
            msg = f"签到:OK | 广告:{done}/10 | 点数:{tot} | 剩余:{rh}h | Plus:{hp} | 策略:{act}"
            logging.info(msg); notify(msg)
        except Exception as e:
            logging.error(f"异常: {e}"); shot(p, "err_run"); notify(f"异常: {e}")
        finally:
            p.quit()

if __name__ == "__main__":
    if START_NOW: run_once()
    if ONCE_ONLY: raise SystemExit(0)
    last = datetime.now().strftime("%Y-%m-%d") if START_NOW else ""
    logging.info(f"守护中(每日 {RUN_H:02d}:00 随机执行)...")
    while True:
        now = datetime.now()
        if now.hour == RUN_H and last != now.strftime("%Y-%m-%d"):
            time.sleep(random.randint(10, 600)); run_once(); last = now.strftime("%Y-%m-%d")
        time.sleep(30)

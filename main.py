from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import time, threading, sys

EXCEL_FILE = "./list.xlsx"
videonames = []
# 獲取所有影片名
df = pd.read_excel(EXCEL_FILE)
video_names = df.iloc[:, [0, 1]]

lock = threading.Lock()

ACCOUNT = "" #帳號
PASSWORD = "" #密碼

WAIT_TIME_SHORT = 1
WAIT_TIME_MID = 4
WAIT_TIME_LONG = 8
MAX_WORKERS = 3 #最大視窗數
MAX_MISMATCHES_SUM = 2 #逐詞檢查影片名稱容許錯誤數
TIME_PRE_CHECK = 60 #每隔幾秒檢查影片狀態
BASE_URL = "https://www.brighttalk.com/search?size=10&rank=-custom_relevance%2Cdatetime&duration=1201..&contentType=webcast&q="

def save_to_excel():
    with lock:
        df.to_excel(EXCEL_FILE, index=False)

def process_url(i):
    if df.iloc[i, 1] == 'finished':
        return
    
    current_link = ""
    url = df.iloc[i, 0]

    try:
        driver = webdriver.Chrome()

        #登入
        driver.get("https://www.brighttalk.com/login")

        time.sleep(WAIT_TIME_MID)
        input_el = driver.find_element(By.XPATH, "//input[@id='email']")
        input_el.clear()
        input_el.send_keys(ACCOUNT)

        button = driver.find_element(By.XPATH, "//button[contains(@class, 'btn-login')]")
        button.click()
        time.sleep(WAIT_TIME_SHORT)

        input_el = driver.find_element(By.XPATH, "//input[@id='password']")
        input_el.clear()
        input_el.send_keys(PASSWORD)

        button.click()
        time.sleep(WAIT_TIME_MID)
        
        #存temp裡
        temp = url
        #進入搜索影片
        driver.get(BASE_URL + temp)
        time.sleep(WAIT_TIME_MID)

        links = driver.find_elements(By.CSS_SELECTOR, "a.stretched-link.TalksGridItems_link-img-hover__8nNQk")
        while links == []:
            if ' ' not in temp:
                print("❌ 沒有可以再切的空白了，終止搜尋")
                break
           #沒找到就從後面刪除重新找尋，找到就跳出迴圈
            try:
                temp = temp.rsplit(' ', 1)[0]
                driver.get(BASE_URL + temp)
                time.sleep(WAIT_TIME_SHORT)
                links = driver.find_elements(By.CSS_SELECTOR, "a.stretched-link.TalksGridItems_link-img-hover__8nNQk")
            except Exception as e:

                continue


        time.sleep(WAIT_TIME_SHORT)

        # elements = driver.find_elements(By.XPATH, '//h2[@data-bdd="talks-title"]/span[@title]')

        # titles = []
        # for elem in elements:
        #     title = elem.get_attribute('title')
        #     titles.append(title)

        found = False
        splits = url.split(" ")

        for link in links:
            aria_label = link.get_attribute("aria-label")

            mismatches = sum(1 for split in splits if split not in aria_label)

            if mismatches <= MAX_MISMATCHES_SUM:  # 最多允許漏掉 1 個
                current_link = link.get_attribute("href")
                driver.get(current_link)
                found = True
                break

        if not found:
            df.iloc[i, 1] = "unwatchable"
            save_to_excel()
            driver.close()
            return

        time.sleep(WAIT_TIME_LONG)

        def query_shadow_element(driver, outer_tag, inner_selector):
            return driver.execute_script(f'''
                const el = document.querySelector("{outer_tag}");
                if (!el || !el.shadowRoot) return null;
                return el.shadowRoot.querySelector("{inner_selector}");
            ''')

        try:
            # 嘗試取得 checkbox
            checkbox = query_shadow_element(driver, "survey-form", "input.form-check-input.input-box")
            if checkbox:
                if not checkbox.is_selected():
                    checkbox.click()
                    print("✅ 點擊了 checkbox")
                else:
                    print("☑️ checkbox 已勾選，略過")
            else:
                print("❌ checkbox 不存在")

            # 嘗試取得 Register 按鈕
            register_button = query_shadow_element(driver, "survey-form", "button.submit-btn.btn-player-page")
            if register_button:
                register_button.click()
                print("✅ 點擊了 Register 按鈕")

                # 等待頁面載入 iframe（代表成功跳轉）
                try:
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.XPATH, '//iframe[@title="Portal Player"]'))
                    )
                    print("🎬 影片 iframe 載入完成")
                except:
                    print("⚠️ iframe 沒有在預期時間出現")
            else:
                print("❌ Register 按鈕不存在")

        except Exception as e:
            print(f"⚠️ 發生錯誤：{e}")


        #影片讀取完開始抓資料
        iframe = driver.find_element(By.XPATH, '//iframe[@title="Portal Player"]')
        driver.switch_to.frame(iframe)

        # 等待 jwplayer 初始化完成
        WebDriverWait(driver, WAIT_TIME_LONG).until(
            lambda d: d.execute_script("return typeof jwplayer === 'function' && jwplayer().getState() !== undefined;")
        )

        # 播放影片
        driver.execute_script("return jwplayer().play();")
        time.sleep(WAIT_TIME_SHORT)

        # 監控播放狀態
        while True:
            try:
                state = driver.execute_script("return jwplayer().getState();")
                pos = driver.execute_script("return jwplayer().getPosition();")
                dur = driver.execute_script("return jwplayer().getDuration();")
                print(f"影片名稱={url}, 狀態={state}, 位置={pos:.2f}/{dur:.2f}s")

                if state == 'error':
                    # 不確定是否可以
                    driver.get(current_link)
                    time.sleep(WAIT_TIME_LONG)
                    iframe = driver.find_element(By.XPATH, '//iframe[@title="Portal Player"]')
                    driver.switch_to.frame(iframe)
                    driver.execute_script("return jwplayer().play();")

                if state in ('paused','idle'):
                    driver.execute_script("return jwplayer().play();")

                if state == 'complete':
                    print("影片播放完畢")
                    df.iloc[i, 1] = "finished"
                    save_to_excel()
                    driver.close()
                    time.sleep(WAIT_TIME_SHORT)
                    break
                    
            except Exception as e:
                print("讀取播放狀態失敗，重試…", e)
            time.sleep(TIME_PRE_CHECK)
    except Exception as e:
        print(f"[錯誤] {url}：{e}")
    

# 用 ThreadPoolExecutor 控制最多同時 3 個執行緒
with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
    futures = []
    for i in range(len(df)):
        if df.iloc[i, 1] == 'finished':
            print("已完成")

        if df.iloc[i, 1] == 'none':
            futures.append(executor.submit(process_url, i))


print("✅ 所有處理完成，狀態已即時寫入 Excel")
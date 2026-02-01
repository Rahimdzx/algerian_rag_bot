import requests
import os
from pathlib import Path

# روابط مباشرة للجريدة الرسمية (JORADP) - مثال
LAWS_URLS = {
    "law_06-03.pdf": "http://www.joradp.dz/FTP/jo-francais/2006/F2006048.pdf",  # القانون 06-03
    "law_90-11.pdf": "http://www.joradp.dz/FTP/jo-francais/1990/F1990032.pdf",  # القانون 90-11
}

def download_laws():
    """تحميل ملفات PDF من الجريدة الرسمية"""
    raw_dir = Path("data/raw")
    raw_dir.mkdir(parents=True, exist_ok=True)
    
    for filename, url in LAWS_URLS.items():
        print(f"جاري تحميل {filename}...")
        try:
            response = requests.get(url, timeout=30)
            if response.status_code == 200:
                filepath = raw_dir / filename
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                print(f"✅ تم الحفظ: {filepath}")
            else:
                print(f"❌ فشل التحميل: {url}")
        except Exception as e:
            print(f"❌ خطأ: {e}")

if __name__ == "__main__":
    download_laws()
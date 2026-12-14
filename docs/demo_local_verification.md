# Yerel Demo Doğrulama ve React Geçiş Raporu

Tarih: 2026-12-14  
Temel dal / commit: `main` (`5a28f1c97`, `b73916c53` sonrası)

## 1. Kullanılan Checkpoint'ler

Model ağırlıkları değiştirilmedi ve Git'e eklenmedi; yerel `.cache/` altında doğrulandı:

- **Kaynak 8K yönlendirici (`--source-model-dir`):** `finetune_trainall_seed423_8k_reviewed_v1`
  - `best.pt` SHA-256: `f33b6791d303baa1283670fa2d7273c4cc8d57bd7e24b9742c0b05d998fd412d` (Final B `pipeline.checkpoint_sha256` ile birebir eşleşti)
  - `actual_train_size=8383`, `seed=423`, `method=finetune`, `image_size=384`
- **Final B kırpım modeli (`--crop-model-dir`):** `final_B_reviewed_v1`
  - Arşiv SHA-256: `4dfbe28516fbaad11857b1a7c1f548660fd5e97a722e2d99ba71e998269eb20b`
  - `best.pt` SHA-256: `84fc92301c58d1dbdf711f173c262852e9f91942c479aee2ae174b296b95b260`
  - `train_count=10169`, `training_seed=423`, `source_seed=423`, `pipeline.version=3`, `v3_policy=v2`, `threshold=0.5`

Eğitim, test kümesi değerlendirmesi veya ücretli API isteği çalıştırılmadı.

## 2. Ortam

- **İşletim sistemi:** Windows
- **Python ortamı:** Ayrı `.venv` (Python 3.12.10)
- **Python paketleri:** `torch==2.15.0+cpu`, `torchvision==0.29.2`, `transformers==4.57.3`, `fastapi==0.168.0`, `starlette==1.10.0`, `uvicorn==0.56.0`, `python-multipart==0.0.34`, `Pillow==12.3.0`, `scikit-learn==1.10.0`
- **Frontend ortamı:** Node.js `v26.13.1`, npm `11.20.0`, React `19`, Vite `6.4.6`
- **Başlatma komutu:**
  ```sh
  python -m app.demo --source-model-dir ".cache/source_8k_demo" --crop-model-dir ".cache/final_B_demo/model" --port 7860
  ```

## 3. Bulunan ve Düzeltilen Sorunlar

1. **Bağımlılık çakışması (`requirements-app.txt` vs `requirements-pipeline.txt`):**
   - `gradio==6.33.0` (`huggingface-hub>=1.16.0,<3.0`) ile `transformers==4.57.3` (`huggingface-hub>=0.34.0,<1.0`) birlikte çözülemiyordu (`ResolutionImpossible`).
   - İlk geçişte `gradio==6.17.3` ile geçici uyum sağlandı; bu sürümde `gr.Image(..., alt_text=...)` `TypeError` verdi.
   - Kalıcı çözüm olarak demo Gradio'dan tamamen **FastAPI + React** mimarisine taşındı; `requirements-app.txt` içinden `gradio` kaldırıldı (`transformers==4.57.3` sabit kaldı, çakışma tamamen giderildi).
2. **Renk 2 / Türkçe renk adlandırma hatası (`app/presentation.py`):**
   - Eski HSV kural tabanlı `color_name` fonksiyonunda `v ∈ [0.65, 0.70]` aralığında bej/taupe tonları `Turuncu`/`Sarı`, düşük doygunluklu gri tonlar `Mavi`/`Lacivert`, koyu bordo tonları `Pembe` olarak etiketleniyordu; ayrıca renk sıralamasında boşluklu `rank` (`1, 3`) oluşabiliyordu.
   - Saf Python sRGB → CIELAB algısal en yakın renk eşleştirmesine geçildi ve `format_colors` çıktısında sıralı `1/2/3` indeksleme garanti altına alındı.
3. **Gradio → FastAPI + React geçişi ve arayüz iyileştirmesi (`app/demo.py`, `app/frontend/`):**
   - Eski Gradio dosyaları (`app/ui.css`, `app/ui.js`) kaldırıldı.
   - `app/demo.py` tek port (`127.0.0.1:7860`) üzerinden `/api/config`, `/api/health`, `/api/detect`, `/api/analyze`, `/api/session/{ticket}/source`, `/api/session/{ticket}/crop`, `/api/session/{ticket}/cancel` uçlarını ve derlenmiş React SPA'yı sunar; `asyncio.Lock` ile tekil çıkarım kuyruğu ve bilet iptali (`SessionStore`) korundu.
   - Mevcut 5 aşamalı kullanıcı akışı ve tüm Türkçe UI tanımları değiştirilmeden korundu; minimal editoryal tasarım, canlı köşe/kutu seçim önizlemesi, renk çarkı↔kart etkileşimli vurgusu, anlık HEX kopyalama geri bildirimi ve tam ekran lightbox eklendi.
4. **Birim testleri (`tests/test_app_inference.py`):**
   - Eski Gradio yardımcılarına bağlı test bloğu, yeni `color_name`, `format_colors`, `filter_attributes` ve FastAPI `TestClient` akış testleriyle güncellendi.

## 4. Gerçekten Denenmiş Akışlar

- **Birim testleri:** `python -m unittest tests.test_app_inference tests.test_target_selection -v` → **11/11 geçti** (ön işleme eşliği, checkpoint doğrulama, tam/kırpım ayrımı, CIELAB renk adlandırma, bilinmeyen özellik gizleme, `/api/health`, `/api/detect`, `/api/analyze`, `/api/session/{ticket}/cancel` ve iptal sonrası `404` doğrulaması).
- **Frontend derleme:** `app/frontend` içinde `npm install && npm run build` → 0 hata, 0 uyarı (`dist/` üretildi).
- **Canlı sunucu:** `http://127.0.0.1:7860` (`GET /` HTTP 200, `GET /api/health` HTTP 200 `{"status":"ok"}`) üzerinden yerel tarayıcıda kullanıcıyla canlı kontrol yapıldı.

## 5. Kalan Eksikler

- `notebooks/Demo_Colab.ipynb` hâlâ eski Gradio başlatma hücresini içeriyor; Colab akışı FastAPI + React sunucusuna göre ayrıca güncellenmelidir.
- Yerel kurulumda PyTorch CPU (`torch==2.15.0+cpu`) kullanıldı; NVIDIA GPU hızlandırması için uygun CUDA PyTorch tekeri kurulabilir.
- Yeni kurulumlarda `app/frontend/dist` Git'te tutulmadığı için ilk çalıştırmadan önce `cd app/frontend && npm install && npm run build` çalıştırılmalıdır.

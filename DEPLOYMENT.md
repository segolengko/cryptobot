# Panduan Deployment Cloud 24/7 Gratis (GitHub + Supabase + Render)

Panduan ini akan memandu Anda memindahkan bot dari komputer ke **Cloud 24/7 (100% Gratis)**, sehingga:
- Komputer Anda **bisa dimatikan**.
- Bot terus berjalan otomatis memantau pasar.
- Dashboard di HP bisa dibuka dari mana saja lewat internet seluler.

---

## 📋 Langkah 1: Buat Database Gratis di Supabase

1. Buka [https://supabase.com](https://supabase.com) dan daftar/login (bisa pakai akun GitHub).
2. Klik **"New Project"**.
3. Isi data:
   - **Name**: `cryptobot-db`
   - **Database Password**: Buat password yang kuat dan catat.
   - **Region**: Pilih yang terdekat (misal: *Singapore / Southeast Asia*).
4. Setelah database selesai dibuat (sekitar 1-2 menit):
   - Klik menu **Project Settings** (ikon gerigi) $\rightarrow$ **Database**.
   - Cari bagian **Connection String** $\rightarrow$ pilih tab **URI**.
   - Salin URL koneksi PostgreSQL tersebut (formatnya seperti `postgresql://postgres.[ref]:[password]@...:5432/postgres`).
   - Ganti `[YOUR-PASSWORD]` dengan password yang Anda buat tadi.

---

## 📋 Langkah 2: Upload Kode ke GitHub

1. Buka [https://github.com](https://github.com) dan login.
2. Buat repository baru:
   - Klik tombol **"+"** di kanan atas $\rightarrow$ **New repository**.
   - Beri nama: `cryptobot-tokocrypto`.
   - Pilih **Private** (agar kunci API Anda aman).
   - Klik **Create repository**.
3. Di komputer Anda, buka terminal di folder `e:\Project\bot` dan jalankan perintah berikut:
   ```bash
   git init
   git add .
   git commit -m "Initial commit for CryptoBot"
   git branch -M main
   git remote add origin https://github.com/USERNAME_ANDA/cryptobot-tokocrypto.git
   git push -u origin main
   ```

---

## 📋 Langkah 3: Deploy Bot ke Render (Gratis 24/7)

1. Buka [https://render.com](https://render.com) dan login menggunakan akun GitHub Anda.
2. Klik tombol **"New +"** di dashboard $\rightarrow$ pilih **"Web Service"**.
3. Pilih repository GitHub Anda (`cryptobot-tokocrypto`).
4. Isi konfigurasi:
   - **Name**: `cryptobot-live`
   - **Region**: Singapore (Southeast Asia)
   - **Branch**: `main`
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python main.py run`
   - **Instance Type**: `Free` ($0/mo)
5. Gulir ke bawah ke bagian **Environment Variables** dan tambahkan:
   - `TRADING_MODE` = `PAPER` (atau `LIVE`)
   - `DATABASE_URL` = *(Tempel URL Supabase dari Langkah 1)*
   - `DASHBOARD_PIN` = *(PIN login Anda, misal: 1234)*
   - `DASHBOARD_SECRET_KEY` = *(Ketik teks acak bebas)*
   - `EXCHANGE_API_KEY` = *(API Key Tokocrypto Anda)*
   - `EXCHANGE_API_SECRET` = *(Secret Key Tokocrypto Anda)*
6. Klik **"Create Web Service"**.

---

## 🎉 Selesai! Cara Buka di HP

Setelah status di Render menjadi **"Live"**:
1. Render akan memberikan Anda sebuah link HTTPS publik (contoh: `https://cryptobot-live.onrender.com`).
2. Buka link tersebut di browser HP Anda.
3. Masukkan PIN Anda.
4. Klik **"Add to Home Screen"** di Chrome/Safari HP Anda.

Sekarang bot Anda sudah berjalan di awan (cloud) 24/7 dan komputer Anda bebas dimatikan kapan saja! 🚀

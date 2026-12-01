# Free Production Deployment Guide ($0/mo): Render + Vercel

This repository is pre-configured to deploy **100% free of cost** directly from your GitHub repository:
- **Backend (`FastAPI + Polars + SciPy + mdbtools` Docker)** $\rightarrow$ **Render.com (Free Tier)** via `render.yaml`
- **Frontend (`React + Vite + Plotly`)** $\rightarrow$ **Vercel (Free Global CDN)** via `vercel.json`

---

## Step 1: Push Latest Config to GitHub

```powershell
cd D:\Projects\Prototype
git add .
git commit -m "chore: add Render free Docker config"
git push
```

---

## Step 2: Deploy Backend on Render (Free — $0/month)

1. Go to **https://dashboard.render.com** and click **Sign in with GitHub**.
2. Click **New +** (top right) $\rightarrow$ **Web Service**.
3. Select your **`voltbridge-bdf`** GitHub repository and click **Connect**.
4. Render automatically detects **Language: Docker**:
   - **Name**: `voltbridge-bdf-api`
   - **Instance Type**: Select **Free ($0/month)**
5. Click **Deploy Web Service**.
6. In ~2–3 minutes, copy your live backend URL at the top left (e.g. `https://voltbridge-bdf-api.onrender.com`).

---

## Step 3: Deploy Frontend on Vercel (Free — $0/month)

1. Go to **https://vercel.com/new** and sign in with GitHub.
2. Click **Import** next to **`voltbridge-bdf`**.
3. Leave Root Directory & Build Settings as default (`vercel.json` handles workspaces automatically).
4. Under **Environment Variables**, add:
   - **Key**: `VITE_API_BASE_URL`
   - **Value**: `https://voltbridge-bdf-api.onrender.com` *(your Render URL, no trailing `/`)*
5. Click **Deploy**!

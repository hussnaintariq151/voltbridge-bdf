# Free Production Deployment Guide ($0/mo): Hugging Face Spaces + Vercel

This repository is pre-configured to deploy **100% free of cost**:
- **Backend (`FastAPI + Polars + SciPy + mdbtools`)** $\rightarrow$ **Hugging Face Spaces (Docker SDK — Free 16 GB RAM, 2 vCPU)**
- **Frontend (`React + Vite + Plotly`)** $\rightarrow$ **Vercel (Free Global CDN)**

---

## Step 1: Push Your Code to GitHub

From `d:\Projects\Prototype`:

```powershell
git init
git add .
git commit -m "feat: VoltBridge BDF multi-cycler workbench"
git branch -M main
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/<YOUR_REPO_NAME>.git
git push -u origin main
```

---

## Step 2: Deploy Backend on Hugging Face Spaces (Free 16 GB RAM)

1. Go to **https://huggingface.co/new-space** (create a free account if needed).
2. Fill in:
   - **Space name**: `voltbridge-bdf-api` (avoid underscores `_`, use hyphens `-`)
   - **Select the Space SDK**: **Docker** $\rightarrow$ choose **Blank**
   - **Space hardware**: **CPU basic · 2 vCPU · 16 GB · FREE**
   - **Visibility**: **Public** (required for free Docker builds)
3. Click **Create Space**.
4. Push this repository directly to your Hugging Face Space:
   - Create an Access Token with **Write** permission at `https://huggingface.co/settings/tokens`.
   - Run in your terminal:
     ```powershell
     git remote add hf https://huggingface.co/spaces/<YOUR_HF_USERNAME>/voltbridge-bdf-api
     git push hf main
     ```
     *(When prompted for password, paste your Hugging Face Write Token.)*
5. Wait ~2–3 minutes while Hugging Face builds the root `Dockerfile` (with `mdbtools` included) until the badge at the top says **Running**.
6. Grab your **Direct Backend URL**!
   - Click the **`⋮` (three dots)** menu in the top-right of your Space $\rightarrow$ **Embed this Space** $\rightarrow$ copy the **Direct URL**:
   - Format: `https://<your-hf-username>-voltbridge-bdf-api.hf.space`
   - Open `https://<your-hf-username>-voltbridge-bdf-api.hf.space/health` in your browser to verify `{"status": "ok", ...}`!

---

## Step 3: Deploy Frontend on Vercel (Free)

1. Go to **https://vercel.com/new** and sign in with GitHub.
2. Click **Import** next to your GitHub repository.
3. **Leave Root Directory & Build Settings untouched!** The root `vercel.json` automatically runs `npm install`, builds `@bdf/frontend`, and serves `apps/frontend/dist`.
4. Expand **Environment Variables** and add **1 variable**:
   - **Name**: `VITE_API_BASE_URL`
   - **Value**: `https://<your-hf-username>-voltbridge-bdf-api.hf.space` *(no trailing slash `/`)*
5. Click **Deploy**!

In ~45 seconds, Vercel gives you your live shareable pitch URL (`https://<your-project>.vercel.app`)!

---

## Pro Pitch Tip

Hugging Face free Spaces sleep only after **48 hours of zero traffic**. Before a live R&D Lead meeting or sending out pitch links, open your Vercel app once and click **Launch 4-Vendor Live Demo** — the 16 GB RAM backend stays warm and responds in `<400 ms`!

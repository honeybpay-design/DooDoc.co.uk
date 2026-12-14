# คู่มือติดตั้ง (INSTALL)

## ความต้องการ
- Python 3.12+ , Git, (ไม่บังคับ) Azure CLI สำหรับ Bicep
- macOS / Linux / WSL (สคริปต์ .sh); Windows ใช้คำสั่งในหัวข้อ "Windows" แทน

## 1) hmrc-sandbox-client  (ไคลเอนต์ทดสอบ HMRC)
    unzip doodoc-bundle.zip && cd hmrc-sandbox-client
    ./scripts/run_tests.sh            # เทสต์แบบ mock ไม่ต้องมี credentials
เรียก sandbox จริง:
    cp .env.example .env              # ใส่ HMRC_CLIENT_ID / HMRC_CLIENT_SECRET
    ./scripts/smoke_test.sh
ที่มา credentials: HMRC Developer Hub > Applications > สร้างแอป sandbox
และสมัคร API "Hello World" (หมวด Example) ให้แอปนั้น  ห้าม commit .env

## 2) doodoc-co-uk  (backend + tax engine + Bicep + CI)
    cd doodoc-co-uk/backend
    python3 -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    pytest -q                         # tax engine + API tests
    uvicorn app.main:app --reload     # http://127.0.0.1:8000/docs
ทดลอง: POST /v1/tax/calculate  {"revenue":40000,"expenses":10000}  ->  total 4531.80

## 3) Azure (เฉพาะ dev ก่อน)
    az login
    az bicep build --file infrastructure/azure/main.bicep
    az group create -n rg-doodoc-dev-uks -l uksouth
    az deployment group what-if -g rg-doodoc-dev-uks -f infrastructure/azure/main.bicep -p env=dev
ตรวจ what-if ก่อน deploy จริง  ตรวจ SKU/quota/ราคา/ชื่อซ้ำก่อนเสมอ

## Windows (PowerShell)
    py -m venv .venv ; .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt ; pytest -q

## ข้อควรระวัง
- อัตราภาษีในโค้ดเป็นตัวอย่าง สถานะ pending ต้องให้ผู้เชี่ยวชาญภาษีอนุมัติก่อนใช้จริง
- ตรวจ repo GitHub / Azure เดิมก่อน push หรือ deploy เพื่อไม่ให้ซ้ำ
- test_api ยังไม่เคยรันในสภาพแวดล้อมของผู้ช่วย (ติดตั้ง FastAPI ไม่ได้)

## อัปเดต 2026-12-14 — สถานะติดตั้งจริง (Windows + Azure)
- โฟลเดอร์ backend อยู่ที่ `doodoc-web/` (ไม่ใช่ `doodoc-co-uk/`); `test_api` รันผ่านแล้ว (8 tests)
- Azure ใช้ subscription `Subscription-bee-office` (84e45a75-…), region `uksouth`
  - RG: `rg-doodoc-dev-uks`, `rg-doodoc-stg-uks`, `rg-doodoc-prod-uks`
  - Bicep: `doodoc-web/infrastructure/azure/main.bicep` + `modules/` + `environments/{dev,stg,prod}.bicepparam`
- Deploy (ตั้งรหัสผ่าน PostgreSQL ผ่าน env var ห้าม commit):
      export PG_ADMIN_PASSWORD="$(openssl rand -hex 16)Aa1_"
      az deployment group what-if --subscription <SUB> -g rg-doodoc-dev-uks --parameters environments/dev.bicepparam
      az deployment group create  --subscription <SUB> -g rg-doodoc-dev-uks --parameters environments/dev.bicepparam
  รหัสผ่านจะถูกเก็บใน Key Vault (`postgres-admin-password`) ทุก deploy จะ reset รหัสผ่านใหม่
- Build image: `az acr build --subscription <SUB> -r acrdoodoc<env> -t doodoc-api:v0.1.0 doodoc-web/backend`
- Key Vault/Storage ปิด public access (ใช้ private endpoint) — เข้าจากเครื่อง dev ต้องเปิด firewall ชั่วคราว
- prod ใช้ Key Vault ชื่อ `kv-doodoc-prod-uks` (ชื่อ `kv-doodoc-prod` ติด soft-delete เก่าใน subscription 1)
- ยังไม่ได้ทำ: Entra External ID, Defender, budget alerts, worker/job image จริง, Foundry model deployments

## CI/CD บน Azure DevOps (GitHub เก็บโค้ดอย่างเดียว)
- ไฟล์: `doodoc-web/pipelines/azure-pipelines.yml` (+ `templates/deploy-api.yml`)
- ลำดับ: test -> what-if Bicep -> `az acr build` (ACR dev) -> deploy dev -> [อนุมัติ] stg -> [อนุมัติ] prod
  stg/prod ใช้ image เดียวกับ dev (`az acr import`) ไม่ build ใหม่
- ต้องมี: Azure DevOps organization + project, service connection ชื่อ `sc-doodoc-azure` (Workload identity federation,
  สิทธิ์ Contributor ที่ rg-doodoc-{dev,stg,prod}-uks), environment `doodoc-dev|stg|prod` (ใส่ Approval ที่ stg/prod),
  และ GitHub service connection สำหรับดึงซอร์ส
- Pipeline ไม่ apply Bicep (จะ reset รหัสผ่าน PostgreSQL และต้องสิทธิ์สร้าง role) ใช้ what-if ตรวจอย่างเดียว
  apply ด้วยมือ: `export API_IMAGE=<image ปัจจุบัน>` ก่อนรัน เพื่อไม่ให้ image ถูกย้อนกลับ
- Microsoft-hosted agent ใน org ใหม่ต้องขอ parallelism grant (ฟรี รอ 2-3 วันทำการ) หรือใช้ self-hosted agent บน Azure
  แล้วเลือกผ่านพารามิเตอร์ `agentPool`

## Deploy บน Azure โดยไม่ต้องมี CI server
    doodoc-web/infrastructure/scripts/deploy_api.sh dev              # build ใน ACR dev + deploy dev (tag = git short SHA)
    doodoc-web/infrastructure/scripts/deploy_api.sh stg  <tag>       # promote image เดียวกัน (az acr import) -> stg
    doodoc-web/infrastructure/scripts/deploy_api.sh prod <tag>       # ต้องระบุ tag ชัดเจน
สคริปต์เช็ค `/v1/health` ให้เป็น 200 ก่อนจบ ทดสอบแล้วกับ dev และ stg (digest ตรงกัน)

## CI อัตโนมัติบน Azure (ACR Task)
- `doodoc-web/pipelines/acr-task.yaml`: commit เข้า `main` -> test -> build -> push -> deploy dev อัตโนมัติ (stg/prod ยัง promote ด้วยมือ)
- ติดตั้งครั้งเดียว: ใส่ `GITHUB_PAT=...` ใน `.env.ci` ที่ root (git-ignored) แล้วรัน `doodoc-web/infrastructure/scripts/setup_acr_task.sh`
- Token: GitHub fine-grained, เฉพาะ repo นี้, Contents=Read, Metadata=Read, Webhooks=Read and write
- Identity `id-doodoc-ci-dev` มีสิทธิ์ Contributor เฉพาะ `rg-doodoc-dev-uks`

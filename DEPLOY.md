# ✦ Mentoria M10k — Guia de Deploy (5 minutos)

## Estrutura do projeto
```
m10k_deploy/
├── app.py              ← Backend Flask (API + banco SQLite)
├── requirements.txt    ← Dependências Python
├── Procfile            ← Comando de start (Heroku/Railway)
├── render.yaml         ← Config Render.com
└── static/
    ├── index.html      ← Frontend completo (responsivo)
    └── manifest.json   ← PWA (instalar no celular)
```

---

## 🚀 OPÇÃO 1: Render.com (RECOMENDADO — Gratuito)

### Passo 1 — Subir no GitHub
1. Crie uma conta em https://github.com (se não tiver)
2. Crie um repositório novo chamado `m10k-instagram-ai`
3. Faça upload de todos os arquivos desta pasta

### Passo 2 — Deploy no Render
1. Acesse https://render.com e clique em **Sign Up** (grátis)
2. Clique em **New** → **Web Service**
3. Conecte seu GitHub e selecione o repositório `m10k-instagram-ai`
4. Configure:
   - **Name:** mentoria-m10k
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
5. Em **Environment Variables**, adicione:
   - `ANTHROPIC_API_KEY` = sua chave (sk-ant-...)
   - `SECRET_KEY` = qualquer string aleatória (ex: `M10K_2024_xkp9!`)
6. Clique em **Create Web Service**

✅ Em 2-3 minutos seu app estará em: `https://mentoria-m10k.onrender.com`

---

## 🚀 OPÇÃO 2: Railway.app (Mais rápido)

```bash
# Instale o Railway CLI
npm install -g @railway/cli

# Login e deploy
railway login
railway init
railway up

# Adicione as variáveis
railway variables set ANTHROPIC_API_KEY=sk-ant-...
railway variables set SECRET_KEY=M10K_2024_secret
```

---

## 🚀 OPÇÃO 3: Fly.io (Mais controle)

```bash
# Instale o flyctl
curl -L https://fly.io/install.sh | sh

# Deploy
fly launch
fly secrets set ANTHROPIC_API_KEY=sk-ant-...
fly secrets set SECRET_KEY=M10K_2024_secret
fly deploy
```

---

## 🔑 Obtendo a API Key da Anthropic

1. Acesse https://console.anthropic.com
2. Crie uma conta (tem trial grátis)
3. Vá em **API Keys** → **Create Key**
4. Copie a chave (começa com `sk-ant-`)
5. Cole como variável de ambiente no seu deploy

**Sem API Key:** O app funciona em modo Demo com roteiros pré-definidos de qualidade.
**Com API Key:** Roteiros 100% personalizados e únicos gerados pelo Claude AI.

---

## 📱 Como instalar no celular (PWA)

### iOS (iPhone/iPad)
1. Abra o app no Safari
2. Toque em **Compartilhar** (ícone de caixa com seta)
3. Toque em **"Adicionar à Tela de Início"**
4. Toque em **Adicionar**

### Android
1. Abra no Chrome
2. Toque nos **⋮ três pontos**
3. Toque em **"Adicionar à tela inicial"**

---

## 🗄️ Banco de Dados

O SQLite é criado automaticamente em `/tmp/m10k.db`.

> **Atenção:** No Render.com free tier, o banco é resetado quando o serviço reinicia.
> Para persistência, migre para PostgreSQL (Render oferece grátis):

```python
# Em app.py, substitua:
DB_PATH = os.environ.get('DATABASE_URL', '/tmp/m10k.db')
# E use psycopg2 para PostgreSQL em produção
```

---

## ✅ Checklist de verificação

- [ ] App sobe sem erros
- [ ] Cadastro e login funcionam
- [ ] Geração de roteiro funciona
- [ ] Badge "IA Real" aparece no topo (se API Key configurada)
- [ ] Funciona no celular (iOS/Android)
- [ ] Download do .txt funciona

---

Mentoria M10k © 2024 — Instagram Content AI
